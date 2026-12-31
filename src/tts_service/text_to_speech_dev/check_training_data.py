"""
Second, strict check of all recordings with the best speech recognition model. It needs the graphics card for itself,
so it runs after generate_training_data.py. Doubtful recordings are moved to "sorted_out". Can be stopped and continued.

From the src folder: python -m tts_service.text_to_speech_dev.check_training_data
"""
import argparse
import csv
import difflib
import time
from pathlib import Path

import torch
import whisper
from whisper.normalizers import BasicTextNormalizer, EnglishTextNormalizer

from tts_service.text_to_speech_dev.generate_training_data import (MAX_EXTRA_LETTERS, TRAINING_DATA, keep_awake,
                                                                   letters_only)
from tts_service.phonemes import split_languages

MIN_MATCH = 0.97
MIN_MATCH_MIXED = 0.8  # With two languages in one sentence, the recognition itself makes mistakes


def load_model():
    model = whisper.load_model("large-v3", device="cpu").half()  # Only half the precision fits into 4 GB
    for module in model.modules():
        if isinstance(module, torch.nn.LayerNorm):
            module.float()
    return model.cuda()


class StrictChecker:
    def __init__(self):
        self.model = load_model()
        self.normalize = {"en": EnglishTextNormalizer(), "de": BasicTextNormalizer()}

    def compare(self, text, heard, language):
        expected, got = (letters_only(t, language, self.normalize) for t in (text, heard))
        matcher = difflib.SequenceMatcher(None, expected, got, autojunk=False)
        if not got:
            return 0, True
        _, expected_start, expected_end, got_start, got_end = matcher.get_opcodes()[-1]
        return matcher.ratio(), (got_end - got_start) - (expected_end - expected_start) > MAX_EXTRA_LETTERS

    def check(self, marked_text, path):
        languages = {language for language, _ in split_languages(marked_text)}
        text = marked_text.replace("[de]", "").replace("[/de]", "")
        results = []
        for language in sorted(languages):
            heard = self.model.transcribe(str(path), language=language, fp16=True, condition_on_previous_text=False)["text"].strip()
            match, extra_ending = self.compare(text, heard, language)
            results.append((match, extra_ending, heard))
        match, extra_ending, heard = max(results)
        return match >= (MIN_MATCH_MIXED if len(languages) > 1 else MIN_MATCH) and not extra_ending, match, heard


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=TRAINING_DATA)
    args = parser.parse_args()
    metadata_path, log_path, sorted_out = args.data / "metadata.csv", args.data / "strict_check.csv", args.data / "sorted_out"
    sorted_out.mkdir(exist_ok=True)
    entries = [line.split("||") for line in metadata_path.read_text(encoding="utf-8").splitlines()]
    results = {}
    if log_path.exists():
        with log_path.open(encoding="utf-8", newline="") as file:
            results = {row[0]: row[1] == "ok" for row in csv.reader(file)}

    keep_awake()
    checker, start = StrictChecker(), time.time()
    with log_path.open("a", encoding="utf-8", newline="") as file:
        log = csv.writer(file)
        for number, (name, text) in enumerate(entries, 1):
            if name not in results:
                good, match, heard = checker.check(text, args.data / "wavs" / f"{name}.wav")
                results[name] = good
                log.writerow([name, "ok" if good else "sorted out", f"{match:.2f}", text, heard])
                file.flush()
            if number % 100 == 0:
                print(f"PROGRESS {number} of {len(entries)} after {(time.time() - start) / 60:.1f} min", flush=True)

    kept = [(name, text) for name, text in entries if results[name]]
    temporary = metadata_path.with_suffix(".tmp")
    temporary.write_text("".join(f"{name}||{text}\n" for name, text in kept), encoding="utf-8")
    temporary.replace(metadata_path)
    for name, _ in entries:
        if not results[name] and (args.data / "wavs" / f"{name}.wav").exists():
            (args.data / "wavs" / f"{name}.wav").replace(sorted_out / f"{name}.wav")
    print(f"DONE: kept {len(kept)} of {len(entries)}")


if __name__ == "__main__":
    main()
