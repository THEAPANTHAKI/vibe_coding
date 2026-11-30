# Heart-Shaped Box: Hand-Controlled Stem Mixer

Mix a song live with your hands. The track is split into six stems (vocals, drums, bass, guitar, piano, other) using Demucs, and your webcam tracks your fingers with MediaPipe so you can bring each part in and out of the mix as it plays.

Built around Nirvana's "Heart-Shaped Box", but it works with any song you split the same way.

## How It Started

This began as a single-hand theremin, turned into a two-hand piano, then a colour-zone version, and finally this multi-stem mixer.

## Controls

- Raise or lower a finger to control the volume of its stem
- *(describe your gestures here: which finger controls which stem, and any other gestures)*

## Setup

Tested on macOS with **Python 3.11**. MediaPipe 0.10.21 doesn't support newer Python versions.

1. Create and activate a virtual environment:
   ```bash
   python3.11 -m venv venv
   source venv/bin/activate        # Windows: venv\Scripts\activate
   ```
2. Install the libraries:
   ```bash
   pip install -r requirements.txt
   ```
3. Add your own copy of the song as `Heart_Shaped_Box.mp3` in this folder. The audio isn't included in this repo for copyright reasons.
4. Split the song into stems:
   ```bash
   demucs -n htdemucs_6s Heart_Shaped_Box.mp3
   ```
   This creates `separated/htdemucs_6s/Heart_Shaped_Box/` with one file per stem. The first run downloads the model, so it takes a few minutes.
5. Run it:
   ```bash
   python main.py
   ```

Use good lighting and keep your hands clearly in frame.

## Built With

Python, OpenCV, MediaPipe, Demucs, sounddevice
