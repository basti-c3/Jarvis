import numpy as np
import pytest
import soundfile as sf

import shared.utils as utils


@pytest.mark.parametrize(
    "setting, expected_peak",
    [
        ("", 0.15),  # Default volume of 0.3
        ("JARVIS_VOLUME=100", 0.15),
        ("JARVIS_VOLUME=50", 0.075),
        ("JARVIS_VOLUME='20%'", 0.03),
        ("JARVIS_VOLUME=0", 0),
        ("JARVIS_VOLUME=-5", 0),
        ("JARVIS_VOLUME=loud", 0.15),
        ("JARVIS_VOLUME=5000", 1),  # Never above the maximum
    ]
)
def test_volume_setting(monkeypatch, tmp_path, setting, expected_peak):
    env_file, wav_file, played = tmp_path / ".env", tmp_path / "sound.wav", []
    env_file.write_text(setting)
    sf.write(wav_file, np.full(100, 0.5), 16000, subtype="FLOAT")
    monkeypatch.setattr(utils, "ENV_FILE_PATH", str(env_file))
    monkeypatch.setattr(utils.sd, "play", lambda data, *args, **kwargs: played.append(data))
    monkeypatch.setattr(utils.sd, "stop", lambda: None)
    monkeypatch.setattr(utils.sd, "wait", lambda: None)

    utils.play_audio_file(wav_file, 0, 16000)
    assert np.abs(played[0]).max() == pytest.approx(expected_peak, abs=1e-4)
