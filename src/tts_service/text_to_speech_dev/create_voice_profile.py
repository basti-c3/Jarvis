"""
Creates a voice profile for the big model XTTS from recordings of a voice. This is the first step for a new voice.
The recordings can have any length, but should contain only this voice, without music or noise.

From the src folder: python -m tts_service.text_to_speech_dev.create_voice_profile jarvis_new <folder with recordings>
"""
import argparse
import shutil
import tempfile
from pathlib import Path

import numpy as np
import soundfile
import torch
from TTS.utils.generic_utils import get_user_data_dir

from shared.paths import BASE_DIR
from tts_service.text_to_speech_dev.generate_training_data import load_xtts

SPEAKERS_FILE = Path(get_user_data_dir("tts")) / "tts_models--multilingual--multi-dataset--xtts_v2" / "speakers_xtts.pth"
FILE_TYPES = (".wav", ".flac", ".mp3", ".ogg")
MAX_SECONDS, PIECE_SECONDS, MIN_SECONDS = 15, 10, 1  # XTTS only uses the first 30 seconds of a recording
SAMPLE_TEXT = "Good evening, Sir. The lights in the living room are now on."


def read_pieces(folder):
    """The recordings, long ones split into pieces."""
    for path in sorted(path for path in folder.rglob("*") if path.suffix.lower() in FILE_TYPES):
        audio, rate = soundfile.read(path, dtype="float32", always_2d=True)
        audio = audio.mean(axis=1)
        length = PIECE_SECONDS * rate if len(audio) > MAX_SECONDS * rate else max(len(audio), 1)
        for start in range(0, len(audio), length):
            piece = audio[start:start + length]
            if len(piece) >= MIN_SECONDS * rate and np.abs(piece).max() > 0.01:  # Not only silence
                yield piece, rate


def create_profile(xtts, folder):
    """The average over all recordings."""
    results = []
    with tempfile.TemporaryDirectory() as directory:
        path = str(Path(directory) / "piece.wav")
        for piece, rate in read_pieces(folder):
            soundfile.write(path, piece, rate, subtype="FLOAT")
            results.append([part.cpu() for part in xtts.get_conditioning_latents(
                audio_path=path, gpt_cond_len=30, gpt_cond_chunk_len=4, max_ref_length=30, sound_norm_refs=False)])
            if len(results) % 25 == 0:
                print(f"PROGRESS {len(results)} pieces", flush=True)
    if not results:
        raise SystemExit(f"There are no usable recordings in {folder}, possible are {', '.join(FILE_TYPES)}")
    print(f"Used {len(results)} pieces")
    latents, embeddings = zip(*results)
    return {"gpt_cond_latent": torch.stack(latents).mean(dim=0), "speaker_embedding": torch.stack(embeddings).mean(dim=0)}


def save_profile(name, profile, speakers_file):
    speakers = torch.load(speakers_file, map_location="cpu")
    speakers[name] = profile
    shutil.copy2(speakers_file, speakers_file.with_suffix(".backup.pth"))
    temporary = speakers_file.with_suffix(".tmp")  # So that stopping while saving does not destroy the other voices
    torch.save(speakers, temporary)
    temporary.replace(speakers_file)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name", help="Name of the new voice")
    parser.add_argument("recordings", type=Path, help="Folder with the recordings")
    parser.add_argument("--speakers-file", type=Path, default=SPEAKERS_FILE, help="Where XTTS keeps its voices")
    parser.add_argument("--sample", type=Path, help="Where to save a spoken sentence, default data/voice_profile_<name>.wav")
    args = parser.parse_args()
    if args.name in torch.load(args.speakers_file, map_location="cpu"):
        raise SystemExit(f"There already is a voice called '{args.name}', please use another name.")

    tts = load_xtts()
    xtts = tts.synthesizer.tts_model
    profile = create_profile(xtts, args.recordings)
    save_profile(args.name, profile, args.speakers_file)

    sample = args.sample or BASE_DIR / "data" / f"voice_profile_{args.name}.wav"
    xtts.speaker_manager.speakers[args.name] = profile
    tts.tts_to_file(SAMPLE_TEXT, speaker=args.name, language="en", file_path=str(sample))
    print(f"DONE: The voice '{args.name}' is ready, listen to {sample}")


if __name__ == "__main__":
    main()
