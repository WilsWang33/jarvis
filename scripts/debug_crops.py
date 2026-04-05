"""
Debug: crop each slot's name region from a screenshot and save to debug/ folder.
Lets you visually confirm the crops before running OCR.

Usage:
  .venv\\Scripts\\python.exe scripts\\debug_crops.py --image <screenshot>
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
import json, argparse
from pathlib import Path
import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

CONFIG_PATH = Path(__file__).parent.parent / "data" / "slot_config.json"
DEBUG_DIR   = Path(__file__).parent.parent / "debug"

def preprocess(region):
    h, w = region.shape[:2]
    up = cv2.resize(region, (w * 3, h * 3), interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(up, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if np.mean(binary) > 127:
        binary = cv2.bitwise_not(binary)
    return cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True)
    args = parser.parse_args()

    img = cv2.imread(args.image)
    if img is None:
        print(f"Cannot read: {args.image}"); sys.exit(1)

    with open(CONFIG_PATH, encoding="utf-8") as f:
        cfg = json.load(f)

    DEBUG_DIR.mkdir(exist_ok=True)

    from rapidocr_onnxruntime import RapidOCR
    ocr = RapidOCR()

    print(f"图片尺寸: {img.shape[1]}×{img.shape[0]}")
    print(f"保存调试图到: {DEBUG_DIR}\n")

    for s in cfg["slots"]:
        i = s["slot"]
        x1, y1, x2, y2 = s["name_region"]
        crop = img[y1:y2, x1:x2]

        raw_path  = DEBUG_DIR / f"slot{i+1}_raw.png"
        proc_path = DEBUG_DIR / f"slot{i+1}_processed.png"
        cv2.imwrite(str(raw_path), crop)

        processed = preprocess(crop)
        cv2.imwrite(str(proc_path), processed)

        # Run OCR on both raw and processed
        result_raw,  _ = ocr(crop)
        result_proc, _ = ocr(processed)

        text_raw  = " ".join(r[1] for r in result_raw)  if result_raw  else "(空)"
        text_proc = " ".join(r[1] for r in result_proc) if result_proc else "(空)"

        print(f"槽位{i+1}  坐标:{x1},{y1} -> {x2},{y2}  尺寸:{x2-x1}×{y2-y1}")
        print(f"  原图OCR   : {text_raw}")
        print(f"  预处理OCR : {text_proc}")
        print()

    print(f"请打开 {DEBUG_DIR} 查看裁切结果图片，确认是否对准了英雄名称文字行")

if __name__ == "__main__":
    main()
