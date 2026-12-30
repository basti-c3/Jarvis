"""
The voice that the training data should have: interviews and the film voice blended, with half of the film sound, and
short pauses. XTTS speaks every sentence several times, and the recordings closest to the real voice come first.
"""
import numpy as np
import torch

from shared.paths import BASE_DIR
from tts_service.text_to_speech_dev.voice_sound import average_spectrum, change_sound, read_audio, shorten_pauses, trim_silence

RECORDINGS = BASE_DIR / "data" / "voice_cloning" / "Jarvis"
INTERVIEWS = [RECORDINGS / "raw_test_data" / f"audio_{number}.wav" for number in (133, 288, 151, 257, 159, 23)]
FILM = RECORDINGS / "jarvis.wav"
RATE = 24000  # Of XTTS
TAKES = 4
SPEED = 1.08
SETTINGS = {"do_sample": True, "temperature": 0.5, "top_p": 0.8, "top_k": 50, "repetition_penalty": 5.0}
# All recordings get the same change of sound, measured once with these sentences
SOUND_TEST = ["Good evening, Sir. The lights in the living room are now on.",
              "I could not find that song, but I have found three playlists that you might like.",
              "The weather tomorrow will be rather cold, so I would recommend a warm jacket.",
              "All systems are running, and nothing is on fire. I call that a good day.",
              "I have switched off everything except for the kitchen lights. Sleep well, Sir.",
              "She asked the captain how far the ship would travel before the winter storms began."]


class TargetVoice:
    def __init__(self, tts, sound_file):
        self.model = tts.synthesizer.tts_model
        self.way_of_speaking, interviews = self._listen_to(INTERVIEWS)
        _, film = self._listen_to([FILM])
        interview_voice, film_voice = interviews / interviews.norm(), film / film.norm()
        blend = interview_voice + film_voice
        self.blend = blend / blend.norm()
        self.voice = self.blend * interviews.norm()
        self.sound = self._load_sound(sound_file)

    def _listen_to(self, paths):
        return self.model.get_conditioning_latents(audio_path=[str(path) for path in paths], gpt_cond_len=30,
                                                   gpt_cond_chunk_len=6, max_ref_length=30)

    def _load_sound(self, path):
        """Kept in a file, so that all recordings of a folder sound the same, also after stopping and continuing."""
        if not path.exists():
            interviews = np.mean([average_spectrum(*read_audio(file)) for file in INTERVIEWS], axis=0)
            goal = (interviews + average_spectrum(*read_audio(FILM))) / 2
            now = np.mean([average_spectrum(self._speak(text, "en", 1)[0], RATE) for text in SOUND_TEST], axis=0)
            np.save(path, np.clip(goal - now, -10, 10))
        return np.load(path)

    @torch.no_grad()
    def _speak(self, text, language, takes):
        """Like inference() of XTTS, but all takes at once, which is about five times faster."""
        gpt = self.model.gpt
        tokens = torch.IntTensor(self.model.tokenizer.encode(text.strip().lower(), lang=language))[None].to(self.voice.device)
        all_codes = gpt.generate(cond_latents=self.way_of_speaking, text_inputs=tokens, input_tokens=None,
                                 num_return_sequences=takes, **SETTINGS)
        recordings = []
        for codes in all_codes:
            ends = (codes == gpt.stop_audio_token).nonzero()
            if len(ends):
                codes = codes[:int(ends[0]) + 1]  # The rest only fills up to the length of the longest one
            lengths = torch.tensor([[tokens.shape[1]], [len(codes) * gpt.code_stride_len]], device=tokens.device)
            sounds = gpt(tokens, lengths[0], codes[None], lengths[1], cond_latents=self.way_of_speaking, return_latent=True)
            sounds = torch.nn.functional.interpolate(sounds.transpose(1, 2), scale_factor=1 / SPEED, mode="linear")
            audio = self.model.hifigan_decoder(sounds.transpose(1, 2), g=self.voice).squeeze().cpu().numpy()
            recordings.append(trim_silence(audio, RATE))
        return recordings

    def similarity(self, audio):
        """How close it is to the blended voice, 1 is the same."""
        with torch.no_grad():
            voice = self.model.get_speaker_embedding(torch.from_numpy(audio)[None].to(self.blend.device), RATE)
        return float(torch.nn.functional.cosine_similarity(voice.flatten(), self.blend.flatten(), dim=0))

    def speak(self, text, language):
        """Several recordings of the text, the best voice first."""
        return sorted(self._speak(text, language, TAKES), key=self.similarity, reverse=True)

    def finish(self, audio):
        return change_sound(shorten_pauses(audio, RATE), RATE, self.sound)
