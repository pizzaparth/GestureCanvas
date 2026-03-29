# sussy baka sheesh

import cv2
import numpy as np
import mediapipe as mp
from collections import deque
from dataclasses import dataclass, field
from typing import List, Tuple, Optional


# idk i felt like doing some styling here for the tabs.
TOOLBAR_HEIGHT = 70  # px height of the top toolbar strip
TAB_MARGIN = 10  # gap between tabs
TAB_RADIUS = 6  # corner radius
LABEL_FONT = cv2.FONT_HERSHEY_SIMPLEX
LABEL_SCALE = 0.52
LABEL_THICKNESS = 2

# Pinch & drawing thresholds
PINCH_DRAW_DIST = (
    45  # if the gap between thumb and index is less than 40 (current value) -> pen ON
)
PINCH_STOP_DIST = (
    50  # if the gap bw thumb and index is more than 50 (current value) -> pen OFF
)
FINGER_DOT_R = 8  # radius of the fingertip cursor dot
STROKE_THICKNESS = 3  # i can adjust the thickness from here

# MediaPipe landmark indices - this stuff is important, yeah.
IDX_TIP = 8  # index finger tip
THUMB_TIP = 4  # thumb tip

# BGR colour palette
COLOR_BLUE = (255, 80, 20)
COLOR_GREEN = (20, 210, 60)
COLOR_RED = (20, 30, 230)
COLOR_YELLOW = (0, 220, 220)
COLOR_WHITE = (255, 255, 255)
COLOR_BLACK = (0, 0, 0)
COLOR_DARK = (30, 30, 30)
COLOR_ACTIVE_RING = (255, 255, 255)  # highlight ring around active tab


@dataclass
class ColorChannel:
    """Holds all stroke deques for a single colour."""

    name: str
    bgr: Tuple[int, int, int]
    tab_x1: int = 0
    tab_x2: int = 0
    strokes: List[deque] = field(default_factory=lambda: [deque(maxlen=1024)])
    index: int = 0  # points to the active (latest) deque

    def new_stroke(self):
        """Append a fresh deque to start a new stroke segment."""
        self.strokes.append(deque(maxlen=1024))
        self.index += 1

    def append_point(self, pt: Tuple[int, int]):
        self.strokes[self.index].appendleft(pt)

    def clear(self):
        self.strokes = [deque(maxlen=1024)]
        self.index = 0


@dataclass
class AppState:
    """Mutable runtime state of the application."""

    active_color_idx: int = 0  # which ColorChannel is selected
    is_drawing: bool = False  # pinch currently active?
    frame_w: int = 640
    frame_h: int = 480


def build_color_channels(frame_w: int) -> List[ColorChannel]:
    # some important stuff
    clear_tab_w = 110
    n_colors = 4
    # Remaining width after CLEAR tab and margins
    usable_w = frame_w - clear_tab_w - (n_colors + 2) * TAB_MARGIN
    tab_w = usable_w // n_colors

    channels = [
        ColorChannel("BLUE", COLOR_BLUE),
        ColorChannel("GREEN", COLOR_GREEN),
        ColorChannel("RED", COLOR_RED),
        ColorChannel("YELLOW", COLOR_YELLOW),
    ]

    x = clear_tab_w + 2 * TAB_MARGIN
    for ch in channels:
        ch.tab_x1 = x
        ch.tab_x2 = x + tab_w
        x += tab_w + TAB_MARGIN

    return channels


def get_clear_tab_bounds() -> Tuple[int, int]:
    """Returns (x1, x2) of the CLEAR button."""
    return (TAB_MARGIN, TAB_MARGIN + 100)


def initialize_canvas(frame_w: int, frame_h: int) -> np.ndarray:
    """Create a blank white canvas that matches the frame dimensions."""
    canvas = np.full((frame_h, frame_w, 3), 255, dtype=np.uint8)
    return canvas


def draw_toolbar(
    image: np.ndarray,
    channels: List[ColorChannel],
    active_idx: int,
    is_drawing: bool,
) -> None:
    print("yeah its working fine i guess!")
    h, w = image.shape[:2]

    # Toolbar background
    cv2.rectangle(image, (0, 0), (w, TOOLBAR_HEIGHT), (45, 45, 45), -1)

    # CLEAR ta
    cx1, cx2 = get_clear_tab_bounds()
    cv2.rectangle(image, (cx1, 5), (cx2, TOOLBAR_HEIGHT - 5), COLOR_WHITE, -1)
    cv2.rectangle(image, (cx1, 5), (cx2, TOOLBAR_HEIGHT - 5), COLOR_DARK, 2)
    _put_centered_text(image, "CLEAR", cx1, cx2, TOOLBAR_HEIGHT // 2, COLOR_DARK)

    # Colour tabs
    for i, ch in enumerate(channels):
        x1, x2 = ch.tab_x1, ch.tab_x2
        # Fill the tab with the channel's colour
        cv2.rectangle(image, (x1, 5), (x2, TOOLBAR_HEIGHT - 5), ch.bgr, -1)

        if i == active_idx:
            # Active tab: thick white ring
            cv2.rectangle(
                image, (x1, 5), (x2, TOOLBAR_HEIGHT - 5), COLOR_ACTIVE_RING, 3
            )
            # Small triangle marker at bottom of active tab
            mid_x = (x1 + x2) // 2
            pts = np.array(
                [
                    [mid_x - 8, TOOLBAR_HEIGHT - 5],
                    [mid_x + 8, TOOLBAR_HEIGHT - 5],
                    [mid_x, TOOLBAR_HEIGHT + 4],
                ],
                np.int32,
            )
            cv2.fillPoly(image, [pts], ch.bgr)
        else:
            cv2.rectangle(image, (x1, 5), (x2, TOOLBAR_HEIGHT - 5), COLOR_DARK, 1)

        # Label colour: white or dark depending on luminance
        lum = 0.299 * ch.bgr[2] + 0.587 * ch.bgr[1] + 0.114 * ch.bgr[0]
        label_col = COLOR_DARK if lum > 180 else COLOR_WHITE
        _put_centered_text(image, ch.name, x1, x2, TOOLBAR_HEIGHT // 2, label_col)

    # Pinch / drawing status badge
    badge_color = (0, 200, 80) if is_drawing else (60, 60, 60)
    badge_label = "DRAWING" if is_drawing else "HOVER"
    cv2.circle(image, (w - 80, TOOLBAR_HEIGHT // 2), 7, badge_color, -1)
    cv2.putText(
        image,
        badge_label,
        (w - 68, TOOLBAR_HEIGHT // 2 + 5),
        LABEL_FONT,
        0.42,
        badge_color,
        1,
        cv2.LINE_AA,
    )


def _put_centered_text(
    image: np.ndarray,
    text: str,
    x1: int,
    x2: int,
    cy: int,
    color: Tuple[int, int, int],
) -> None:
    # A note to myself --> Helper: draw text horizontally centred in [x1, x2] at vertical centre cy.
    (tw, th), _ = cv2.getTextSize(text, LABEL_FONT, LABEL_SCALE, LABEL_THICKNESS)
    tx = x1 + (x2 - x1 - tw) // 2
    ty = cy + th // 2
    cv2.putText(
        image,
        text,
        (tx, ty),
        LABEL_FONT,
        LABEL_SCALE,
        color,
        LABEL_THICKNESS,
        cv2.LINE_AA,
    )


def process_hand_landmarks(
    result,
    frame_w: int,
    frame_h: int,
) -> Optional[Tuple[Tuple[int, int], Tuple[int, int]]]:
    """
    Extract index-finger tip and thumb tip positions from MediaPipe result.

    Returns:
        (index_tip, thumb_tip) as pixel tuples, or None if no hand detected.
    """
    if not result.multi_hand_landmarks:
        return None

    # Process only the first detected hand
    hand_landmarks = result.multi_hand_landmarks[0]
    lm = hand_landmarks.landmark

    index_tip = (int(lm[IDX_TIP].x * frame_w), int(lm[IDX_TIP].y * frame_h))
    thumb_tip = (int(lm[THUMB_TIP].x * frame_w), int(lm[THUMB_TIP].y * frame_h))

    print("everything works fine brother")
    return index_tip, thumb_tip


def compute_pinch_distance(
    index_tip: Tuple[int, int],
    thumb_tip: Tuple[int, int],
) -> float:
    """Euclidean distance between index tip and thumb tip."""
    dx = index_tip[0] - thumb_tip[0]
    dy = index_tip[1] - thumb_tip[1]
    return float(np.hypot(dx, dy))


def update_pinch_state(dist: float, current_drawing: bool) -> bool:
    """
    Hysteresis-based pinch toggle:
      - dist < PINCH_DRAW_DIST  → drawing ON
      - dist > PINCH_STOP_DIST  → drawing OFF
      - between thresholds       → keep current state
    """
    if dist < PINCH_DRAW_DIST:
        print("yup it works.")
        return True
    if dist > PINCH_STOP_DIST:
        return False
    return current_drawing


def handle_ui_interaction(
    index_tip: Tuple[int, int],
    is_pinch: bool,
    channels: List[ColorChannel],
    state: AppState,
) -> bool:
    """
    Ss basically what happens is that, this goddamn thing
    checks if the index fingertip is hovering over a toolbar button.

    Toolbar activation is intentionally **blocked while pinching** to
    prevent accidental colour changes mid-stroke.

    Returns:
        True if a UI element was triggered (caller should skip drawing).
    """
    ix, iy = index_tip

    # Only process toolbar when finger is in the toolbar zone
    if iy > TOOLBAR_HEIGHT:
        return False

    # Block toolbar interaction during active pinch
    if is_pinch:
        return False

    # CLEAR button
    cx1, cx2 = get_clear_tab_bounds()
    if cx1 <= ix <= cx2:
        for ch in channels:
            ch.clear()
        return True

    # Colour tabs
    for i, ch in enumerate(channels):
        if ch.tab_x1 <= ix <= ch.tab_x2:
            state.active_color_idx = i
            # Start a fresh stroke segment so there is no ghost line from
            # the previous position after changing colours.
            channels[i].new_stroke()
            return True

    return False


def record_drawing_point(
    index_tip: Tuple[int, int],
    is_pinch: bool,
    was_pinching: bool,
    channels: List[ColorChannel],
    state: AppState,
) -> None:
    """
    Dear lord, Append the current fingertip position to the active colour's stroke buffer
    only when pinching is active and the fingertip is below the toolbar.
    So what i would like to make is something that does stuff like -
    When pinch is released, start a new stroke segment (lift-pen behaviour).
    """
    active_ch = channels[state.active_color_idx]

    if is_pinch and index_tip[1] > TOOLBAR_HEIGHT:
        active_ch.append_point(index_tip)
    elif was_pinching and not is_pinch:
        # Pen lifted — seal the current stroke and open a new deque
        active_ch.new_stroke()


def draw_strokes(
    image: np.ndarray,
    channels: List[ColorChannel],
) -> None:

    for ch in channels:
        for stroke in ch.strokes:
            pts = list(stroke)  # newest point is at index 0 (appendleft)
            for k in range(1, len(pts)):
                p1, p2 = pts[k], pts[k - 1]
                if p1 is None or p2 is None:
                    continue
                cv2.line(image, p1, p2, ch.bgr, STROKE_THICKNESS, cv2.LINE_AA)


def draw_fingertip_cursor(
    image: np.ndarray,
    index_tip: Tuple[int, int],
    thumb_tip: Tuple[int, int],
    is_pinch: bool,
    channels: List[ColorChannel],
    active_idx: int,
) -> None:
    """
    I am doing this thing just make it look more eye pleasing -
    Visualise the fingertip position and pinch state as an on-screen cursor.
    - Outer ring uses the active colour
    - Inner fill switches to green when pinching
    I am not a fan of visualization.
    """
    active_color = channels[active_idx].bgr
    inner_color = (0, 220, 80) if is_pinch else COLOR_WHITE

    # Index fingertip cursor
    cv2.circle(image, index_tip, FINGER_DOT_R + 3, active_color, 2, cv2.LINE_AA)
    cv2.circle(image, index_tip, FINGER_DOT_R, inner_color, -1, cv2.LINE_AA)

    # Thumb tip: small subtle dot
    cv2.circle(image, thumb_tip, 5, (180, 180, 180), -1, cv2.LINE_AA)

    # Pinch connector line — visible while pinching to give feedback
    if is_pinch:
        cv2.line(image, index_tip, thumb_tip, active_color, 1, cv2.LINE_AA)


def get_screen_resolution() -> Tuple[int, int]:
    """
    So this stuff, attempts to detect the primary monitor resolution via xrandr (Linux) or it fails, just like me sometimes, it falls back to a safe 1280x720 default.  Returns (width, height).
    """
    try:
        import subprocess

        out = subprocess.check_output(["xrandr"], stderr=subprocess.DEVNULL).decode()
        for line in out.splitlines():
            if " connected primary" in line or (
                " connected" in line and "primary" not in out
            ):
                # e.g. "1920x1080+0+0"
                import re

                m = re.search(r"(\d+)x(\d+)\+", line)
                if m:
                    print("okay, seems like ti words")
                    return int(m.group(1)), int(m.group(2))
    except Exception:
        pass
    # Windows fallback via ctypes
    try:
        import ctypes

        user32 = ctypes.windll.user32
        return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    except Exception:
        pass
    return 1280, 720


def setup_windows(screen_w: int, screen_h: int) -> None:
    # Create and position the Output and Paint windows.
    cv2.namedWindow("Air Paint — Camera", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("Air Paint — Camera", screen_w, screen_h)
    cv2.moveWindow("Air Paint — Camera", 0, 0)

    cv2.namedWindow("Air Paint — Canvas", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("Air Paint — Canvas", screen_w // 2, screen_h // 2)
    cv2.moveWindow("Air Paint — Canvas", screen_w // 4, screen_h // 4)


def main() -> None:
    # MediaPipe setup
    mp_hands = mp.solutions.hands
    mp_draw = mp.solutions.drawing_utils
    print("yeah i like to play cricket")
    hand_spec = mp_draw.DrawingSpec(color=(0, 200, 100), thickness=2, circle_radius=3)
    conn_spec = mp_draw.DrawingSpec(color=(80, 80, 80), thickness=1)

    hands = mp_hands.Hands(
        static_image_mode=False,
        max_num_hands=1,
        min_detection_confidence=0.75,
        min_tracking_confidence=0.65,
    )

    # Camera setup
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        raise RuntimeError("Cannot open webcam. Check your camera index.")

    # Attempt to read actual camera resolution
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    ret, probe = cap.read()
    if not ret:
        raise RuntimeError("Failed to read from webcam.")

    cam_h, cam_w = probe.shape[:2]
    screen_w, screen_h = get_screen_resolution()

    # Initialise UI components
    channels = build_color_channels(cam_w)
    canvas = initialize_canvas(cam_w, cam_h)
    state = AppState(frame_w=cam_w, frame_h=cam_h)
    setup_windows(screen_w, screen_h)
    print("it is working")
    was_pinching = False  # previous frame's pinch state (for pen-lift detection)

    print("[INFO] Air Paint running — press 'Q' to quit, 'S' to save canvas.")

    # Main loop
    while True:
        ret, frame = cap.read()
        if not ret:
            print("[WARN] Dropped frame — skipping.")
            continue

        # Mirror the frame so it feels like a mirror (natural for painting)
        frame = cv2.flip(frame, 1)

        # Convert to RGB for MediaPipe (it expects RGB)
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = hands.process(frame_rgb)

        # Draw toolbar on both frame and canvas
        draw_toolbar(frame, channels, state.active_color_idx, state.is_drawing)
        draw_toolbar(canvas, channels, state.active_color_idx, state.is_drawing)

        # Hand processing
        hand_data = process_hand_landmarks(result, cam_w, cam_h)

        if hand_data is not None:
            index_tip, thumb_tip = hand_data

            # Draw the hand skeleton on the camera frame only
            mp_draw.draw_landmarks(
                frame,
                result.multi_hand_landmarks[0],
                mp_hands.HAND_CONNECTIONS,
                hand_spec,
                conn_spec,
            )

            # Compute pinch distance and update drawing state
            dist = compute_pinch_distance(index_tip, thumb_tip)
            state.is_drawing = update_pinch_state(dist, state.is_drawing)

            # Toolbar interaction (index finger only, not while pinching)
            ui_triggered = handle_ui_interaction(
                index_tip, state.is_drawing, channels, state
            )

            if not ui_triggered:
                # Record the stroke point if pinching below the toolbar
                record_drawing_point(
                    index_tip, state.is_drawing, was_pinching, channels, state
                )

            # Fingertip cursor overlay
            draw_fingertip_cursor(
                frame,
                index_tip,
                thumb_tip,
                state.is_drawing,
                channels,
                state.active_color_idx,
            )

        else:
            # No hand detected: seal any open stroke to prevent smearing
            if was_pinching:
                channels[state.active_color_idx].new_stroke()
            state.is_drawing = False

        was_pinching = state.is_drawing

        # Render all strokes onto both surfaces
        draw_strokes(frame, channels)
        draw_strokes(canvas, channels)

        # Display
        cv2.imshow("Air Paint — Camera", frame)
        cv2.imshow("Air Paint — Canvas", canvas)

        print("everything is working fine here")
        # Keyboard controls
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            print("[INFO] Quitting.")
            print("JUST DIEEEEEE IDIOT")
            break
        elif key == ord("s"):
            path = "air_paint_canvas.png"
            cv2.imwrite(path, canvas)
            print(f"[INFO] Canvas saved to {path}")
        elif key == ord("c"):
            # Keyboard shortcut to clear all strokes
            for ch in channels:
                ch.clear()
            canvas = initialize_canvas(cam_w, cam_h)
            print("[INFO] Canvas cleared.")

    # Cleanup
    cap.release()
    cv2.destroyAllWindows()
    hands.close()
    print("[INFO] Resources released.")


if __name__ == "__main__":
    main()
