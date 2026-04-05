# -*- coding: utf-8 -*-
"""
Minimal direct OCR test — bypasses all detector logic.
Crops slot regions directly and calls RapidOCR.
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
import json
from pathlib import Path
import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

IMAGE  = sys.argv[1] if len(sys.argv) > 1 else r"dataset\images\train\frame_0021.png"
CONFIG = Path("data/slot_config.json")

img = cv2.imread(IMAGE)
assert img is not None, f"Cannot read {IMAGE}"
print(f"Image: {img.shape[1]}x{img.shape[0]}")

with open(CONFIG, encoding="utf-8") as f:
    cfg = json.load(f)

from rapidocr_onnxruntime import RapidOCR
ocr = RapidOCR()

for s in cfg["slots"]:
    x1, y1, x2, y2 = s["name_region"]
    crop = img[y1:y2, x1:x2]

    # save raw crop for inspection
    out = Path("debug") / f"slot{s['slot']+1}_direct.png"
    cv2.imwrite(str(out), crop)

    # OCR on raw
    res, _ = ocr(crop)
    text = "".join(r[1] for r in res) if res else "(EMPTY)"

    # OCR on inverted binary (black text on white bg)
    h, w = crop.shape[:2]
    up   = cv2.resize(crop, (w*3, h*3), interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(up, cv2.COLOR_BGR2GRAY)
    _, inv = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    inv3 = cv2.cvtColor(inv, cv2.COLOR_GRAY2BGR)
    cv2.imwrite(str(Path("debug") / f"slot{s['slot']+1}_inv.png"), inv3)
    res2, _ = ocr(inv3)
    text2 = "".join(r[1] for r in res2) if res2 else "(EMPTY)"

    # stdout as utf-8 explicitly
    line = f"Slot {s['slot']+1}: raw=[{text}]  inv=[{text2}]"
    sys.stdout.buffer.write((line + "\n").encode("utf-8", errors="replace"))

sys.stdout.buffer.write(b"Done. Check debug/ folder for cropped images.\n")
