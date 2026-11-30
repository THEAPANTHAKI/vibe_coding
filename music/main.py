"""
Hand-Controlled Mixer — tailored for "Heart-Shaped Box" (Nirvana)
--------------------------------------------------------------------
This song doesn't have piano or strings, so instead of wasting two
fingers on near-silent stems, this version gives you 4 real
instruments plus 2 live effects that match how the song actually
works (clean/quiet verses vs. big fuzzy choruses).

FINGER MAPPING:
  Right hand:  Thumb = Vocals   Index = Drums   Middle = Bass   Ring = Guitar (clean)
  Left hand:   Thumb = Echo on vocals   Index = Fuzz/Distortion on guitar   Middle = Master Volume

Extend a finger = that control goes up. Curl it = it goes down.

Install dependencies for THIS script:
    pip install opencv-python "mediapipe==0.10.21" sounddevice soundfile numpy

Run:
    python hand_mixer_song.py

Press 'q' to quit.
"""

import cv2
import mediapipe as mp
import numpy as np
import soundfile as sf
import sounddevice as sd
import os

# ---------------------------------------------------------------
# 1) POINT THIS AT YOUR SEPARATED SONG FOLDER
# ---------------------------------------------------------------
STEMS_DIR = "separated/htdemucs_6s/Heart_Shaped_Box"

# Only the stems that actually matter for this song
STEM_FILES = {
    "vocals": "vocals.wav",
    "drums": "drums.wav",
    "bass": "bass.wav",
    "guitar": "guitar.wav",
}

# Which finger controls what
STEM_FINGER_MAP = {
    ("Right", "thumb"): "vocals",
    ("Right", "index"): "drums",
    ("Right", "middle"): "bass",
    ("Right", "ring"): "guitar",
}
EFFECT_FINGER_MAP = {
    ("Left", "thumb"): "echo",
    ("Left", "index"): "distortion",
    ("Left", "middle"): "master",
}

# ---------------------------------------------------------------
# Load stems
# ---------------------------------------------------------------
print("Loading stems...")
stems = {}
sample_rate = None
total_frames = None

for name, filename in STEM_FILES.items():
    path = os.path.join(STEMS_DIR, filename)
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Couldn't find {path}\n"
            f"Did you run: demucs -n htdemucs_6s \"Heart_Shaped_Box.mp3\" and set STEMS_DIR correctly?"
        )
    data, sr = sf.read(path, dtype="float32", always_2d=True)
    stems[name] = data
    sample_rate = sr
    total_frames = data.shape[0] if total_frames is None else min(total_frames, data.shape[0])

for name in stems:
    stems[name] = stems[name][:total_frames]

channels = stems["vocals"].shape[1]
print(f"Loaded stems: {list(stems.keys())} | {sample_rate} Hz | {channels} ch")

# Live control values, updated by hand tracking
gains = {name: 0.8 for name in stems}
effects = {"echo": 0.0, "distortion": 0.0, "master": 0.8}

play_head = 0

# Echo settings: 3 decaying taps behind the current playback position
DELAY_MS = 300
DELAY_FRAMES = int(sample_rate * DELAY_MS / 1000)


def read_wrapped(data, start_idx, frames):
    """Read `frames` samples starting at start_idx, wrapping around the end."""
    end_idx = start_idx + frames
    if end_idx <= total_frames:
        return data[start_idx:end_idx]
    first_part = data[start_idx:total_frames]
    remaining = end_idx - total_frames
    second_part = data[0:remaining]
    return np.concatenate([first_part, second_part], axis=0)


def audio_callback(outdata, frames, time_info, status):
    global play_head
    if status:
        print(status)

    idx = play_head

    vocals_dry = read_wrapped(stems["vocals"], idx, frames)
    drums = read_wrapped(stems["drums"], idx, frames)
    bass = read_wrapped(stems["bass"], idx, frames)
    guitar_dry = read_wrapped(stems["guitar"], idx, frames)

    # --- Echo on vocals: sum of a few decaying delayed taps ---
    echo_amount = effects["echo"]
    vocals_wet = vocals_dry.copy()
    if echo_amount > 0.01:
        for tap in (1, 2, 3):
            tap_delay = DELAY_FRAMES * tap
            tap_gain = echo_amount * (0.6 ** tap)
            delayed_start = (idx - tap_delay) % total_frames
            delayed_chunk = read_wrapped(stems["vocals"], delayed_start, frames)
            vocals_wet = vocals_wet + delayed_chunk * tap_gain

    # --- Distortion on guitar: soft clipping (tanh waveshaping) ---
    distortion_amount = effects["distortion"]
    drive = 1.0 + distortion_amount * 9.0  # 1 = clean, up to 10 = heavy fuzz
    if distortion_amount > 0.01:
        norm = np.tanh(drive)
        guitar_wet = np.tanh(guitar_dry * drive) / norm
    else:
        guitar_wet = guitar_dry

    mix = (
        vocals_wet * gains["vocals"]
        + drums * gains["drums"]
        + bass * gains["bass"]
        + guitar_wet * gains["guitar"]
    )
    mix *= effects["master"]

    play_head = (idx + frames) % total_frames
    outdata[:] = np.clip(mix, -1.0, 1.0)


# ---------------------------------------------------------------
# Hand tracking
# ---------------------------------------------------------------
mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

hands = mp_hands.Hands(
    max_num_hands=2,
    min_detection_confidence=0.7,
    min_tracking_confidence=0.6,
)

FINGER_LANDMARKS = {
    "thumb": (4, 2),
    "index": (8, 5),
    "middle": (12, 9),
    "ring": (16, 13),
}

CURL_MIN = 0.35
CURL_MAX = 1.3


def finger_extension(landmarks, tip_idx, base_idx):
    wrist = np.array([landmarks[0].x, landmarks[0].y])
    middle_mcp = np.array([landmarks[9].x, landmarks[9].y])
    hand_scale = np.linalg.norm(wrist - middle_mcp) + 1e-6

    tip = np.array([landmarks[tip_idx].x, landmarks[tip_idx].y])
    base = np.array([landmarks[base_idx].x, landmarks[base_idx].y])
    raw_dist = np.linalg.norm(tip - base) / hand_scale

    normalized = (raw_dist - CURL_MIN) / (CURL_MAX - CURL_MIN)
    return float(np.clip(normalized, 0.0, 1.0))


def draw_bars(frame, w, h):
    all_controls = list(gains.items()) + list(effects.items())
    bar_w = w // len(all_controls)
    for i, (name, value) in enumerate(all_controls):
        x0 = i * bar_w + 10
        bar_height = int(value * 150)
        color = (0, 200, 255) if name in gains else (0, 100, 255)
        cv2.rectangle(frame, (x0, 170 - bar_height), (x0 + bar_w - 20, 170), color, -1)
        cv2.rectangle(frame, (x0, 20), (x0 + bar_w - 20, 170), (255, 255, 255), 1)
        cv2.putText(frame, name, (x0, 190), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)


def main():
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Could not open webcam.")
        return

    stream = sd.OutputStream(samplerate=sample_rate, channels=channels, callback=audio_callback)
    stream.start()

    with hands:
        while cap.isOpened():
            ok, frame = cap.read()
            if not ok:
                break

            frame = cv2.flip(frame, 1)
            h, w, _ = frame.shape
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = hands.process(rgb)

            if result.multi_hand_landmarks and result.multi_handedness:
                for hand_landmarks, handedness in zip(
                    result.multi_hand_landmarks, result.multi_handedness
                ):
                    raw_label = handedness.classification[0].label
                    label = "Right" if raw_label == "Left" else "Left"  # correct for the mirror flip
                    mp_drawing.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
                    lm = hand_landmarks.landmark

                    for finger_name, (tip_idx, base_idx) in FINGER_LANDMARKS.items():
                        extension = finger_extension(lm, tip_idx, base_idx)
                        tip = lm[tip_idx]
                        tx, ty = int(tip.x * w), int(tip.y * h)

                        stem_name = STEM_FINGER_MAP.get((label, finger_name))
                        effect_name = EFFECT_FINGER_MAP.get((label, finger_name))

                        if stem_name is not None:
                            gains[stem_name] = extension
                            cv2.circle(frame, (tx, ty), 10, (0, 255, 0), -1)
                        elif effect_name is not None:
                            effects[effect_name] = extension
                            cv2.circle(frame, (tx, ty), 10, (0, 0, 255), -1)

            draw_bars(frame, w, h)
            cv2.putText(frame, "L: thumb=Vocals index=Drums middle=Bass ring=Guitar",
                        (10, h - 50), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
            cv2.putText(frame, "R: thumb=Echo(vocals) index=Fuzz(guitar) middle=Master Vol",
                        (10, h - 25), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)

            cv2.imshow("Heart-Shaped Box Hand Mixer - press q to quit", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    stream.stop()
    stream.close()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()