"""
Number OCR module using RapidOCR (ONNX-based, no PaddlePaddle required).
Recognizes numeric values from cropped game UI regions (gold, level, round).
"""

import re
from typing import Optional

import cv2
import numpy as np


_ocr_engine = None


def _get_engine():
    global _ocr_engine
    if _ocr_engine is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr_engine = RapidOCR()
    return _ocr_engine


def _preprocess_for_ocr(region: np.ndarray) -> np.ndarray:
    """
    Enhance a small UI region for digit recognition:
    - Upscale to improve OCR accuracy on small text
    - Convert to grayscale
    - Apply threshold to get clean black-on-white digits
    """
    if region is None or region.size == 0:
        return region

    scale = 3
    h, w = region.shape[:2]
    upscaled = cv2.resize(region, (w * scale, h * scale), interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(upscaled, cv2.COLOR_BGR2GRAY)

    # OTSU binarization
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # Convert back to 3-channel for RapidOCR
    result = cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR)
    return result


def read_number(region: np.ndarray, default: int = 0) -> int:
    """
    Extract a single integer from a cropped UI region.
    Returns default if recognition fails.
    """
    if region is None or region.size == 0:
        return default

    processed = _preprocess_for_ocr(region)
    try:
        engine = _get_engine()
        result, _ = engine(processed)
        if result:
            text = "".join(r[1] for r in result)
            numbers = re.findall(r"\d+", text)
            if numbers:
                return int(numbers[0])
    except Exception as e:
        pass

    return default


def read_xp(region: np.ndarray) -> tuple[int, int]:
    """
    Read XP display which typically shows "current/needed" (e.g. "4/6").
    Returns (current_xp, needed_xp).
    """
    if region is None or region.size == 0:
        return 0, 2

    processed = _preprocess_for_ocr(region)
    try:
        engine = _get_engine()
        result, _ = engine(processed)
        if result:
            text = "".join(r[1] for r in result)
            parts = re.findall(r"\d+", text)
            if len(parts) >= 2:
                return int(parts[0]), int(parts[1])
            elif len(parts) == 1:
                return int(parts[0]), 2
    except Exception:
        pass

    return 0, 2


class NumberRecognizer:
    """
    Convenience wrapper that reads all numeric game state fields
    from a CaptureFrame and returns them as a dict.
    """

    def recognize(self, capture_frame) -> dict:
        gold = read_number(capture_frame.gold_region, default=0)
        level = read_number(capture_frame.level_region, default=1)
        level = max(1, min(10, level))  # Clamp to valid range
        round_num = read_number(capture_frame.round_region, default=1)

        return {
            "gold": gold,
            "level": level,
            "round_num": round_num,
        }
