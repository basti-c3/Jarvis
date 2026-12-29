# Jarvis

## Description
Welcome to our project! This is a try to create JARVIS model in Python.

## Contributing
We welcome any and all contributions! Here are some ways you can get started:
1. Report bugs: If you encounter any bugs, please let us know. Open up an issue and let us know the problem.
2. Contribute code: If you are a developer and want to contribute, follow the instructions below to get started!
3. Suggestions: If you don't want to code but have some awesome ideas, open up an issue explaining some updates or imporvements you would like to see!
4. Documentation: If you see the need for some additional documentation, feel free to add some!




## Raspberry Pi
Needs a 64 bit Raspberry Pi OS, the Anker speaker with microphone and internet.

1. On the Pi, get the code: `git clone <repository> ~/Jarvis` (or `git pull` in the existing folder)
2. On your computer, in the Jarvis folder, copy what is not in git, the settings and the voice:
   ```
   scp .env <user>@jarvis.local:Jarvis/.env
   scp -r models/jarvis_voice <user>@jarvis.local:Jarvis/models/
   ```
3. On the Pi: `bash ~/Jarvis/pi/setup.sh`

The setup installs everything, checks it and starts Jarvis now and at every boot. Run it again after every `git pull`.

**Music on the Anker:** `bash ~/Jarvis/pi/setup_spotify.sh` makes the Pi a Spotify player called "Jarvis" and lets Jarvis
always play there. It needs Spotify Premium and your own [Soloist API key](https://developer.spotify.com/dashboard/soloist).
Undo it with `--remove`.

| | |
|---|---|
| Logs | `sudo journalctl -f _SYSTEMD_USER_UNIT=jarvis.service _SYSTEMD_USER_UNIT=jarvis-stt.service _SYSTEMD_USER_UNIT=jarvis-tts.service` |
| Restart | `systemctl --user restart jarvis` |
| Volume of Jarvis' voice | change `JARVIS_VOLUME` (percent) in `~/Jarvis/.env`, works without a restart |
| Music volume after a start | change `MUSIC_VOLUME` (percent, 20 if not set) in `~/Jarvis/.env`, then `systemctl --user restart jarvis-spotify` |
| Music while Jarvis listens | change `MUSIC_VOLUME_LISTENING` (percent of the normal volume, 40 if not set) in `~/Jarvis/.env`, works without a restart |
| Another voice | copy `models/jarvis_voice` to the Pi again, then restart |
| Say anything | `cd ~/Jarvis/src; ../.venv/bin/python -m tts_service.voice "Good evening, Sir."` |
| Stop | `systemctl --user stop jarvis` |
| Check | `systemctl --user stop jarvis; cd ~/Jarvis; .venv/bin/python -m jarvis.check` |
| Spotify login expired | double-click `spotify_login.bat` on your computer |

## Voice
Jarvis can say any text: `jarvis.say("Good evening, Sir.")`. German parts are marked: `"Playing [de]Ein Kompliment[/de]."`
Training a new voice: [Readme](src/tts_service/text_to_speech_dev/Readme.md)

## Commands and devices
All of them are in one list: [commands.py](src/jarvis/commands.py). What Jarvis answers is in [replies.py](src/jarvis/replies.py). A new plug or lamp is one new line there.

The bulbs also understand: "lights to thirty percent", "brighter", "darker", "dim the lights", "warmer", "colder",
"warm light", "cold light", "neutral light", "make it chill", colors like "blue light at thirty percent", "disco mode" and
"stop the disco".

"Lumos" switches on the bulbs.

The plug of the TV and the workstation: "turn on the TV", "turn on the workstation", "I need power", "turn off the power".

"Good night" switches off everything except the kitchen and pauses the music, "goodbye" also the kitchen. Jarvis himself keeps running. "Make it cozy" also starts music. Any scene can do that with `music="<Spotify link>"` and `music_volume=40`.

The volume of the music, not of Jarvis: "louder", "quieter", "turn the music up", "turn the music down", "volume to thirty percent".

## TODOs
1. Test the following githubs 
   1. [Vosk](https://github.com/alphacep/vosk-api) and [Vosk-link](https://alphacephei.com/vosk/models)
   2. [DeepSpeach](https://github.com/mozilla/DeepSpeech)
2. Implement speech detection fully


[main.py](src/jarvis/main.py)

`git clone us bitch`

**speech detection** *fully*

```python
# This is a code block
def hello_world():
  print("Hello, world!")
```
![Jarvis](https://crops.giga.de/b1/d4/ff/c06d4d4eef2e563918c6cfd9bc_YyAyMTA1eDExODQrMTcrOAJyZSAxOTIwIDEwODADYjRjZDRmNTljZmI=.jpg)
