"""
Screen capture module using dxcam for low-latency DirectX-based capture.
Handles game window detection and ROI extraction for different game areas.
"""

import threading
import time
from dataclasses import dataclass, field
from typing import Optional

import cv2
import dxcam
import numpy as np
import win32gui
import win32con


GAME_WINDOW_TITLES = ["Dota 2", "Dota2"]

# ROI definitions as fractions of window size (left, top, right, bottom)
# These are approximations for Dota Auto Chess UI layout at 1920x1080.
# Run tools/roi_calibrator.py to calibrate for your resolution.
ROI_SHOP = (0.05, 0.82, 0.95, 1.0)       # Bottom strip: shop area
ROI_BOARD = (0.05, 0.15, 0.95, 0.80)     # Center: chess board
ROI_GOLD = (0.44, 0.875, 0.56, 0.915)    # Gold count display
ROI_LEVEL = (0.38, 0.875, 0.44, 0.915)   # Player level display
ROI_ROUND = (0.45, 0.03, 0.55, 0.08)     # Round number display
ROI_SYNERGY = (0.01, 0.20, 0.06, 0.75)   # Left synergy/trait panel


@dataclass
class CaptureFrame:
    full: np.ndarray
    shop: np.ndarray
    board: np.ndarray
    gold_region: np.ndarray
    level_region: np.ndarray
    round_region: np.ndarray
    synergy_region: np.ndarray
    timestamp: float = field(default_factory=time.time)


def find_game_hwnd() -> Optional[int]:
    """Find the game window handle by trying known window titles."""
    for title in GAME_WINDOW_TITLES:
        hwnd = win32gui.FindWindow(None, title)
        if hwnd and win32gui.IsWindowVisible(hwnd):
            return hwnd
    return None


def get_window_rect(hwnd: int) -> tuple[int, int, int, int]:
    """Return (left, top, right, bottom) of the window client area."""
    rect = win32gui.GetClientRect(hwnd)
    pt = win32gui.ClientToScreen(hwnd, (rect[0], rect[1]))
    left, top = pt
    right = left + rect[2]
    bottom = top + rect[3]
    return left, top, right, bottom


def crop_roi(frame: np.ndarray, window_rect: tuple, roi_frac: tuple) -> np.ndarray:
    """Crop a region of interest from a full frame using fractional coordinates."""
    left, top, right, bottom = window_rect
    w = right - left
    h = bottom - top
    x1 = int(roi_frac[0] * w)
    y1 = int(roi_frac[1] * h)
    x2 = int(roi_frac[2] * w)
    y2 = int(roi_frac[3] * h)
    # Frame is already relative to the window, so offset by window position
    x1 = max(0, x1)
    y1 = max(0, y1)
    x2 = min(frame.shape[1], x2)
    y2 = min(frame.shape[0], y2)
    return frame[y1:y2, x1:x2].copy()


class ScreenCapture:
    """
    Captures the game window at a target frame rate using dxcam.
    Provides the latest CaptureFrame to consumers via get_latest_frame().
    """

    def __init__(self, target_fps: int = 15):
        self._target_fps = target_fps
        self._interval = 1.0 / target_fps
        self._camera: Optional[dxcam.DXCamera] = None
        self._latest_frame: Optional[CaptureFrame] = None
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._hwnd: Optional[int] = None
        self._window_rect: Optional[tuple] = None

    def start(self) -> bool:
        """Start the capture thread. Returns True if game window was found."""
        self._hwnd = find_game_hwnd()
        if self._hwnd is None:
            print("[ScreenCapture] Game window not found. Start Dota 2 first.")
            return False

        self._window_rect = get_window_rect(self._hwnd)
        left, top, right, bottom = self._window_rect
        print(f"[ScreenCapture] Found game window: {self._window_rect}")

        self._camera = dxcam.create(output_color="BGR")
        self._camera.start(
            region=(left, top, right, bottom),
            target_fps=self._target_fps,
            video_mode=True
        )

        self._running = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()
        return True

    def stop(self):
        self._running = False
        if self._camera:
            self._camera.stop()
            self._camera.release()
        if self._thread:
            self._thread.join(timeout=2.0)

    def get_latest_frame(self) -> Optional[CaptureFrame]:
        with self._lock:
            return self._latest_frame

    def _capture_loop(self):
        while self._running:
            frame = self._camera.get_latest_frame()
            if frame is None:
                time.sleep(0.01)
                continue

            # Re-fetch window rect periodically in case window moved
            try:
                self._window_rect = get_window_rect(self._hwnd)
            except Exception:
                pass

            wr = (0, 0, frame.shape[1], frame.shape[0])  # frame-relative rect
            capture = CaptureFrame(
                full=frame,
                shop=crop_roi(frame, wr, ROI_SHOP),
                board=crop_roi(frame, wr, ROI_BOARD),
                gold_region=crop_roi(frame, wr, ROI_GOLD),
                level_region=crop_roi(frame, wr, ROI_LEVEL),
                round_region=crop_roi(frame, wr, ROI_ROUND),
                synergy_region=crop_roi(frame, wr, ROI_SYNERGY),
            )

            with self._lock:
                self._latest_frame = capture


class MockCapture:
    """
    Fallback capture that reads from a static image file.
    Useful for development and testing without the game running.
    """

    def __init__(self, image_path: str):
        img = cv2.imread(image_path)
        if img is None:
            raise FileNotFoundError(f"Image not found: {image_path}")
        h, w = img.shape[:2]
        wr = (0, 0, w, h)
        self._frame = CaptureFrame(
            full=img,
            shop=crop_roi(img, wr, ROI_SHOP),
            board=crop_roi(img, wr, ROI_BOARD),
            gold_region=crop_roi(img, wr, ROI_GOLD),
            level_region=crop_roi(img, wr, ROI_LEVEL),
            round_region=crop_roi(img, wr, ROI_ROUND),
            synergy_region=crop_roi(img, wr, ROI_SYNERGY),
        )

    def start(self) -> bool:
        return True

    def stop(self):
        pass

    def get_latest_frame(self) -> Optional[CaptureFrame]:
        return self._frame
