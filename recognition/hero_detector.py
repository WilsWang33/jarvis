"""
Hero detection via OCR on the hero name text labels in each shop slot.

Requires one-time slot calibration:
  .venv\\Scripts\\python.exe tools\\calibrate_slots.py --image <screenshot>

After calibration, data/slot_config.json contains the exact pixel coordinates
for each slot's name region. OCR is then run on those precise crops.
"""

import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

HEROES_PATH     = Path(__file__).parent.parent / "data" / "heroes.json"
CONFIG_PATH     = Path(__file__).parent.parent / "data" / "slot_config.json"
NUM_SLOTS       = 5
MIN_MATCH_RATIO = 0.4   # Minimum character-overlap ratio to accept a name match


@dataclass
class SlotResult:
    slot_index: int
    hero_name: str      # Matched name from heroes.json, "" if unknown
    raw_ocr: str        # Raw text from OCR before matching
    cost: int           # 1–5, 0 if not read
    stars: int          # 1–3
    confidence: float


# ── Text matching helpers ──────────────────────────────────────────────────────

def _char_overlap(a: str, b: str) -> float:
    """Character-set overlap ratio between two strings."""
    if not a or not b:
        return 0.0
    sa, sb = set(a), set(b)
    return len(sa & sb) / max(len(sa), len(sb))


def _best_match(text: str, candidates: list[str]) -> tuple[str, float]:
    text = text.strip()
    if not text:
        return "", 0.0
    # Exact
    if text in candidates:
        return text, 1.0
    # Substring
    for name in candidates:
        if text in name or name in text:
            ratio = len(min(text, name, key=len)) / len(max(text, name, key=len))
            if ratio >= MIN_MATCH_RATIO:
                return name, ratio
    # Character overlap fallback
    scored = [(n, _char_overlap(text, n)) for n in candidates]
    best_name, best_score = max(scored, key=lambda x: x[1])
    return (best_name, best_score) if best_score >= MIN_MATCH_RATIO else ("", best_score)


def _count_stars(text: str) -> int:
    count = text.count("★") + text.count("✦") + text.count("*")
    return max(1, min(3, count)) if count else 1


def _extract_cost(text: str) -> int:
    nums = re.findall(r"[×xX$]?\s*([1-5])", text)
    if nums:
        return int(nums[0])
    for ch in text:
        if ch.isdigit() and 1 <= int(ch) <= 5:
            return int(ch)
    return 0


# ── Image preprocessing ───────────────────────────────────────────────────────

def _preprocess(region: np.ndarray) -> np.ndarray:
    """
    Upscale and binarize a name-text crop for OCR.
    Game hero names are bright/colored text on dark background.
    Output: black text on white background (standard for OCR engines).
    """
    if region is None or region.size == 0:
        return region
    h, w = region.shape[:2]
    up = cv2.resize(region, (w * 3, h * 3), interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(up, cv2.COLOR_BGR2GRAY)
    # THRESH_BINARY_INV: bright text → 0 (black), dark background → 255 (white)
    # Result: black text on white background — what OCR engines expect
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    return cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR)


# ── Main detector ─────────────────────────────────────────────────────────────

class HeroDetector:
    """
    Reads the 5 shop slot hero names via OCR on calibrated pixel regions.
    No model training required.

    Workflow:
      1. Run tools/calibrate_slots.py once to set slot coordinates.
      2. HeroDetector reads slot_config.json on load().
      3. detect(full_frame) crops each slot's name region and runs OCR.
    """

    def __init__(self, use_openvino: bool = True):
        self._ocr = None
        self._hero_names: list[str] = []
        self._hero_db: dict = {}
        self._slot_regions: list[list[int]] = []   # [[x1,y1,x2,y2], ...]
        self._calibrated = False

    def load(self):
        # Hero database
        with open(HEROES_PATH, encoding="utf-8") as f:
            self._hero_db = json.load(f)
        self._hero_names = list(self._hero_db.keys())

        # Slot config
        if CONFIG_PATH.exists():
            with open(CONFIG_PATH, encoding="utf-8") as f:
                cfg = json.load(f)
            self._slot_regions = [s["name_region"] for s in cfg["slots"]]
            self._calibrated = True
            print(f"[HeroDetector] Loaded slot config: {len(self._slot_regions)} slots")
        else:
            print(f"[HeroDetector] ⚠ No slot config found.")
            print(f"[HeroDetector]   Run: .venv\\Scripts\\python.exe tools\\calibrate_slots.py --image <screenshot>")
            self._calibrated = False

        # OCR engine
        from rapidocr_onnxruntime import RapidOCR
        self._ocr = RapidOCR()
        print(f"[HeroDetector] OCR ready — {len(self._hero_names)} heroes loaded. No training needed.")

    def detect(self, full_frame: np.ndarray) -> list[dict]:
        """
        full_frame: the FULL screenshot (not pre-cropped).
        Returns list of dicts:
          { name, confidence, bbox, stars, cost, raw_ocr }
        """
        if not self._calibrated:
            return []
        if full_frame is None or full_frame.size == 0:
            return []

        results = []
        for i, (x1, y1, x2, y2) in enumerate(self._slot_regions):
            # Safety clamp to image bounds
            ih, iw = full_frame.shape[:2]
            x1c, y1c = max(0, x1), max(0, y1)
            x2c, y2c = min(iw, x2), min(ih, y2)
            crop = full_frame[y1c:y2c, x1c:x2c]

            slot = self._read_slot(i, crop, x1, y1, x2, y2)
            # Always append (even unmatched) so callers can see raw OCR output
            results.append({
                "name":       slot.hero_name,   # "" if no match
                "confidence": round(slot.confidence, 3),
                "bbox":       (x1, y1, x2, y2),
                "stars":      slot.stars,
                "cost":       slot.cost,
                "raw_ocr":    slot.raw_ocr,
            })
        return results

    def detect_board(self, full_frame: np.ndarray) -> list[dict]:
        """
        Board detection is not yet calibrated.
        Returns empty list until board slot config is added.
        """
        return []

    @property
    def class_names(self) -> list[str]:
        return self._hero_names

    # ── Internal ──────────────────────────────────────────────────────────────

    def _read_slot(self, idx: int, crop: np.ndarray,
                   x1: int, y1: int, x2: int, y2: int) -> SlotResult:
        raw_text, conf = self._ocr_crop(crop)
        stars    = _count_stars(raw_text)
        clean    = re.sub(r"[★✦*\s]+", "", raw_text, flags=re.UNICODE)
        matched, score = _best_match(clean, self._hero_names)
        cost     = self._hero_db.get(matched, {}).get("cost", 0)

        return SlotResult(
            slot_index=idx,
            hero_name=matched,
            raw_ocr=raw_text,
            cost=cost,
            stars=stars,
            confidence=score,
        )

    def _ocr_crop(self, crop: np.ndarray) -> tuple[str, float]:
        if crop is None or crop.size == 0:
            return "", 0.0

        # Try raw image first — game UI fonts work well without preprocessing
        try:
            result, _ = self._ocr(crop)
            if result:
                text = "".join(r[1] for r in result).strip()
                conf = float(np.mean([float(r[2]) for r in result]))
                if text:
                    return text, conf
        except Exception as e:
            import traceback as _tb
            print(f"[OCR raw] exception: {e}")
            _tb.print_exc()

        # Fallback: preprocess (3x upscale + OTSU binarize to black text on white)
        try:
            processed = _preprocess(crop)
            result, _ = self._ocr(processed)
            if result:
                text = "".join(r[1] for r in result).strip()
                conf = float(np.mean([float(r[2]) for r in result]))
                if text:
                    return text, conf
        except Exception as e:
            import traceback as _tb
            print(f"[OCR proc] exception: {e}")
            _tb.print_exc()

        return "", 0.0
