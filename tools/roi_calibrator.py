"""
ROI Calibration Tool

Run this while the game is open to visually verify and adjust ROI regions.
Press keys to toggle overlays:
  S - Shop ROI
  B - Board ROI
  G - Gold ROI
  L - Level ROI
  R - Round ROI
  Q - Quit

Usage:
    .venv/Scripts/python.exe tools/roi_calibrator.py
    .venv/Scripts/python.exe tools/roi_calibrator.py --image path/to/screenshot.png
"""

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

from capture.screen_capture import (
    ScreenCapture, MockCapture,
    ROI_SHOP, ROI_BOARD, ROI_GOLD, ROI_LEVEL, ROI_ROUND, ROI_SYNERGY
)

ROIS = {
    ord('s'): ("SHOP", ROI_SHOP, (0, 255, 0)),
    ord('b'): ("BOARD", ROI_BOARD, (255, 100, 0)),
    ord('g'): ("GOLD", ROI_GOLD, (0, 200, 255)),
    ord('l'): ("LEVEL", ROI_LEVEL, (200, 0, 255)),
    ord('r'): ("ROUND", ROI_ROUND, (255, 255, 0)),
    ord('y'): ("SYNERGY", ROI_SYNERGY, (0, 255, 200)),
}


def draw_roi(frame: np.ndarray, roi_frac: tuple, color: tuple, label: str) -> np.ndarray:
    h, w = frame.shape[:2]
    x1 = int(roi_frac[0] * w)
    y1 = int(roi_frac[1] * h)
    x2 = int(roi_frac[2] * w)
    y2 = int(roi_frac[3] * h)
    out = frame.copy()
    cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
    cv2.putText(out, label, (x1 + 4, y1 + 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", type=str, default=None)
    args = parser.parse_args()

    if args.image:
        capture = MockCapture(args.image)
    else:
        capture = ScreenCapture(target_fps=5)
        if not capture.start():
            print("Game window not found. Pass --image <screenshot.png> instead.")
            sys.exit(1)

    active_rois = set()
    print("Controls: S=Shop  B=Board  G=Gold  L=Level  R=Round  Y=Synergy  Q=Quit")
    print("Hold Alt+drag to reposition game window if needed.")

    while True:
        frame_obj = capture.get_latest_frame()
        if frame_obj is None:
            continue
        frame = frame_obj.full.copy()

        # Scale down for display if too large
        h, w = frame.shape[:2]
        max_w = 1280
        if w > max_w:
            scale = max_w / w
            frame = cv2.resize(frame, (int(w * scale), int(h * scale)))

        for key, (label, roi, color) in ROIS.items():
            if key in active_rois:
                frame = draw_roi(frame, roi, color, label)

        cv2.imshow("ROI Calibrator - press keys to toggle regions", frame)
        key = cv2.waitKey(66) & 0xFF

        if key == ord('q'):
            break
        elif key in ROIS:
            if key in active_rois:
                active_rois.discard(key)
            else:
                active_rois.add(key)

    cv2.destroyAllWindows()
    capture.stop()


if __name__ == "__main__":
    main()
