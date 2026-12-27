@echo off
REM Double-click to log in to Spotify and copy the login to the Raspberry Pi.
REM "spotify_login.bat --only-copy" copies the existing login without logging in again.
cd /d "%~dp0"
set "PYTHONPATH=%~dp0src"
set "JARVIS_PYTHON=%USERPROFILE%\anaconda3\envs\jarvis\python.exe"
if not exist "%JARVIS_PYTHON%" set "JARVIS_PYTHON=python"
"%JARVIS_PYTHON%" -m jarvis.spotify.get_refresh_token_from_authorization %*
pause
