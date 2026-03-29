# Gesture Canvas

A real-time, gesture-controlled drawing application that lets you paint on a virtual canvas using nothing but your hand in front of a webcam. Air Paint uses MediaPipe for hand landmark detection and OpenCV for rendering, recognizing a pinch gesture between your index finger and thumb to act as a pen.

---

## Table of Contents

- [How It Works](#how-it-works)
- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Running the Application](#running-the-application)
- [Usage Guide](#usage-guide)
- [Keyboard Shortcuts](#keyboard-shortcuts)
- [Configuration](#configuration)
- [Project Structure](#project-structure)
- [Known Limitations](#known-limitations)

---

## How It Works

When the application launches, it opens your default webcam and processes each frame through MediaPipe's hand-tracking pipeline. It tracks 21 hand landmarks per frame and focuses on two: the **index fingertip** (landmark 8) and the **thumb tip** (landmark 4).

The Euclidean distance between these two points determines drawing state:

- If the distance drops **below 45 px**, the pen turns **ON** and a stroke is recorded at the index fingertip's position.
- If the distance rises **above 50 px**, the pen turns **OFF** and the current stroke is sealed.
- The 5 px gap between thresholds is intentional hysteresis, preventing the pen from flickering at the boundary.

Strokes are rendered onto two surfaces simultaneously: the live camera frame (so you see your hand overlaid with your drawing) and a clean white canvas window (your painting without the camera noise).

---

## Features

- **Pinch-to-draw** — natural pen-on/pen-off gesture with hysteresis to prevent jitter.
- **Four color channels** — Blue, Green, Red, and Yellow, each maintaining its own independent stroke history.
- **Toolbar interaction** — hover your index finger over the toolbar to switch colors or clear the canvas. Toolbar interaction is blocked while pinching to prevent accidental changes mid-stroke.
- **Dual window display** — one window shows the camera feed with the hand skeleton overlay; a second shows the clean canvas.
- **Lift-pen behavior** — releasing a pinch seals the current stroke segment, so resuming a pinch starts a fresh line rather than connecting back to the last point.
- **Live cursor** — a colored ring around your index fingertip shows the active color; it fills green when the pen is active.
- **Canvas save** — exports your painting as a PNG file at any time with a single keypress.
- **Auto screen resolution detection** — the windows are sized and positioned to fit your monitor automatically on both Linux and Windows.

---

## Requirements

- Python 3.8 or higher
- A working webcam accessible at device index `0`
- The following Python packages:

| Package | Tested Version | Purpose |
|---|---|---|
| `opencv-python` | 4.9+ | Camera capture, rendering, window management |
| `mediapipe` | 0.10+ | Hand landmark detection |
| `numpy` | 1.24+ | Canvas operations and distance math |

> MediaPipe currently has the broadest support on Python 3.8 through 3.11. If you are on Python 3.12 or later and encounter installation issues, using a virtual environment pinned to 3.10 or 3.11 is recommended.

---

## Installation

**1. Clone the repository**

```bash
git clone https://github.com/your-username/air-paint.git
cd air-paint
```

**2. Create and activate a virtual environment** (strongly recommended)

```bash
# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate

# Windows
python -m venv .venv
.venv\Scripts\activate
```

**3. Install dependencies**

If a `packages.txt` or `requirements.txt` file is present in the repository:

```bash
pip install -r requirements.txt
```

Otherwise, install the packages directly:

```bash
pip install opencv-python mediapipe numpy
```

**4. Verify your webcam is accessible**

```bash
python -c "import cv2; cap = cv2.VideoCapture(0); print('OK' if cap.isOpened() else 'Camera not found'); cap.release()"
```

The output should be `OK`. If it prints `Camera not found`, check that no other application is using the camera and that your OS has granted Python camera permission.

---

## Running the Application

```bash
python main.py
```

Two windows will open:

- **Air Paint — Camera** — the full-screen mirrored camera feed with your hand skeleton and stroke overlay.
- **Air Paint — Canvas** — a clean white canvas showing only the strokes you have drawn.

Press `Q` at any time to quit.

---

## Usage Guide

### Selecting a Color

Hold your hand up so the webcam can see it. Move your **index fingertip** into the toolbar strip at the top of the window and hover over the color tab you want (Blue, Green, Red, or Yellow). Do not pinch while doing this — toolbar interaction is intentionally disabled during an active pinch to prevent accidental color switches mid-stroke.

### Drawing

Bring your **index finger and thumb together** until they are close enough to trigger the pinch threshold. The cursor ring will fill green and the status badge in the top-right corner will change from `HOVER` to `DRAWING`. Move your index finger to draw. Open your fingers to lift the pen and end the stroke.

### Clearing the Canvas

Hover your index fingertip (without pinching) over the **CLEAR** button on the left side of the toolbar. All strokes across all color channels will be erased and the canvas will reset to white.

### Saving Your Work

Press `S` on the keyboard at any time. The canvas will be exported as `air_paint_canvas.png` in the working directory. The camera feed window must be in focus for keypresses to register.

---

## Keyboard Shortcuts

| Key | Action |
|---|---|
| `Q` | Quit the application and release all resources |
| `S` | Save the current canvas to `air_paint_canvas.png` |
| `C` | Clear all strokes (keyboard alternative to the toolbar button) |

---

## Configuration

All tuneable constants are defined at the top of `main.py`. No configuration file is required; edit the values directly and restart the application.

| Constant | Default | Description |
|---|---|---|
| `PINCH_DRAW_DIST` | `45` | Distance in pixels below which the pen activates |
| `PINCH_STOP_DIST` | `50` | Distance in pixels above which the pen deactivates |
| `STROKE_THICKNESS` | `3` | Width of drawn lines in pixels |
| `FINGER_DOT_R` | `8` | Radius of the fingertip cursor circle |
| `TOOLBAR_HEIGHT` | `70` | Height of the top toolbar strip in pixels |

**Adjusting pinch sensitivity:** If drawing feels unresponsive, raise `PINCH_DRAW_DIST`. If the pen triggers accidentally, lower it. Keep at least a 5 px gap between `PINCH_DRAW_DIST` and `PINCH_STOP_DIST` to maintain hysteresis.

**Adjusting detection confidence:** The MediaPipe `Hands` instance is initialized with `min_detection_confidence=0.75` and `min_tracking_confidence=0.65` in the `main()` function. Lowering these values improves responsiveness in poor lighting at the cost of more false positives.

---

## Project Structure

```
air-paint/
├── main.py          # Entire application — entry point and all logic
├── requirements.txt # Python dependencies (if provided)
└── README.md        # This file
```

The application is intentionally contained in a single file. The internal structure is organized as follows:

- **Constants block** — all magic numbers in one place at the top.
- **`ColorChannel` dataclass** — owns the stroke history for a single color.
- **`AppState` dataclass** — mutable runtime state (active color, drawing flag, frame dimensions).
- **Pure functions** — `compute_pinch_distance`, `update_pinch_state`, `process_hand_landmarks`, and others are side-effect-free and independently testable.
- **Rendering functions** — `draw_toolbar`, `draw_strokes`, `draw_fingertip_cursor` write to OpenCV image buffers.
- **`main()`** — the event loop: capture, process, render, display, handle keyboard input.

---

## Known Limitations

- **Single hand only.** MediaPipe is configured for `max_num_hands=1`. A second hand in frame is ignored.
- **No undo.** There is no per-stroke undo. The only way to remove strokes is to clear the entire canvas.
- **No stroke thickness control at runtime.** Thickness must be changed in the source code and the application restarted.
- **Camera index hardcoded to `0`.** If you have multiple cameras and the wrong one opens, change `cv2.VideoCapture(0)` in `main()` to the appropriate index.
- **Linux screen detection uses `xrandr`.** Wayland compositors that do not expose `xrandr` will fall through to the 1280x720 default window size.
- **Performance depends on hardware.** MediaPipe hand tracking is CPU-bound. On slower machines, the frame rate may drop noticeably. Reducing the requested capture resolution (`CAP_PROP_FRAME_WIDTH` / `CAP_PROP_FRAME_HEIGHT` in `main()`) can help.

---

## License

This project is released under the MIT License. See `LICENSE` for details.
