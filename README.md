# Embedded AI-Assisted Driver Monitoring System

A real-time embedded driver monitoring prototype that detects driver drowsiness and probable microsleep events from a single front-facing camera. The system runs fully on-device, uses a lightweight YOLO-based vision model, and provides visual and acoustic warnings when fatigue-related behavior is detected.

This project was developed as an embedded systems prototype by Michael Rittcher  ·  Hussam Al Khayal  ·  박종민  ·  Dan Nguyen
.

## Overview

Microsleep at the wheel can last only a few seconds, but at highway speed that is enough to travel a dangerous distance without active driver control. This project explores whether a low-cost embedded setup can detect early fatigue signs in real time using only a camera and lightweight AI.

The prototype classifies the driver into three states:

- **Awake**: normal monitoring state, eyes open or only short blinks detected
- **Drowsy**: early fatigue indicators such as long eye closure, frequent blinking, or yawning
- **Microsleep**: critical state triggered by sustained eye closure

When drowsiness or microsleep is detected, the system warns the driver and logs the event locally with a timestamp and reason.

## Key Features

- Real-time camera-based driver monitoring
- YOLO-based detection of closed eyes and yawning
- Three-state decision logic: `AWAKE`, `DROWSY`, `MICROSLEEP`
- Acoustic warning system with volume control
- Continuous alarm during microsleep events
- Local CSV event logging with timestamps
- Tkinter-based live dashboard
- Threaded architecture for responsive GUI and detection loop
- Fully on-device processing with no cloud dependency
- Footage-free logging for better privacy

## System Pipeline

The system processes every camera frame through the following pipeline:

1. **Capture**  
   A front-facing camera captures a live video stream at approximately 640x480 resolution.

2. **Detect**  
   A YOLO model runs inference on each frame and detects fatigue-related classes such as closed eyes and yawning.

3. **Measure**  
   The system tracks how long the eyes remain closed and counts blink or yawn events within sliding time windows.

4. **Decide**  
   A simple state machine converts detection signals into one of three driver states: Awake, Drowsy, or Microsleep.

5. **Alert and Log**  
   The system triggers a warning sound when thresholds are exceeded and appends the event to a local CSV log.

## Detection Logic

The system does not treat a single closed-eye frame as dangerous. Instead, it measures duration and event frequency to separate normal blinking from possible fatigue.

| Signal | Threshold | Result |
| --- | --- | --- |
| Short blink | Closed eyes for less than 0.30 seconds | Counted as a blink |
| Frequent blinking | At least 3 blinks within 1 second | Drowsy |
| Long eye closure | Eyes closed for at least 1.00 second | Drowsy |
| Microsleep-like closure | Eyes closed for at least 2.00 seconds | Microsleep |
| Yawn held | Yawn detected for at least 1.50 seconds | Counted as a yawn |
| Frequent yawning | At least 2 yawns within 10 seconds | Drowsy |

The most severe state always wins. For example, if the microsleep threshold is reached, the system immediately enters the `MICROSLEEP` state even if other drowsiness signals are also present.

## Why YOLO Instead of Landmark Geometry?

Classical driver monitoring systems often use facial landmarks and metrics such as EAR or PERCLOS. This project uses a trained YOLO detector instead.

YOLO was chosen because it can directly detect states such as closed eyes and yawning, making the system more robust to:

- Head pose changes
- Glasses
- Lighting variation
- Partial facial movement
- Threshold tuning differences between people

The trade-off is that a trained object detection model requires labeled data and model weights. In this project, the trained weights are loaded from `best2.pt`.

## Hardware

The prototype is designed for a low-cost embedded setup:

- Raspberry Pi 4 / 5 class embedded board
- USB camera or Raspberry Pi camera
- Buzzer for acoustic alerts
- LED for visual alert feedback
- Optional push button for start, stop, or reset controls

## Software Stack

- **Python**: main implementation language
- **OpenCV**: camera capture and frame handling
- **Ultralytics YOLO**: fatigue-related object detection
- **Tkinter**: live dashboard GUI
- **Pillow / PIL**: rendering camera frames in the GUI
- **CSV logging**: local event storage
- **winsound / wave**: in-memory alert sound generation
- **threading**: background detection and non-blocking alert playback

## Project Structure

A typical project layout is expected to look similar to this:

```text
.
├── main.py                 # Detection loop, YOLO inference, state machine, alerts, logging
├── gui.py                  # Tkinter dashboard and user interface
├── best2.pt                # Trained YOLO model weights
├── driver_events.csv       # Generated event log file
├── requirements.txt        # Python dependencies
└── README.md               # Project documentation
```

Depending on the final repository layout, file names may differ slightly.

## Architecture

The software is separated into two main parts:

### `main.py`

Responsible for:

- Opening the camera stream
- Loading the YOLO model
- Running per-frame inference
- Tracking eye closure duration
- Counting blinks and yawns
- Updating the driver state machine
- Triggering alarms
- Writing events to `driver_events.csv`

### `gui.py`

Responsible for:

- Displaying the live camera feed
- Showing the current driver state
- Displaying metrics such as eye-closed time, blink count, yawn count, and FPS
- Showing the eye-closure risk bar
- Displaying recent logged events
- Providing controls such as start, stop, reset, volume, and test sound

The detection logic and GUI communicate through callbacks and shared state protected by a thread lock. This keeps the user interface responsive while inference runs in the background.

## Threading Model

The project uses multiple threads to avoid blocking the GUI:

- **Detection thread**: reads frames, runs YOLO inference, and updates the state machine
- **GUI main thread**: redraws the dashboard, video feed, metric cards, risk bar, and event log
- **Alarm thread**: plays warning sounds without pausing detection

A shared `state_lock` protects variables such as the current frame, driver status, blink count, yawn count, FPS, and volume.

## Alerts

The alert system is designed to be non-intrusive but clear:

- `DROWSY`: one warning beep when the state is entered
- `MICROSLEEP`: continuous alarm until the driver's eyes reopen
- `AWAKE`: no alert

Instead of shipping static `.wav` files, the system can synthesize beep sounds directly in memory as sine waves. The volume is scaled by the GUI volume slider, and generated sounds can be cached for instant playback.

## Event Logging

Events are written to a local CSV file named `driver_events.csv`.

Each row contains:

- Timestamp
- Driver state
- Human-readable reason

Example:

```csv
timestamp,state,reason
18:24:34,MICROSLEEP,Eye closed 2.04s
18:24:43,DROWSY,Yawn detected 1.59s
18:24:52,DROWSY,Frequent yawns: 2
18:25:05,MICROSLEEP,Eye closed 2.10s
18:25:36,DROWSY,Frequent blinks: 3
```

Only event rows are stored. The system does not store or upload video footage.


# Using the application

1. Press **START** to open the camera and begin detection.
2. Watch the live camera view and driver-state dashboard.
3. Use the volume slider and **TEST** button to adjust alert loudness.
4. Review detected events in the on-screen log or in `driver_events.csv`.
5. Press **STOP** or close the application to end monitoring.

# Datesets
- https://universe.roboflow.com/csi2/eyes_mouth4
- https://universe.roboflow.com/class-wz5a4/kun_amn/browse?queryText=&pageSize=50&startingIndex=0&browseQuery=true

# Team
# Youtube Link

https://youtu.be/A3KIKp8_GpI


Team D

- Michael Rittcher
- 박종민
- Dan Nguyen
- Hussam Al Khayal

- 

## Disclaimer

This project detects probable drowsiness and microsleep-like behavior based on visual signals. It does not medically verify sleep or fatigue. It should only be used as a research and demonstration prototype, not as a production safety system.
