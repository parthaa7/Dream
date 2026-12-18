import math
import time
import threading
from collections import deque
import cv2
import mediapipe as mp
from modules.os_control import set_brightness, set_volume, get_volume, get_brightness


class GestureController:
    def __init__(self):
        self._running = False
        self._cam_thread: threading.Thread | None = None
        self._os_thread: threading.Thread | None = None

        self._lock = threading.Lock()
        self._os_event = threading.Event()
        self._target_bri: int | None = None
        self._target_vol: int | None = None
        self._applied_bri: int = -1
        self._applied_vol: int = -1

    def start(self) -> str:
        if self._running:
            return "Gesture control is already active."
        self._running = True
        self._applied_bri = get_brightness()
        self._applied_vol = get_volume()
        self._os_event.clear()
        self._os_thread = threading.Thread(target=self._os_worker, daemon=True)
        self._cam_thread = threading.Thread(target=self._camera_loop, daemon=True)
        self._os_thread.start()
        self._cam_thread.start()
        return "Hand gesture control enabled. Pinch for brightness, or move two fingers up and down for volume."

    def stop(self) -> str:
        if not self._running:
            return "Gesture control is already off."
        self._running = False
        self._os_event.set()
        return "Hand gesture control disabled."

    def _queue_os(self, *, bri: int | None = None, vol: int | None = None):
        with self._lock:
            if bri is not None:
                self._target_bri = bri
            if vol is not None:
                self._target_vol = vol
        self._os_event.set()

    def _os_worker(self):
        """Event-driven OS updater: 0% CPU when idle, instant response when triggered."""
        while self._running:
            self._os_event.wait(timeout=0.5)
            self._os_event.clear()
            if not self._running:
                break
            with self._lock:
                bri = self._target_bri
                vol = self._target_vol
            if bri is not None and bri != self._applied_bri:
                try:
                    set_brightness(bri)
                    self._applied_bri = bri
                except Exception:
                    pass
            if vol is not None and vol != self._applied_vol:
                try:
                    set_volume(vol)
                    self._applied_vol = vol
                except Exception:
                    pass

    @staticmethod
    def _finger_extended(lm, tip: int, pip: int, ratio: float = 1.18) -> bool:
        d_tip = math.hypot(lm[tip].x - lm[0].x, lm[tip].y - lm[0].y)
        d_pip = math.hypot(lm[pip].x - lm[0].x, lm[pip].y - lm[0].y)
        return d_tip > d_pip * ratio

    @staticmethod
    def _adaptive_smooth(raw: float, prev: float | None, min_alpha: float = 0.15, max_alpha: float = 0.65, scale: float = 0.08) -> float:
        if prev is None:
            return raw
        speed = abs(raw - prev)
        alpha = min(max_alpha, min_alpha + (speed / scale) * (max_alpha - min_alpha))
        return alpha * raw + (1.0 - alpha) * prev

    def _camera_loop(self):
        mp_hands = mp.solutions.hands
        mp_draw = mp.solutions.drawing_utils

        cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            print("\n[Gesture] ERROR: Could not open webcam.")
            self._running = False
            return

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 30)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        active_mode = "LOCKED"
        candidate_mode = "LOCKED"
        candidate_frames = 0
        ENTER_FRAMES = 5

        bri_cooldown_until = 0.0
        bri_buffer = deque(maxlen=4)

        smooth_pinch: float | None = None
        smooth_y: float | None = None
        prev_smooth_y: float | None = None
        y_accum = 0.0
        current_vol = self._applied_vol
        current_bri = self._applied_bri

        prev_frame_t = time.perf_counter()
        fps = 0.0

        with mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            model_complexity=0,
            min_detection_confidence=0.65,
            min_tracking_confidence=0.65,
        ) as hands:
            while self._running:
                ok, frame = cap.read()
                if not ok:
                    time.sleep(0.01)
                    continue

                frame = cv2.flip(frame, 1)
                h, w, _ = frame.shape
                now = time.time()

                # Run MediaPipe on downscaled 320x240 frame for high FPS & low CPU
                small_rgb = cv2.cvtColor(cv2.resize(frame, (320, 240)), cv2.COLOR_BGR2RGB)
                small_rgb.flags.writeable = False
                results = hands.process(small_rgb)

                detected_mode = "LOCKED"
                lm = None

                if results.multi_hand_landmarks:
                    hand_lms = results.multi_hand_landmarks[0]
                    mp_draw.draw_landmarks(frame, hand_lms, mp_hands.HAND_CONNECTIONS)
                    lm = hand_lms.landmark

                    index_up = self._finger_extended(lm, 8, 6, 1.22)
                    middle_up = self._finger_extended(lm, 12, 10, 1.18)
                    ring_up = self._finger_extended(lm, 16, 14, 1.15)
                    pinky_up = self._finger_extended(lm, 20, 18, 1.15)

                    if index_up and middle_up and not ring_up and not pinky_up:
                        detected_mode = "VOLUME"
                    elif index_up and not middle_up and not ring_up and not pinky_up:
                        detected_mode = "BRIGHTNESS"
                    else:
                        detected_mode = "LOCKED"

                # 1. Instant lock on fist / open palm / no hand
                if detected_mode == "LOCKED":
                    if active_mode == "VOLUME":
                        bri_cooldown_until = now + 0.55
                    active_mode = "LOCKED"
                    candidate_mode = "LOCKED"
                    candidate_frames = 0
                    bri_buffer.clear()
                    smooth_pinch = None
                    smooth_y = None
                    prev_smooth_y = None
                    y_accum = 0.0

                # 2. Block direct Volume -> Brightness jump while closing fingers
                elif active_mode == "VOLUME" and detected_mode == "BRIGHTNESS":
                    bri_cooldown_until = now + 0.55
                    active_mode = "LOCKED"
                    candidate_mode = "LOCKED"
                    candidate_frames = 0
                    smooth_y = None
                    prev_smooth_y = None
                    y_accum = 0.0

                # 3. Debounced entry into BRIGHTNESS or VOLUME
                else:
                    if detected_mode == "BRIGHTNESS" and now < bri_cooldown_until:
                        candidate_mode = "LOCKED"
                        candidate_frames = 0
                    else:
                        if detected_mode == candidate_mode:
                            candidate_frames += 1
                        else:
                            candidate_mode = detected_mode
                            candidate_frames = 1

                        if candidate_frames >= ENTER_FRAMES and active_mode != candidate_mode:
                            active_mode = candidate_mode
                            bri_buffer.clear()
                            smooth_pinch = None
                            smooth_y = None
                            prev_smooth_y = None
                            y_accum = 0.0

                status = "LOCKED (Idle)"
                color = (0, 165, 255)
                bar_val: int | None = None

                if lm is not None and active_mode == "BRIGHTNESS" and detected_mode == "BRIGHTNESS":
                    x1, y1 = int(lm[4].x * w), int(lm[4].y * h)
                    x2, y2 = int(lm[8].x * w), int(lm[8].y * h)
                    hand_size = math.hypot(lm[9].x - lm[0].x, lm[9].y - lm[0].y) + 1e-6
                    raw_ratio = math.hypot(lm[8].x - lm[4].x, lm[8].y - lm[4].y) / hand_size

                    smooth_pinch = self._adaptive_smooth(raw_ratio, smooth_pinch, 0.15, 0.65, 0.15)
                    pct = int(max(0, min(100, (smooth_pinch - 0.18) / (1.02 - 0.18) * 100)))
                    pct = (pct // 2) * 2  # smooth 2% steps

                    bri_buffer.append(pct)
                    if len(bri_buffer) == bri_buffer.maxlen:
                        stable_pct = bri_buffer[0]
                        if abs(stable_pct - current_bri) >= 2:
                            current_bri = stable_pct
                            self._queue_os(bri=stable_pct)

                    color = (0, 220, 255)
                    status = f"BRIGHTNESS: {current_bri}%"
                    bar_val = current_bri
                    cv2.circle(frame, (x1, y1), 7, color, -1)
                    cv2.circle(frame, (x2, y2), 7, color, -1)
                    cv2.line(frame, (x1, y1), (x2, y2), color, 3)

                elif lm is not None and active_mode == "VOLUME" and detected_mode == "VOLUME":
                    mid_x = (lm[8].x + lm[12].x) / 2.0
                    raw_y = (lm[8].y + lm[12].y) / 2.0

                    if smooth_y is None:
                        smooth_y = raw_y
                        prev_smooth_y = raw_y
                    else:
                        smooth_y = self._adaptive_smooth(raw_y, smooth_y, 0.18, 0.70, 0.06)
                        dy = prev_smooth_y - smooth_y
                        prev_smooth_y = smooth_y

                        if abs(dy) > 0.0025:
                            y_accum += dy

                        step_y = 0.015  # fluid 2% volume steps
                        if abs(y_accum) >= step_y:
                            steps = int(y_accum / step_y)
                            y_accum -= steps * step_y
                            new_vol = max(0, min(100, current_vol + steps * 2))
                            if new_vol != current_vol:
                                current_vol = new_vol
                                self._queue_os(vol=current_vol)

                    color = (0, 255, 140)
                    status = f"VOLUME: {current_vol}% (2 Fingers UP / DOWN)"
                    bar_val = current_vol
                    px, py = int(mid_x * w), int(smooth_y * h)
                    cv2.circle(frame, (px, py), 9, color, -1)

                # Draw clean vertical HUD bar when active
                if bar_val is not None:
                    bx, top_y, bot_y = w - 36, 65, h - 45
                    fill_y = int(bot_y - (bar_val / 100.0) * (bot_y - top_y))
                    cv2.rectangle(frame, (bx, top_y), (bx + 18, bot_y), (60, 60, 60), 2)
                    cv2.rectangle(frame, (bx, fill_y), (bx + 18, bot_y), color, -1)

                # FPS counter
                cur_t = time.perf_counter()
                fps = 0.9 * fps + 0.1 * (1.0 / max(1e-6, cur_t - prev_frame_t))
                prev_frame_t = cur_t

                cv2.putText(frame, status, (15, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.68, color, 2)
                cv2.putText(frame, f"{int(fps)} FPS", (w - 85, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (160, 160, 160), 1)
                cv2.imshow("AURIX Gestures (Press Q to close)", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    self._running = False
                    break

                # Throttle slightly when no hand is in frame to save CPU
                if lm is None:
                    time.sleep(0.025)

        cap.release()
        cv2.destroyAllWindows()
