"""
Main module for the Embedded AI-Assisted Driver Monitoring System.

Run this file:
    python main.py

The GUI/frontend is separated into gui.py.
"""

import csv
import io
import json
import math
import threading
import time
import wave
from collections import deque
from pathlib import Path
from functools import lru_cache
from typing import Dict, Any

import cv2
from ultralytics import YOLO

from gui import DriverMonitorGUI

try:
    import winsound  # Windows only
except ImportError:
    winsound = None


# =========================================================
# CONFIG
# =========================================================
BASE_DIR = Path(__file__).resolve().parent
MODEL_CANDIDATES = [
    BASE_DIR / "best2.pt",
    Path(r"C:\Users\dangu\Desktop\Embedded Systems\Drowsy Driver\best2.pt"),
]
LOG_FILE = BASE_DIR / "driver_events.csv"
SETTINGS_FILE = BASE_DIR / "driver_settings.json"
CAMERA_INDEX = 0
DEFAULT_ALERT_VOLUME = 70

CLOSED_CLASS = "closed"
YAWN_CLASS = "yawn"

BLINK_TIME = 0.30
BLINK_WINDOW = 1.00
DROWSY_BLINK_COUNT = 3

DROWSY_EYE_TIME = 1.00
MICROSLEEP_TIME = 2.00

YAWN_DURATION_THRESHOLD = 1.50
YAWN_WINDOW = 10.00
YAWN_COUNT_THRESHOLD = 2


def clamp_volume(value: int) -> int:
    return max(0, min(100, int(value)))


def load_saved_volume() -> int:
    if not SETTINGS_FILE.exists():
        return DEFAULT_ALERT_VOLUME
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        return clamp_volume(data.get("alert_volume", DEFAULT_ALERT_VOLUME))
    except Exception:
        return DEFAULT_ALERT_VOLUME


def save_settings() -> None:
    try:
        SETTINGS_FILE.write_text(
            json.dumps({"alert_volume": alert_volume}, indent=2),
            encoding="utf-8",
        )
    except Exception:
        # Do not crash the demo because of settings file errors.
        pass


# =========================================================
# SHARED STATE
# =========================================================
state_lock = threading.Lock()

running = False
alarm_active = False

status_text = "READY"
system_message = "System ready. Press START to begin monitoring."
blink_count = 0
yawn_count = 0
closed_duration_display = 0.0
fps_display = 0.0
inference_display = 0.0
detection_count = 0
latest_frame_rgb = None
alert_volume = load_saved_volume()

event_history = deque(maxlen=7)


# =========================================================
# UTILS
# =========================================================
def resolve_model_path() -> str:
    for path in MODEL_CANDIDATES:
        if path.exists():
            return str(path)
    return str(MODEL_CANDIDATES[0])


def log_event(state: str, reason: str) -> None:
    timestamp = time.strftime("%H:%M:%S")
    row = [time.strftime("%Y-%m-%d %H:%M:%S"), state, reason]

    event_history.appendleft(f"{timestamp}  |  {state:<10}  |  {reason}")

    file_exists = LOG_FILE.exists()
    try:
        with LOG_FILE.open("a", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            if not file_exists:
                writer.writerow(["timestamp", "state", "reason"])
            writer.writerow(row)
    except Exception:
        # Do not crash the demo because of logging errors.
        pass


def update_state(**kwargs) -> None:
    globals_dict = globals()
    with state_lock:
        for key, value in kwargs.items():
            globals_dict[key] = value


# =========================================================
# SOUND
# =========================================================
def get_alert_volume() -> int:
    with state_lock:
        return clamp_volume(alert_volume)


def set_alert_volume(volume: int) -> None:
    global alert_volume
    with state_lock:
        alert_volume = clamp_volume(volume)
    save_settings()


@lru_cache(maxsize=64)
def create_beep_wav_bytes(frequency: int, duration_ms: int, volume: int) -> bytes:
    """Create an in-memory WAV beep whose amplitude reflects the selected volume.

    This avoids creating temporary .wav files in the project folder.
    The result is cached in memory for repeated alerts with the same settings.
    """
    sample_rate = 44100
    duration = duration_ms / 1000.0
    volume = clamp_volume(volume)
    amplitude = int(32767 * 0.45 * (volume / 100.0))
    sample_count = int(sample_rate * duration)

    frames = bytearray()
    for index in range(sample_count):
        sample = int(amplitude * math.sin(2 * math.pi * frequency * index / sample_rate))
        frames.extend(sample.to_bytes(2, byteorder="little", signed=True))

    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(frames)

    return buffer.getvalue()


def play_alert_sound(frequency: int, duration_ms: int, async_play: bool = True) -> None:
    volume = get_alert_volume()
    if volume <= 0 or winsound is None:
        return

    def _play() -> None:
        try:
            wav_bytes = create_beep_wav_bytes(frequency, duration_ms, volume)
            # SND_MEMORY cannot be combined with SND_ASYNC, so async playback is
            # handled by running this blocking call inside a daemon thread.
            winsound.PlaySound(wav_bytes, winsound.SND_MEMORY)
        except Exception:
            # Fallback: winsound.Beep has no volume control, but still works on Windows.
            try:
                winsound.Beep(frequency, duration_ms)
            except Exception:
                pass

    if async_play:
        threading.Thread(target=_play, daemon=True).start()
    else:
        _play()


def play_drowsy_alert() -> None:
    play_alert_sound(1000, 300, async_play=True)


def play_microsleep_alarm() -> None:
    global alarm_active
    while alarm_active:
        play_alert_sound(1500, 400, async_play=False)
        time.sleep(0.1)


def test_alert_volume() -> None:
    play_alert_sound(1200, 300, async_play=True)


# =========================================================
# DETECTION THREAD
# =========================================================
def run_detection() -> None:
    global running, alarm_active
    global status_text, system_message, blink_count, yawn_count
    global closed_duration_display, fps_display, inference_display, detection_count
    global latest_frame_rgb

    model_path = resolve_model_path()

    try:
        model = YOLO(model_path, task="detect")
    except Exception as error:
        update_state(
            running=False,
            status_text="ERROR",
            system_message=f"Model load failed: {error}",
        )
        return

    cap = cv2.VideoCapture(CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    if not cap.isOpened():
        update_state(
            running=False,
            status_text="ERROR",
            system_message="Camera open failed. Try CAMERA_INDEX = 1.",
        )
        return

    closed_start_time = None
    yawn_start_time = None
    blink_timestamps = []
    yawn_timestamps = []
    previous_status = "READY"
    last_loop_time = time.time()

    update_state(system_message="Monitoring active. Local camera + YOLO detection running.")

    while running:
        ret, frame = cap.read()
        if not ret:
            update_state(system_message="Camera frame read failed.")
            break

        try:
            # verbose=False prevents YOLO from printing detection speed every frame.
            results = model(frame, verbose=False)
        except Exception as error:
            update_state(system_message=f"Inference failed: {error}")
            break

        boxes = results[0].boxes
        detected_closed = False
        detected_yawn = False
        detection_num = 0

        if boxes is not None:
            detection_num = len(boxes)
            for box in boxes:
                cls_id = int(box.cls[0])
                class_name = model.names[cls_id]

                if class_name == CLOSED_CLASS:
                    detected_closed = True
                elif class_name == YAWN_CLASS:
                    detected_yawn = True

        current_time = time.time()

        # ------------------ EYES ------------------
        if detected_closed:
            if closed_start_time is None:
                closed_start_time = current_time
            closed_duration = current_time - closed_start_time
        else:
            if closed_start_time is not None:
                duration = current_time - closed_start_time
                if duration < BLINK_TIME:
                    blink_timestamps.append(current_time)
            closed_start_time = None
            closed_duration = 0.0

        # ------------------ YAWN ------------------
        if detected_yawn:
            if yawn_start_time is None:
                yawn_start_time = current_time
            yawn_duration = current_time - yawn_start_time
        else:
            if yawn_start_time is not None:
                duration = current_time - yawn_start_time
                if duration >= YAWN_DURATION_THRESHOLD:
                    yawn_timestamps.append(current_time)
            yawn_start_time = None
            yawn_duration = 0.0

        # ------------------ CLEAN TIME WINDOWS ------------------
        blink_timestamps = [t for t in blink_timestamps if current_time - t < BLINK_WINDOW]
        yawn_timestamps = [t for t in yawn_timestamps if current_time - t < YAWN_WINDOW]

        current_blinks = len(blink_timestamps)
        current_yawns = len(yawn_timestamps)

        # ------------------ DECISION LOGIC ------------------
        if detected_closed and closed_duration >= MICROSLEEP_TIME:
            next_status = "MICROSLEEP"
            reason = f"Eye closed {closed_duration:.2f}s"
        elif (
            (detected_closed and closed_duration >= DROWSY_EYE_TIME)
            or current_blinks >= DROWSY_BLINK_COUNT
            or current_yawns >= YAWN_COUNT_THRESHOLD
            or (detected_yawn and yawn_duration >= YAWN_DURATION_THRESHOLD)
        ):
            next_status = "DROWSY"
            if detected_closed and closed_duration >= DROWSY_EYE_TIME:
                reason = f"Long eye closure {closed_duration:.2f}s"
            elif detected_yawn and yawn_duration >= YAWN_DURATION_THRESHOLD:
                reason = f"Yawn detected {yawn_duration:.2f}s"
            elif current_yawns >= YAWN_COUNT_THRESHOLD:
                reason = f"Frequent yawns: {current_yawns}"
            else:
                reason = f"Frequent blinks: {current_blinks}"
        else:
            next_status = "AWAKE"
            reason = "Normal monitoring"

        # ------------------ SOUND + EVENT LOGIC ------------------
        if next_status == "DROWSY" and previous_status != "DROWSY":
            threading.Thread(target=play_drowsy_alert, daemon=True).start()
            log_event("DROWSY", reason)

        if next_status == "MICROSLEEP":
            if not alarm_active:
                alarm_active = True
                threading.Thread(target=play_microsleep_alarm, daemon=True).start()
            if previous_status != "MICROSLEEP":
                log_event("MICROSLEEP", reason)
        else:
            alarm_active = False

        previous_status = next_status

        # ------------------ FRAME FOR GUI ------------------
        annotated = results[0].plot()
        annotated_rgb = cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB)

        elapsed = max(time.time() - last_loop_time, 1e-6)
        instant_fps = 1.0 / elapsed
        last_loop_time = time.time()
        inference_ms = float(results[0].speed.get("inference", 0.0)) if hasattr(results[0], "speed") else 0.0

        with state_lock:
            status_text = next_status
            blink_count = current_blinks
            yawn_count = current_yawns
            closed_duration_display = closed_duration
            fps_display = 0.85 * fps_display + 0.15 * instant_fps if fps_display else instant_fps
            inference_display = inference_ms
            detection_count = detection_num
            latest_frame_rgb = annotated_rgb
            system_message = reason

        # Small sleep prevents GUI starvation on some laptops.
        time.sleep(0.001)

    cap.release()
    update_state(
        running=False,
        alarm_active=False,
        status_text="STOPPED" if status_text != "ERROR" else status_text,
        system_message="Monitoring stopped." if status_text != "ERROR" else system_message,
    )


# =========================================================
# GUI CALLBACKS
# =========================================================
def start_detection() -> None:
    global running
    with state_lock:
        if running:
            return
        running = True

    update_state(
        status_text="RUNNING",
        system_message="Loading model and opening camera...",
    )
    threading.Thread(target=run_detection, daemon=True).start()


def stop_detection() -> None:
    global running, alarm_active
    update_state(
        running=False,
        alarm_active=False,
        status_text="STOPPED" if status_text != "ERROR" else status_text,
        system_message="Monitoring stopped." if status_text != "ERROR" else system_message,
    )


def reset_log() -> None:
    event_history.clear()


def get_gui_state() -> Dict[str, Any]:
    with state_lock:
        frame = None if latest_frame_rgb is None else latest_frame_rgb.copy()
        return {
            "status": status_text,
            "message": system_message,
            "blink_count": blink_count,
            "yawn_count": yawn_count,
            "eye_closed": closed_duration_display,
            "fps": fps_display,
            "inference_ms": inference_display,
            "detection_count": detection_count,
            "frame_rgb": frame,
            "events": list(event_history),
            "running": running,
            "volume": alert_volume,
        }


# =========================================================
# ENTRY POINT
# =========================================================
def main() -> None:
    app = DriverMonitorGUI(
        get_state=get_gui_state,
        on_start=start_detection,
        on_stop=stop_detection,
        on_reset_log=reset_log,
        on_volume_change=set_alert_volume,
        on_test_volume=test_alert_volume,
    )
    app.run()


if __name__ == "__main__":
    main()
