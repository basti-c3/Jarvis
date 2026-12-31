# Training the voice
The big model XTTS speaks thousands of sentences, and a small model that is fast enough for the Raspberry Pi learns from
them. `target_voice.py` describes the voice: which recordings it is blended from, how many times each sentence is spoken
to keep the best one, and the settings of XTTS. `voice_sound.py` adds the sound of the film and shortens the pauses.
All commands from the `src` folder, each can be stopped and continued:

| Step | Command | Result |
|---|---|---|
| 1. Speak the sentences | `python -m tts_service.text_to_speech_dev.generate_training_data --minutes 190` | `data/voice_training_e` |
| 2. Remove bad recordings | `python -m tts_service.text_to_speech_dev.check_training_data` | the same folder, without them |
| 3. Train | `python -m tts_service.text_to_speech_dev.train_small_voice --minutes 480` | `data/voice_model_e`, with samples |
| 4. Make it ready for Jarvis | `python -m tts_service.text_to_speech_dev.export_voice` | `models/jarvis_voice` |

After about 5,000 steps, the way of speaking gets no better, only the sound does. Then add `--only-sound` to step 3.

For clearer German, add `--german` to step 1 (`everyday_german.py`: appointments, names, places), with more minutes than
before. Then repeat step 2, and step 3 first without and then with `--only-sound`. With `--steps FIRST LAST` instead of
`--minutes`, the same command continues correctly after a stop. The current voice had 450 minutes of speech, about half of
it German, and 60,000 steps.

For another voice, change the recordings in `target_voice.py`, use a new folder in step 1 (`--out`) and give the new
folders to the other steps (`--data`, `--out` and `--model`).

For a bigger model, change `WIDTH` in `train_small_voice.py`, use another `--out` folder and repeat steps 3 and 4.
Jarvis needs no change, as long as it is the same kind of model (VITS).

# Setup
```
You need nvidia graphic card with cu118 support for this setup. How to check this? Run in terminal:
nvidia-smi
search for this line --> Driver Version: x.x.x    CUDA Version: 11.8 <-- or newer!
If everything checks out run the following commands:

cd <path to jarvis>
conda create --name jarvis_env python=3.10
conda activate jarvis_env
pip install torch==2.7.1+cu118 torchvision==0.22.1+cu118 torchaudio==2.7.1 --index-url https://download.pytorch.org/whl/cu118
# Also get the whole TTS from git
git clone https://github.com/coqui-ai/TTS.git
cd TTS
pip install -r requirements.txt
pip install -e .
cd ..
pip install -r requirements.txt
# put <path to jarvis>\TTS into Umgebungsvariable PYTHONPATH
# Look at the end of this file for an error you have to fix and apply it to the corresponding TTS file
```
Step 4 also needs `onnx` and `onnxruntime`.

# Error you have to fix in the TTS source code
```python
# AttributeError: 'TTS' object has no attribute 'is_multi_lingual' -> change in TTS/api.py property is_multi_lingual to:
# See https://github.com/coqui-ai/TTS/issues/3449
@property
def is_multi_lingual(self):
    if hasattr(self.synthesizer.tts_model, "language_manager") and self.synthesizer.tts_model.language_manager:
        return self.synthesizer.tts_model.language_manager.num_languages > 1
    if (
            isinstance(self.model_name, str)
            and "xtts" in self.model_name
            or self.config
            and "xtts" in self.config.model
    ):
        return True
    return False
```
