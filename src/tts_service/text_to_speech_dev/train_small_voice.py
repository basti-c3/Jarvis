"""
Trains the small voice model that is fast enough for the Raspberry Pi, on the recordings of generate_training_data.py.
It continues from an earlier model. The part that produces the sound may be wider than before: it sounds the same at
first, and then learns to use the additional channels.
Can be stopped at any time, the next run continues from the last checkpoint. After about 5,000 steps, the way of
speaking gets no better and the model only memorizes the sentences. The sound still improves: use --only-sound then.

From the src folder: python -m tts_service.text_to_speech_dev.train_small_voice --minutes 60
"""
import argparse
import math
import random
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile
import torch
from TTS.config import load_config
from TTS.tts.models.vits import Vits
from torch.nn.utils.parametrize import is_parametrized
from torch.nn.utils.rnn import pad_sequence

from shared.paths import BASE_DIR
from tts_service.text_to_speech_dev.generate_training_data import TRAINING_DATA, keep_awake
from tts_service.phonemes import to_phonemes

CONFIG = BASE_DIR / "data/voice_cloning/Jarvis/Jarvis_voice_model-June-17-2025_11+11PM-643fbfb" / "config.json"
START_MODEL = BASE_DIR / "data" / "voice_model" / "checkpoint.pth"
START_WIDTH, WIDTH = 256, 384  # The Pi needs about 0.13 and 0.20 seconds for each second of speech, 512 would be 0.29
DECODER = dict(resblock_type_decoder="2", resblock_kernel_sizes_decoder=[3, 5, 7],
                     resblock_dilation_sizes_decoder=[[1, 2], [2, 6], [3, 12]], upsample_rates_decoder=[8, 8, 4],
                     upsample_kernel_sizes_decoder=[16, 16, 8])
KEEP_EVERY = 5_000  # Steps
LEARNING_RATE = 2e-4
WARM_UP = 300  # Steps
HELD_OUT = 24  # Recordings that are not used, to compare models later
TEST_SENTENCES = [
    "Good evening, Sir. The lights in the living room are now on.",
    "I could not find that song, but I have found three playlists that you might like. Which one would you prefer?",
    "Now playing: [de]Ich lieb dich, ich lieb dich nicht[/de] by [de]Nina Chuba[/de].",
]


def create_model(width=WIDTH):
    config = load_config(str(CONFIG))
    for name, value in DECODER.items():
        setattr(config.model_args, name, value)
    config.model_args.upsample_initial_channel_decoder = width
    config.model_args.init_discriminator = True
    config.lr_gen = config.lr_disc = LEARNING_RATE
    return Vits.init_from_config(config, verbose=False), config


@torch.no_grad()
def widen(old_decoder, new_decoder):
    """The old channels keep their values and ignore the new ones at first, so the sound stays the same."""
    new_layers = dict(new_decoder.named_modules())
    for name, old in old_decoder.named_modules():
        if not isinstance(old, (torch.nn.Conv1d, torch.nn.ConvTranspose1d)):
            continue
        new, turned = new_layers[name], isinstance(old, torch.nn.ConvTranspose1d)
        old_weight, weight = old.weight, torch.randn_like(new.weight) * old.weight.std()
        if turned:  # There, the incoming channels come first
            old_weight, weight = old_weight.transpose(0, 1), weight.transpose(0, 1)
        outgoing, incoming = old_weight.shape[:2]
        weight[:outgoing] = 0
        weight[:outgoing, :incoming] = old_weight
        weight = (weight.transpose(0, 1) if turned else weight).contiguous()
        if is_parametrized(new):  # Saved as direction and size
            new.weight = weight
        else:
            new.weight.copy_(weight)
        if old.bias is not None:
            new.bias.zero_()
            new.bias[:outgoing] = old.bias


def load_start_weights(model):
    weights = torch.load(START_MODEL, map_location="cpu", weights_only=False)["model"]
    old, _ = create_model(START_WIDTH)
    old.load_state_dict(weights)
    model.load_state_dict({name: value for name, value in weights.items() if not name.startswith("waveform_decoder.")},
                          strict=False)
    widen(old.waveform_decoder, model.waveform_decoder)
    print(f"Took over {START_MODEL}, with {WIDTH} instead of {START_WIDTH} channels")


def train_only_sound(model):
    """Pronunciation, melody and timing stay as they are."""
    for name, part in model.named_children():
        if name not in ("waveform_decoder", "disc"):
            part.requires_grad_(False)


def learning_rate(step, progress):
    """Compared to the full one: rises at the start, and falls to a tenth in the last 60 % of the run to clean up."""
    falling = max(0.0, (min(progress, 1) - 0.4) / 0.6)
    return min(1, (step + 1) / WARM_UP) * (0.1 + 0.9 * (1 + math.cos(math.pi * falling)) / 2)


def to_tokens(model, text):
    tokenizer = model.tokenizer
    ids = tokenizer.encode(to_phonemes(text))
    if tokenizer.add_blank:
        ids = tokenizer.intersperse_blank_char(ids, True)
    return ids


def split_recordings(folder):
    """The names and texts to train with, and those that are held out."""
    entries = [line.split("||") for line in (folder / "metadata.csv").read_text(encoding="utf-8").splitlines()]
    names_file = folder / "held_out.txt"  # Stays the same when recordings are added
    if not names_file.exists():
        names_file.write_text("\n".join(name for name, _ in random.Random(1).sample(entries, HELD_OUT)), encoding="utf-8")
    held_out = set(names_file.read_text(encoding="utf-8").split())
    return [entry for entry in entries if entry[0] not in held_out], [entry for entry in entries if entry[0] in held_out]


def load_recordings(model, folder, entries):
    def load(entry):
        name, text = entry
        audio, _ = soundfile.read(folder / "wavs" / f"{name}.wav", dtype="float32")
        return torch.LongTensor(to_tokens(model, text)), torch.from_numpy(audio)

    with ThreadPoolExecutor(12) as pool:  # Each text starts espeak, one after the other takes 15 minutes
        return list(pool.map(load, entries))


def create_batches(recordings, batch_size, max_seconds):
    """
    Endless. Recordings of similar length are put together, and fewer of the long ones. If the graphics memory is full,
    Windows uses the normal memory instead, and everything becomes about ten times slower.
    """
    while True:
        order = sorted(recordings, key=lambda recording: len(recording[1]) * random.uniform(0.9, 1.1))
        batches = [[]]
        for recording in order:
            longest = max([len(recording[1])] + [len(audio) for _, audio in batches[-1]])
            if len(batches[-1]) == batch_size or longest * (len(batches[-1]) + 1) > max_seconds * 22050:
                batches.append([])
            batches[-1].append(recording)
        batches = [batch for batch in batches if len(batch) > 1]
        random.shuffle(batches)
        for batch in batches:
            tokens, audio = zip(*batch)
            token_lens = torch.LongTensor([len(t) for t in tokens])
            audio_lens = torch.LongTensor([len(a) for a in audio])
            yield {
                "tokens": pad_sequence(tokens, batch_first=True), "token_lens": token_lens,
                "waveform": pad_sequence(audio, batch_first=True).unsqueeze(1), "waveform_lens": audio_lens,
                "waveform_rel_lens": audio_lens / audio_lens.max(),
                "speaker_ids": None, "d_vectors": None, "language_ids": None,
            }


def save_samples(model, folder, step):
    model.eval()
    with torch.no_grad():
        for number, text in enumerate(TEST_SENTENCES, 1):
            tokens = torch.LongTensor([to_tokens(model, text)]).cuda()
            audio = model.inference(tokens)["model_outputs"].squeeze().float().cpu().numpy()
            soundfile.write(folder / f"step_{step:06d}_{number}.wav", np.clip(audio, -1, 1), 22050)
    model.train()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=TRAINING_DATA)
    parser.add_argument("--out", type=Path, default=BASE_DIR / "data" / "voice_model_e")
    parser.add_argument("--batch", type=int, default=16, help="Smaller if the graphics memory is full")
    parser.add_argument("--batch-seconds", type=float, default=56, help="Longest total length of a batch")
    parser.add_argument("--minutes", type=float, default=60, help="How long to train in this run")
    parser.add_argument("--steps", type=int, nargs=2, metavar=("FIRST", "LAST"),
                        help="Instead of --minutes. The same command continues after a stop")
    parser.add_argument("--only-sound", action="store_true", help="Do not change the way of speaking any more")
    parser.add_argument("--save-every", type=int, default=1000, help="Steps between two checkpoints")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    checkpoint_path = args.out / "checkpoint.pth"

    keep_awake()
    torch.backends.cudnn.benchmark = False  # The lengths change all the time
    model, config = create_model()
    recordings = load_recordings(model, args.data, split_recordings(args.data)[0])
    print(f"{len(recordings)} recordings, {sum(len(a) for _, a in recordings) / 22050 / 60:.1f} minutes")
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False) if checkpoint_path.exists() else None
    if checkpoint:
        model.load_state_dict(checkpoint["model"])
    else:
        load_start_weights(model)
    model.cuda().train()
    optimizers = model.get_optimizer()  # First the discriminator, which judges the sound, then the voice itself
    scalers = [torch.amp.GradScaler("cuda") for _ in optimizers]
    step = 0
    if checkpoint:
        step = checkpoint["step"]
        for optimizer, state in zip(optimizers, checkpoint["optimizers"]):
            optimizer.load_state_dict(state)
        print(f"Continuing at step {step}")
    del checkpoint
    if args.only_sound:
        train_only_sound(model)
    criterion = [c.cuda() for c in model.get_criterion()]

    def save():
        temporary = checkpoint_path.with_suffix(".tmp")  # So that stopping while saving does not destroy it
        torch.save({"model": model.state_dict(), "optimizers": [o.state_dict() for o in optimizers], "step": step}, temporary)
        temporary.replace(checkpoint_path)
        if step % KEEP_EVERY == 0:  # An earlier model may sound better than the last one
            torch.save({"model": model.state_dict(), "step": step}, args.out / f"model_{step:06d}.pth")
        save_samples(model, args.out, step)

    def get_progress():
        if args.steps:
            return (step - args.steps[0]) / (args.steps[1] - args.steps[0])
        return (time.time() - start) / (args.minutes * 60)

    if args.steps and step >= args.steps[1]:
        print(f"DONE: already at step {step}")
        return
    start, first_step, report_start, report_step = time.time(), step, time.time(), step
    for batch in create_batches(recordings, args.batch, args.batch_seconds):
        batch = {key: value.cuda(non_blocking=True) if value is not None else None for key, value in batch.items()}
        with torch.no_grad():
            batch = model.format_batch_on_device(batch)
        losses = {}
        rate = LEARNING_RATE * learning_rate(step, get_progress())
        for index, optimizer in enumerate(optimizers):
            optimizer.zero_grad(set_to_none=True)
            for group in optimizer.param_groups:
                group["lr"] = rate
            with torch.autocast("cuda", dtype=torch.float16):
                _, loss = model.train_step(batch, criterion, index)
            scalers[index].scale(loss["loss"]).backward()
            scalers[index].unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_([p for group in optimizer.param_groups for p in group["params"]], 1000)
            scalers[index].step(optimizer)
            scalers[index].update()
            losses.update(loss)
        if not all(torch.isfinite(p).all() for p in model.waveform_decoder.conv_pre.parameters()):
            raise RuntimeError("The model is broken, please start again from the last checkpoint.")
        step += 1
        if step % 25 == 0:
            now = time.time()
            print(f"PROGRESS step {step} after {(now - start) / 60:.1f} min, {(now - report_start) / (step - report_step):.2f} s per step, "
                  f"sound error {losses['loss_mel'].item():.1f}, timing error {losses['loss_duration'].item():.2f}, "
                  f"memory {torch.cuda.max_memory_reserved() / 1e9:.1f} GB", flush=True)
            report_start, report_step = now, step
        if step % args.save_every == 0:
            save()
        if get_progress() >= 1:
            break
    save()
    print(f"DONE: {step - first_step} steps in {(time.time() - start) / 60:.1f} minutes, now at step {step}")


if __name__ == "__main__":
    main()
