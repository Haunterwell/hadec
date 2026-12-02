<p align="center"><img src="docs/img/icon.png" width="96" alt="HADEC"></p>

# HADEC - Deadlock vod cut

**English** | [Português](README.md)

Finds one player's kills in a Deadlock VOD and cuts each one, **with no quality loss**.

> Test version (pre-release). [Step-by-step tutorial](docs/TUTORIAL.en.md)

![Main window](docs/img/1-main-en.png)

## What it does

- Reads the kill feed in the video and finds only the kills of the nickname you type.
- Tells you how many kills it found and asks whether to cut them all. You can choose, add and adjust each one.
- Cuts without re-encoding: same resolution, same quality. The original video is never changed.
- You set the seconds before and after, separate clips or a single video, the folder and the file names.
- Championship mode: finds the kills of several players in a single analysis, joins kills by the same player up to 30 s apart and saves one folder per player.
- Ignores structures and events, such as Guardians, Walkers and soul urns.
- Reads the text on the CPU or, if you prefer, on the graphics card.
- Runs on your PC and does not send the video anywhere. English and Portuguese.

## Install

1. Download `HADEC-Setup-….exe` from the [Releases](https://github.com/Haunterwell/hadec/releases) page.
2. Open it and follow the screens. No administrator rights, Python or FFmpeg needed.

Requires Windows 10 (1903 or newer) or Windows 11, 64-bit, and about 500 MB.

**Windows warning:** the installer is not digitally signed yet, so SmartScreen may warn you. Before opening it, check that the file is the one on the Releases page:

```powershell
Get-FileHash .\HADEC-Setup-0.1.0.exe
```

The result must match the published SHA-256.

## Use

1. Choose the MP4 VOD and, if you want, a part of it.
2. Type the player's nickname.
3. Mark the kill feed area and click **Test**.
4. Choose the output folder and click **Analyze**.
5. Answer whether to cut all the kills.

See the [tutorial](docs/TUTORIAL.en.md) with pictures.

## Known limits

- Objective texts were checked with the game in Portuguese. For other languages, add them in Settings → Analysis.
- Reading on the graphics card was tested on one AMD card.
- A cut starts at the previous keyframe, so it may begin slightly earlier than requested.

## For developers

Python 3.13. Put an LGPL build of FFmpeg in `vendor/ffmpeg`.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest
.venv\Scripts\python -m hadec.gui.app
```

To build the installer, with PyInstaller and Inno Setup 6: `.venv\Scripts\python installer\build.py`

## License

[MIT](LICENSE). Bundled software has its own licenses: see [NOTICES](installer/NOTICES.txt).

Deadlock is a Valve trademark. This project is not affiliated with Valve or Twitch.
