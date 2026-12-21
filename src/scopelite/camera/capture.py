"""Threaded OpenCV camera capture with safe disconnect & reconnect handling."""

from __future__ import annotations

import time

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal


class CameraCaptureThread(QThread):
    """Captures frames from an OpenCV VideoCapture in a background thread."""

    frame_ready = Signal(np.ndarray)
    camera_connected = Signal(int, int, float)
    camera_disconnected = Signal(str)
    status_changed = Signal(str)

    def __init__(
        self,
        camera_index: int,
        width: int = 1280,
        height: int = 720,
        target_fps: int = 30,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.target_fps = max(1, target_fps)
        self._running = True

    def stop(self) -> None:
        """Request thread termination and wait safely."""
        self._running = False
        if self.isRunning():
            self.wait(3000)

    def _open_capture(self) -> cv2.VideoCapture | None:
        cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap.release()
            return None

        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        cap.set(cv2.CAP_PROP_FPS, self.target_fps)
        return cap

    def run(self) -> None:
        cap: cv2.VideoCapture | None = None
        consecutive_failures = 0
        was_connected = False

        try:
            while self._running:
                if cap is None:
                    self.status_changed.emit("カメラに接続中...")
                    cap = self._open_capture()
                    if cap is None:
                        if was_connected:
                            self.camera_disconnected.emit(
                                "カメラとの接続が切断されました。再接続を待機しています..."
                            )
                            was_connected = False
                        else:
                            self.status_changed.emit(
                                "カメラを開けません。接続を確認してください（再試行中...）"
                            )
                        self._sleep_interruptible(1.5)
                        continue

                    ok, frame = cap.read()
                    if not ok or frame is None:
                        cap.release()
                        cap = None
                        self._sleep_interruptible(1.0)
                        continue

                    actual_h, actual_w = frame.shape[:2]
                    reported_fps = cap.get(cv2.CAP_PROP_FPS)
                    fps = reported_fps if reported_fps and reported_fps > 1.0 else float(self.target_fps)
                    was_connected = True
                    consecutive_failures = 0
                    self.camera_connected.emit(actual_w, actual_h, fps)
                    self.frame_ready.emit(frame)
                    continue

                ok, frame = cap.read()
                if ok and frame is not None:
                    consecutive_failures = 0
                    self.frame_ready.emit(frame)
                else:
                    consecutive_failures += 1
                    if consecutive_failures >= 15:
                        cap.release()
                        cap = None
                        was_connected = False
                        self.camera_disconnected.emit(
                            "カメラの映像が途切れました。USB 接続を確認してください（再接続待機中）"
                        )
                        self._sleep_interruptible(1.5)
                    else:
                        time.sleep(0.02)
        finally:
            if cap is not None:
                cap.release()

    def _sleep_interruptible(self, seconds: float) -> None:
        deadline = time.monotonic() + seconds
        while self._running and time.monotonic() < deadline:
            time.sleep(0.05)
