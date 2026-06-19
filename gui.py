"""
GUI module for the Embedded AI-Assisted Driver Monitoring System.

This file contains only the Tkinter dashboard/frontend.
The detection logic is kept in main.py and connected through callbacks.
"""

import tkinter as tk
from typing import Callable, Dict, Any, Optional

from PIL import Image, ImageTk


# =========================================================
# THEME
# =========================================================
BG = "#08111F"
PANEL = "#101A2E"
CARD = "#16233A"
CARD_DARK = "#0D1728"
BORDER = "#26364F"
TEXT = "#EAF2FF"
MUTED = "#95A3B8"
GREEN = "#22C55E"
AMBER = "#F59E0B"
RED = "#EF4444"
BLUE = "#38BDF8"
GRAY = "#64748B"


class DriverMonitorGUI:
    """Tkinter dashboard for the driver monitoring prototype."""

    def __init__(
        self,
        get_state: Callable[[], Dict[str, Any]],
        on_start: Callable[[], None],
        on_stop: Callable[[], None],
        on_reset_log: Optional[Callable[[], None]] = None,
        on_volume_change: Optional[Callable[[int], None]] = None,
        on_test_volume: Optional[Callable[[], None]] = None,
    ):
        self.get_state = get_state
        self.on_start = on_start
        self.on_stop = on_stop
        self.on_reset_log = on_reset_log
        self.on_volume_change = on_volume_change
        self.on_test_volume = on_test_volume

        # Tkinter variables must be created after the root window exists.
        self.root = tk.Tk()
        self.root.title("Embedded AI-Assisted Driver Monitoring System")
        self.root.geometry("1180x720")
        self.root.minsize(1050, 650)
        self.root.configure(bg=BG)
        self.root.protocol("WM_DELETE_WINDOW", self.exit_program)

        self.volume_var = tk.IntVar(master=self.root, value=70)
        self._syncing_volume = False

        self._build_layout()

    # =====================================================
    # PUBLIC API
    # =====================================================
    def run(self) -> None:
        self.update_gui()
        self.root.mainloop()

    # =====================================================
    # STYLE HELPERS
    # =====================================================
    @staticmethod
    def status_color(status: str) -> str:
        if status == "AWAKE":
            return GREEN
        if status == "DROWSY":
            return AMBER
        if status in ("MICROSLEEP", "ASLEEP"):
            return RED
        if status == "RUNNING":
            return BLUE
        if status == "ERROR":
            return RED
        return GRAY

    def make_card(self, parent, row, col, title, value="--", unit="", color=TEXT):
        frame = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        frame.grid(row=row, column=col, sticky="nsew", padx=6, pady=6)
        frame.grid_columnconfigure(0, weight=1)

        title_label = tk.Label(
            frame,
            text=title.upper(),
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 9, "bold"),
        )
        title_label.pack(anchor="w", padx=14, pady=(12, 2))

        value_label = tk.Label(
            frame,
            text=value,
            bg=CARD,
            fg=color,
            font=("Segoe UI", 22, "bold"),
        )
        value_label.pack(anchor="w", padx=14, pady=(0, 8))

        unit_label = tk.Label(
            frame,
            text=unit,
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 9),
        )
        unit_label.pack(anchor="w", padx=14, pady=(0, 12))

        return frame, value_label, unit_label

    @staticmethod
    def styled_button(parent, text, command, bg_color):
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg_color,
            fg="white",
            activebackground=bg_color,
            activeforeground="white",
            relief="flat",
            bd=0,
            padx=18,
            pady=10,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        )

    @staticmethod
    def draw_progress(canvas, value, max_value, color):
        canvas.delete("all")
        width = int(canvas.winfo_width() or 260)
        height = int(canvas.winfo_height() or 14)
        canvas.create_rectangle(0, 0, width, height, fill=CARD_DARK, outline="")

        fill_width = max(0, min(width, int((value / max_value) * width)))
        if fill_width > 0:
            canvas.create_rectangle(0, 0, fill_width, height, fill=color, outline="")

        canvas.create_rectangle(0, 0, width - 1, height - 1, outline=BORDER)

    # =====================================================
    # EVENT HANDLERS
    # =====================================================
    def reset_log(self) -> None:
        if self.on_reset_log is not None:
            self.on_reset_log()
        self.log_text.config(state="normal")
        self.log_text.delete("1.0", tk.END)
        self.log_text.insert(tk.END, "No alert events yet.")
        self.log_text.config(state="disabled")

    def volume_changed(self, raw_value) -> None:
        if self._syncing_volume:
            return
        volume = int(float(raw_value))
        self.volume_value_label.config(text=f"{volume}%")
        if self.on_volume_change is not None:
            self.on_volume_change(volume)

    def test_volume(self) -> None:
        if self.on_test_volume is not None:
            self.on_test_volume()

    def exit_program(self) -> None:
        self.on_stop()
        self.root.after(150, self.root.destroy)

    # =====================================================
    # LAYOUT
    # =====================================================
    def _build_layout(self) -> None:
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(1, weight=1)

        # ------------------ Header ------------------
        header = tk.Frame(self.root, bg=BG)
        header.grid(row=0, column=0, sticky="ew", padx=22, pady=(18, 10))
        header.grid_columnconfigure(0, weight=1)

        header_title = tk.Label(
            header,
            text="Embedded AI-Assisted Driver Monitoring System",
            bg=BG,
            fg=TEXT,
            font=("Segoe UI", 20, "bold"),
        )
        header_title.grid(row=0, column=0, sticky="w")


        self.status_pill = tk.Label(
            header,
            text="READY",
            bg=CARD,
            fg=BLUE,
            padx=16,
            pady=8,
            font=("Segoe UI", 10, "bold"),
        )
        self.status_pill.grid(row=0, column=1, sticky="e")

        # ------------------ Body ------------------
        body = tk.Frame(self.root, bg=BG)
        body.grid(row=1, column=0, sticky="nsew", padx=22, pady=8)
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2)
        body.grid_rowconfigure(0, weight=1)

        # Left: video panel
        video_panel = tk.Frame(body, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        video_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        video_panel.grid_columnconfigure(0, weight=1)
        video_panel.grid_rowconfigure(1, weight=1)

        video_header = tk.Frame(video_panel, bg=PANEL)
        video_header.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 8))
        video_header.grid_columnconfigure(0, weight=1)

        video_title = tk.Label(
            video_header,
            text="LIVE CAMERA VIEW",
            bg=PANEL,
            fg=TEXT,
            font=("Segoe UI", 11, "bold"),
        )
        video_title.grid(row=0, column=0, sticky="w")

        self.video_hint = tk.Label(
            video_header,
            text="YOLO annotated output",
            bg=PANEL,
            fg=MUTED,
            font=("Segoe UI", 9),
        )
        self.video_hint.grid(row=0, column=1, sticky="e")

        self.video_label = tk.Label(
            video_panel,
            text="Camera feed will appear here\nPress START MONITORING",
            bg="#050A13",
            fg=MUTED,
            font=("Segoe UI", 16, "bold"),
            justify="center",
        )
        self.video_label.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 16))

        # Right: dashboard
        right_panel = tk.Frame(body, bg=BG)
        right_panel.grid(row=0, column=1, sticky="nsew")
        right_panel.grid_columnconfigure(0, weight=1)
        right_panel.grid_rowconfigure(3, weight=1)

        # Status card
        state_card = tk.Frame(right_panel, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        state_card.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        state_card.grid_columnconfigure(1, weight=1)

        self.status_dot = tk.Canvas(state_card, width=18, height=18, bg=PANEL, highlightthickness=0)
        self.status_dot.grid(row=0, column=0, padx=(18, 8), pady=(16, 0), sticky="nw")
        self.status_dot.create_oval(2, 2, 16, 16, fill=BLUE, outline="")

        state_caption = tk.Label(
            state_card,
            text="DRIVER STATE",
            bg=PANEL,
            fg=MUTED,
            font=("Segoe UI", 9, "bold"),
        )
        state_caption.grid(row=0, column=1, sticky="w", pady=(14, 0))

        self.state_label = tk.Label(
            state_card,
            text="READY",
            bg=PANEL,
            fg=BLUE,
            font=("Segoe UI", 34, "bold"),
        )
        self.state_label.grid(row=1, column=0, columnspan=2, sticky="w", padx=18, pady=(0, 2))

        self.message_label = tk.Label(
            state_card,
            text="System ready. Press START to begin monitoring.",
            bg=PANEL,
            fg=MUTED,
            font=("Segoe UI", 10),
            wraplength=390,
            justify="left",
        )
        self.message_label.grid(row=2, column=0, columnspan=2, sticky="w", padx=18, pady=(0, 14))

        # Metrics cards
        metrics = tk.Frame(right_panel, bg=BG)
        metrics.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        metrics.grid_columnconfigure(0, weight=1)
        metrics.grid_columnconfigure(1, weight=1)

        _, self.eye_value, _ = self.make_card(
            metrics,
            0,
            0,
            "Eye Closed",
            "0.00s",
            "Drowsy >= 1.0s / Microsleep >= 2.0s",
            BLUE,
        )
        _, self.blink_value, _ = self.make_card(metrics, 0, 1, "Blinks", "0", "last 1 second window", TEXT)
        _, self.yawn_value, _ = self.make_card(metrics, 1, 0, "Yawns", "0", "last 10 second window", TEXT)
        _, self.fps_value, _ = self.make_card(metrics, 1, 1, "FPS", "0.0", "target: 10 FPS or higher", GREEN)

        # Eye progress
        progress_panel = tk.Frame(right_panel, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        progress_panel.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        progress_panel.grid_columnconfigure(0, weight=1)

        progress_title = tk.Label(
            progress_panel,
            text="EYE-CLOSURE RISK BAR",
            bg=PANEL,
            fg=TEXT,
            font=("Segoe UI", 10, "bold"),
        )
        progress_title.grid(row=0, column=0, sticky="w", padx=16, pady=(12, 4))

        self.eye_progress = tk.Canvas(progress_panel, height=16, bg=PANEL, highlightthickness=0)
        self.eye_progress.grid(row=1, column=0, sticky="ew", padx=16, pady=(2, 6))

        progress_scale = tk.Label(
            progress_panel,
            text="0s                         1s DROWSY                         2s MICROSLEEP",
            bg=PANEL,
            fg=MUTED,
            font=("Segoe UI", 8),
        )
        progress_scale.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 12))

        # Alert volume + log
        lower_panel = tk.Frame(right_panel, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        lower_panel.grid(row=3, column=0, sticky="nsew")
        lower_panel.grid_columnconfigure(0, weight=1)
        lower_panel.grid_rowconfigure(3, weight=1)

        volume_header = tk.Frame(lower_panel, bg=PANEL)
        volume_header.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 4))
        volume_header.grid_columnconfigure(0, weight=1)

        volume_title = tk.Label(
            volume_header,
            text="ALERT VOLUME",
            bg=PANEL,
            fg=TEXT,
            font=("Segoe UI", 10, "bold"),
        )
        volume_title.grid(row=0, column=0, sticky="w")

        self.volume_value_label = tk.Label(
            volume_header,
            text=f"{self.volume_var.get()}%",
            bg=PANEL,
            fg=BLUE,
            font=("Segoe UI", 10, "bold"),
        )
        self.volume_value_label.grid(row=0, column=1, sticky="e")

        volume_frame = tk.Frame(lower_panel, bg=PANEL)
        volume_frame.grid(row=1, column=0, sticky="ew", padx=16, pady=(2, 10))
        volume_frame.grid_columnconfigure(1, weight=1)

        volume_min = tk.Label(
            volume_frame,
            text="0",
            bg=PANEL,
            fg=MUTED,
            font=("Segoe UI", 8),
        )
        volume_min.grid(row=0, column=0, sticky="w", padx=(0, 8))

        self.volume_scale = tk.Scale(
            volume_frame,
            from_=0,
            to=100,
            orient="horizontal",
            variable=self.volume_var,
            command=self.volume_changed,
            showvalue=False,
            resolution=5,
            bg=PANEL,
            fg=TEXT,
            troughcolor=CARD_DARK,
            activebackground=BLUE,
            highlightthickness=0,
            bd=0,
            sliderlength=18,
            length=260,
        )
        self.volume_scale.grid(row=0, column=1, sticky="ew")

        volume_max = tk.Label(
            volume_frame,
            text="100",
            bg=PANEL,
            fg=MUTED,
            font=("Segoe UI", 8),
        )
        volume_max.grid(row=0, column=2, sticky="e", padx=(8, 12))

        test_btn = self.styled_button(volume_frame, "TEST", self.test_volume, BLUE)
        test_btn.grid(row=0, column=3, sticky="e")

        log_title = tk.Label(
            lower_panel,
            text="EVENT LOG",
            bg=PANEL,
            fg=TEXT,
            font=("Segoe UI", 10, "bold"),
        )
        log_title.grid(row=2, column=0, sticky="nw", padx=16, pady=(8, 0))

        self.log_text = tk.Text(
            lower_panel,
            height=7,
            bg="#07101E",
            fg=MUTED,
            insertbackground=TEXT,
            relief="flat",
            bd=0,
            font=("Consolas", 9),
        )
        self.log_text.grid(row=3, column=0, sticky="nsew", padx=16, pady=(28, 14))
        self.log_text.config(state="disabled")

        # Footer controls
        footer = tk.Frame(self.root, bg=BG)
        footer.grid(row=2, column=0, sticky="ew", padx=22, pady=(4, 18))
        footer.grid_columnconfigure(0, weight=1)


        button_frame = tk.Frame(footer, bg=BG)
        button_frame.grid(row=0, column=1, sticky="e")

        start_btn = self.styled_button(button_frame, "START MONITORING", self.on_start, GREEN)
        start_btn.grid(row=0, column=0, padx=5)
        stop_btn = self.styled_button(button_frame, "STOP", self.on_stop, AMBER)
        stop_btn.grid(row=0, column=1, padx=5)
        reset_btn = self.styled_button(button_frame, "RESET LOG", self.reset_log, GRAY)
        reset_btn.grid(row=0, column=2, padx=5)
        exit_btn = self.styled_button(button_frame, "EXIT", self.exit_program, RED)
        exit_btn.grid(row=0, column=3, padx=5)

    # =====================================================
    # UPDATE LOOP
    # =====================================================
    def update_gui(self) -> None:
        state = self.get_state()

        status = state.get("status", "READY")
        message = state.get("message", "System ready.")
        blinks = state.get("blink_count", 0)
        yawns = state.get("yawn_count", 0)
        eye_closed = state.get("eye_closed", 0.0)
        fps = state.get("fps", 0.0)
        inference_ms = state.get("inference_ms", 0.0)
        detections = state.get("detection_count", 0)
        frame_rgb = state.get("frame_rgb")
        events = state.get("events", [])
        volume = int(state.get("volume", self.volume_var.get()))

        if volume != self.volume_var.get():
            self._syncing_volume = True
            self.volume_var.set(volume)
            self.volume_value_label.config(text=f"{volume}%")
            self._syncing_volume = False

        color = self.status_color(status)

        self.state_label.config(text=status, fg=color)
        self.status_pill.config(text=status, fg=color)
        self.message_label.config(
            text=message,
            fg=color if status in ["DROWSY", "MICROSLEEP", "ASLEEP", "ERROR"] else MUTED,
        )

        self.status_dot.delete("all")
        self.status_dot.create_oval(2, 2, 16, 16, fill=color, outline="")

        self.eye_value.config(text=f"{eye_closed:.2f}s", fg=color if status in ["DROWSY", "MICROSLEEP", "ASLEEP"] else BLUE)
        self.blink_value.config(text=str(blinks), fg=AMBER if blinks >= 3 else TEXT)
        self.yawn_value.config(text=str(yawns), fg=AMBER if yawns >= 2 else TEXT)
        self.fps_value.config(text=f"{fps:.1f}", fg=GREEN if fps >= 10 else AMBER)

        self.draw_progress(self.eye_progress, eye_closed, 2.0, color)

        self.video_hint.config(text=f"detections: {detections}  ·  inference: {inference_ms:.1f} ms")

        if frame_rgb is not None:
            available_w = max(self.video_label.winfo_width(), 640)
            available_h = max(self.video_label.winfo_height(), 480)
            height, width = frame_rgb.shape[:2]
            scale = min(available_w / width, available_h / height)
            new_w = max(1, int(width * scale))
            new_h = max(1, int(height * scale))

            try:
                resample = Image.Resampling.LANCZOS
            except AttributeError:
                resample = Image.LANCZOS

            image = Image.fromarray(frame_rgb).resize((new_w, new_h), resample)
            photo = ImageTk.PhotoImage(image)
            self.video_label.config(image=photo, text="", bg="#050A13")
            self.video_label.image = photo

        self.log_text.config(state="normal")
        self.log_text.delete("1.0", tk.END)
        if events:
            self.log_text.insert(tk.END, "\n".join(events))
        else:
            self.log_text.insert(tk.END, "No alert events yet.")
        self.log_text.config(state="disabled")

        self.root.after(120, self.update_gui)
