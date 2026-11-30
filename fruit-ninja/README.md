# Fruit Ninja (Hand-Tracking Edition)

A Fruit Ninja-style game you play with your finger instead of a mouse. Your webcam tracks your index fingertip with MediaPipe, and you swipe through the air to slice fruit falling across the screen.

## How to Play

- Point your index finger at the webcam and move it to slice fruit
- Each fruit sliced = 1 point
- Hit a bomb and the game ends
- Press **R** to restart after a game over

## Features

- Real-time hand tracking with MediaPipe Hand Landmarker
- Live webcam feed as the game background
- Fruit splits into two halves along the direction of your swipe
- Fading slash trail and a glowing cursor on your fingertip
- Smoothed finger movement to reduce jitter
- Falls back to simple drawn shapes if the images are missing

## Files

| File | What it does |
|---|---|
| `main.py` | The game |
| `test.py` | Quick check that the webcam and hand tracking work. Shows a green dot on your fingertip; press **Q** to quit |
| `hand_landmarker.task` | MediaPipe hand-tracking model |
| `*.png` | Fruit and bomb images |

## Setup

```bash
pip install -r requirements.txt
```

Run from inside this folder, so the game can find the model and images:

```bash
cd fruit-ninja
python test.py    # optional: check hand tracking
python main.py    # play
```

You'll need a webcam. Play in good lighting with your hand clearly in frame.

## Built With

Python, Pygame, OpenCV, MediaPipe
