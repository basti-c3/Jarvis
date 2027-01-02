# Jarvis

A voice assistant for the Raspberry Pi that switches the lights, plays music from Spotify and answers with the dry humor
of a butler.

![Jarvis](https://crops.giga.de/b1/d4/ff/c06d4d4eef2e563918c6cfd9bc_YyAyMTA1eDExODQrMTcrOAJyZSAxOTIwIDEwODADYjRjZDRmNTljZmI=.jpg)

- **Private:** the wake word, the speech recognition and the voice run on the Pi. Only Spotify needs the internet.
- **Fast:** commands are recognized while you are still speaking.
- **Own voice:** a small model trained for Jarvis, which can say any text in English and German names of songs.
- **Never boring:** every answer has several variants, and he never says the same one twice in a row.

## What you can say
Start with "Jarvis". Go on without a pause, or wait for his reply first. If he does not understand a command, he
asks once and listens again, so just repeat it without "Jarvis".

**Clap twice** to switch the bulbs on or off, without saying anything. Keep it quiet for a moment before and after.

| Topic | Examples |
|---|---|
| Lights | "turn on the lights", "turn off the lights", "kitchen on" |
| Brightness | "brighter", "darker", "dim the lights", "lights to thirty percent" |
| Color | "warmer", "colder", "warm light", "neutral light", "blue light at thirty percent" |
| Party | "disco mode", "stop the disco" |
| TV and workstation | "turn on the TV", "I need power", "turn off the power" |
| Play music | "play Skyfall by Adele", "play something from Eminem", "play album Thriller", "play some chilling music" |
| Control music | "stop", "continue", "skip this song", "repeat", "repeat off" |
| Music volume | "louder", "quieter", "volume to thirty percent" |

**Scenes**

| Say | What happens |
|---|---|
| "good morning" | Jarvis tells the time, the weather of the day, and warnings or tips if they matter. If it is dark outside, the bulbs go on at 60 percent |
| "report" | The same report at any time, without the lights |
| "mistake" | After another noise switched the lights, or if clapping did not work. Switches them, and saves the sound in `data/clap_samples` to train the clap detection |
| "calendar", "read me my calendar" | The appointments of today, if `CALENDAR_URL` is set |
| "news report" | The headlines since yesterday, from the world (BBC) and Germany (Deutsche Welle) |
| "make it cozy" | Only the fairy lights and the lamp are on, with quiet piano music |
| "make it chill" | The bulbs give a dark, warm light |
| "home protocol" | The bulbs go on and your personal daylist from Spotify plays |
| "good night" | Everything except the kitchen goes off and the music pauses |
| "goodbye" | Everything goes off, also the kitchen, and the music pauses |

"Protocol suicide" shuts down Jarvis himself.

## What you need
- A Raspberry Pi with a 64 bit Raspberry Pi OS and Python 3.10 or newer. Jarvis runs on a Raspberry Pi 5
- An Anker PowerConf speaker with microphone
- For the lights: bulbs and plugs with [Tasmota](https://tasmota.github.io/docs/) and an MQTT broker, for example Mosquitto on the Pi
- For the music: Spotify Premium
- A voice in `models/jarvis_voice`. It is not part of this repository, see [Voice](#voice)

## Setup
1. On the Pi, get the code:
   ```bash
   git clone https://github.com/basti-c3/Jarvis.git ~/Jarvis
   ```
2. On your computer, copy [pi/env.example](pi/env.example) to `.env` in the Jarvis folder and fill in the [settings](#settings).
   For Spotify, install the packages with `pip install -e .` and double-click `spotify_login.bat` (Windows).
3. On your computer, in the Jarvis folder, copy the settings and the voice to the Pi:
   ```bash
   scp .env <user>@jarvis.local:Jarvis/.env
   scp -r models/jarvis_voice <user>@jarvis.local:Jarvis/models/
   ```
4. On the Pi, install everything. This also checks it and starts Jarvis now and at every boot:
   ```bash
   bash ~/Jarvis/pi/setup.sh
   ```
5. Optional, to play the music on the Anker: this makes the Pi a Spotify player called "Jarvis". It needs your own
   [Soloist API key](https://developer.spotify.com/dashboard/soloist). Undo it with `--remove`.
   ```bash
   bash ~/Jarvis/pi/setup_spotify.sh
   ```

**Update:** `cd ~/Jarvis && git pull && bash pi/setup.sh`

## Settings
All of them are in the file `.env`, which never belongs into git.

| Setting | Meaning |
|---|---|
| `JARVIS_VOLUME` | Volume of his voice in percent |
| `MUSIC_VOLUME` | Volume of the music after a start in percent, 20 if not set |
| `MUSIC_VOLUME_LISTENING` | Volume of the music while Jarvis listens or speaks, in percent of the normal volume, 40 if not set |
| `HOME_LATITUDE`, `HOME_LONGITUDE` | Where you live, for the weather and the sunrise. The center of your town is exact enough |
| `PHONE_NAME` | Optional, the name of your phone in the router. If you turn on the lights by clapping while it is not in the wifi, he asks whether you are there, and turns them off again without a "yes" |
| `CALENDAR_URL` | Optional, for your appointments in the report: the secret iCal address of your Google calendar (calendar.google.com > Settings > your calendar > Integrate calendar). Whoever has it can read your calendar |
| `MQTT_BROKER`, `MQTT_PORT`, `MQTT_USER`, `MQTT_PASSWORD` | The MQTT broker of the lights |
| `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET` | Your app from the [Spotify dashboard](https://developer.spotify.com/dashboard), with the redirect URI `http://127.0.0.1:3000/callback` |
| `SPOTIFY_REFRESH_TOKEN` | Filled in by `spotify_login.bat` |

`JARVIS_VOLUME` and `MUSIC_VOLUME_LISTENING` work at once. After a change of `MUSIC_VOLUME`, run
`systemctl --user restart jarvis-spotify`, for the others `systemctl --user restart jarvis`.

## Everyday use
All of these run on the Pi, except for the Spotify login.

| | |
|---|---|
| Restart | `systemctl --user restart jarvis` |
| Stop | `systemctl --user stop jarvis` |
| Logs | `sudo journalctl -f _SYSTEMD_USER_UNIT=jarvis.service _SYSTEMD_USER_UNIT=jarvis-stt.service _SYSTEMD_USER_UNIT=jarvis-tts.service` |
| Find problems | `systemctl --user stop jarvis; cd ~/Jarvis; .venv/bin/python -m jarvis.check` |
| Say anything | `cd ~/Jarvis/src; ../.venv/bin/python -m tts_service.voice "Good evening, Sir."` |
| Spotify login expired | double-click `spotify_login.bat` on your computer, it also copies the login to the Pi |

## Make it your own
- **Devices, commands and scenes** are in [commands.py](src/jarvis/commands.py). A new plug or lamp is one new line, and
  needs the topic you set in Tasmota. A scene can also start music, with `music="<Spotify link>"` and
  `music_volume=40`, or pause it with `stops_music=True`.
- **Everything Jarvis says** is in [replies.py](src/jarvis/replies.py). Add, change or remove any line, but keep at least
  five for each answer.

### Voice
Jarvis can say any text: `jarvis.say("Good evening, Sir.")`. German parts are marked: `"Playing [de]Ein Kompliment[/de]."`

You can train a voice from recordings. This needs a computer with an NVIDIA graphics card and takes several hours:
[Training the voice](src/tts_service/text_to_speech_dev/Readme.md).

## How it works
```mermaid
flowchart LR
    mic([Microphone]) --> main[Jarvis<br>wake word and commands]
    main <--> stt[Speech recognition<br>Vosk]
    main --> tts[Voice<br>VITS] --> speaker([Speaker])
    main --> mqtt[MQTT] --> lights([Lights and plugs])
    main --> spotify[Spotify] --> music([Music])
```

Jarvis, the speech recognition and the voice are three services, so that each can restart on its own.

| Folder | Content |
|---|---|
| [src/jarvis](src/jarvis) | Wake word, commands, lights and Spotify |
| [src/stt_service](src/stt_service) | Speech recognition |
| [src/tts_service](src/tts_service) | Voice, and the training of a new one |
| [src/shared](src/shared) | Used by all three |
| [src/tests](src/tests) | Tests, which never touch the real lights or the Spotify account |
| [pi](pi) | Installation on the Raspberry Pi |

## Contributing
Bug reports, ideas and pull requests are welcome, just open an [issue](https://github.com/basti-c3/Jarvis/issues). Before
a pull request, please run the tests:

```bash
pip install -e ".[dev]"
pytest
```
