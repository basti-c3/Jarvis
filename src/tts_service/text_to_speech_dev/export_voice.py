"""
Turns the trained small voice model into the two files Jarvis speaks with (models/jarvis_voice): jarvis_voice.onnx (the model) and
jarvis_voice.json (the number of each sound). Needs the packages onnx and onnxruntime in addition.

From the src folder: python -m tts_service.text_to_speech_dev.export_voice
"""
import argparse
import json
from pathlib import Path

import torch
from torch.nn.utils.parametrize import is_parametrized, remove_parametrizations

from shared.paths import BASE_DIR, VOICE_DIR
from tts_service.text_to_speech_dev.train_small_voice import create_model


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=BASE_DIR / "data" / "voice_model_e" / "checkpoint.pth")
    parser.add_argument("--out", type=Path, default=VOICE_DIR)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    model, config = create_model()
    checkpoint = torch.load(args.model, map_location="cpu", weights_only=False)
    model.load_state_dict(checkpoint["model"])
    model.eval()
    for module in model.modules():
        if is_parametrized(module):
            for name in list(module.parametrizations):
                remove_parametrizations(module, name)

    characters = model.tokenizer.characters
    settings = {
        "step": checkpoint["step"], "sample_rate": config.audio.sample_rate, "blank": characters.blank_id,
        "scales": [model.inference_noise_scale, model.length_scale, model.inference_noise_scale_dp],
        "sounds": {sound: characters.char_to_id(sound) for sound in characters.vocab if len(sound) == 1},
    }
    model.export_onnx(str(args.out / "jarvis_voice.onnx"), verbose=False)  # Changes the values used above
    (args.out / "jarvis_voice.json").write_text(json.dumps(settings, ensure_ascii=False), encoding="utf-8")
    print(f"DONE: step {checkpoint['step']} in {args.out}")


if __name__ == "__main__":
    main()
