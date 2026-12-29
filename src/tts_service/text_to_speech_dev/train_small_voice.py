"""
Trains the small voice model that is fast enough for the Raspberry Pi, on the recordings of generate_training_data.py.
It continues from the model of June 2025, only the part that produces the sound is new and smaller.
Can be stopped at any time, the next run continues from the last checkpoint.

From the src folder: python -m tts_service.text_to_speech_dev.train_small_voice --minutes 60
"""
import argparse
import random
import time
from pathlib import Path

import numpy as np
import soundfile
import torch
from TTS.config import load_config
from TTS.tts.models.vits import Vits
from torch.nn.utils.rnn import pad_sequence

from shared.paths import BASE_DIR
from tts_service.text_to_speech_dev.generate_training_data import keep_awake
from tts_service.phonemes import to_phonemes

START_MODEL = BASE_DIR / "data/voice_cloning/Jarvis/Jarvis_voice_model-June-17-2025_11+11PM-643fbfb"
SMALL_DECODER = dict(resblock_type_decoder="2", resblock_kernel_sizes_decoder=[3, 5, 7],
                     resblock_dilation_sizes_decoder=[[1, 2], [2, 6], [3, 12]], upsample_rates_decoder=[8, 8, 4],
                     upsample_initial_channel_decoder=256, upsample_kernel_sizes_decoder=[16, 16, 8])
KEEP_EVERY = 10_000  # Steps
TEST_SENTENCES = [
    "Good evening, Sir. The lights in the living room are now on.",
    "I could not find that song, but I have found three playlists that you might like. Which one would you prefer?",
    "Now playing: [de]Ich lieb dich, ich lieb dich nicht[/de] by [de]Nina Chuba[/de].",
]


def create_model():
    config = load_config(str(START_MODEL / "config.json"))
    for name, value in SMALL_DECODER.items():
        setattr(config.model_args, name, value)
    config.model_args.init_discriminator = True
    config.lr_gen = config.lr_disc = 2e-4
    return Vits.init_from_config(config, verbose=False), config


def load_start_weights(model):
    weights = torch.load(START_MODEL / "best_model.pth", map_location="cpu", weights_only=False)["model"]
    own = model.state_dict()
    fitting = {name: value for name, value in weights.items()
               if not name.startswith("waveform_decoder.") and name in own and own[name].shape == value.shape}
    model.load_state_dict(fitting, strict=False)
    missing = {name.split(".")[0] for name in own if name not in fitting}
    print(f"Took over {len(fitting)} of {len(own)} weights, new: {', '.join(sorted(missing))}")


def to_tokens(model, text):
    tokenizer = model.tokenizer
    ids = tokenizer.encode(to_phonemes(text))
    if tokenizer.add_blank:
        ids = tokenizer.intersperse_blank_char(ids, True)
    return ids


def load_recordings(model, folder):
    recordings = []
    for line in (folder / "metadata.csv").read_text(encoding="utf-8").splitlines():
        name, text = line.split("||")
        audio, _ = soundfile.read(folder / "wavs" / f"{name}.wav", dtype="float32")
        recordings.append((torch.LongTensor(to_tokens(model, text)), torch.from_numpy(audio)))
    return recordings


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
    parser.add_argument("--data", type=Path, default=BASE_DIR / "data" / "voice_training")
    parser.add_argument("--out", type=Path, default=BASE_DIR / "data" / "voice_model")
    parser.add_argument("--batch", type=int, default=16, help="Smaller if the graphics memory is full")
    parser.add_argument("--batch-seconds", type=float, default=56, help="Longest total length of a batch")
    parser.add_argument("--minutes", type=float, default=60, help="How long to train in this run")
    parser.add_argument("--save-every", type=int, default=1000, help="Steps between two checkpoints")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    checkpoint_path = args.out / "checkpoint.pth"

    keep_awake()
    torch.backends.cudnn.benchmark = False  # The lengths change all the time
    model, config = create_model()
    recordings = load_recordings(model, args.data)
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
    criterion = [c.cuda() for c in model.get_criterion()]

    def save():
        temporary = checkpoint_path.with_suffix(".tmp")  # So that stopping while saving does not destroy it
        torch.save({"model": model.state_dict(), "optimizers": [o.state_dict() for o in optimizers], "step": step}, temporary)
        temporary.replace(checkpoint_path)
        if step % KEEP_EVERY == 0:  # An earlier model may sound better than the last one
            torch.save({"model": model.state_dict(), "step": step}, args.out / f"model_{step:06d}.pth")
        save_samples(model, args.out, step)

    start, first_step, report_start, report_step = time.time(), step, time.time(), step
    for batch in create_batches(recordings, args.batch, args.batch_seconds):
        batch = {key: value.cuda(non_blocking=True) if value is not None else None for key, value in batch.items()}
        with torch.no_grad():
            batch = model.format_batch_on_device(batch)
        losses = {}
        for index, optimizer in enumerate(optimizers):
            optimizer.zero_grad(set_to_none=True)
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
        if time.time() - start > args.minutes * 60:
            break
    save()
    print(f"DONE: {step - first_step} steps in {(time.time() - start) / 60:.1f} minutes, now at step {step}")


if __name__ == "__main__":
    main()
