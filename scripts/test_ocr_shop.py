"""
Test OCR-based hero detection on a full screenshot.
Requires slot calibration first:
  .venv\\Scripts\\python.exe tools\\calibrate_slots.py --image <screenshot>

Usage:
  .venv\\Scripts\\python.exe scripts\\test_ocr_shop.py --image <screenshot>
"""

import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
import argparse
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

from recognition.hero_detector import HeroDetector


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True)
    parser.add_argument("--no-preview", action="store_true", help="跳过 OpenCV 预览窗口")
    args = parser.parse_args()

    img = cv2.imread(args.image)
    if img is None:
        print(f"Cannot read: {args.image}")
        sys.exit(1)

    detector = HeroDetector()
    detector.load()

    if not detector._calibrated:
        print("\n请先运行校准工具:")
        print(f"  .venv\\Scripts\\python.exe tools\\calibrate_slots.py --image {args.image}")
        sys.exit(1)

    detections = detector.detect(img)

    print(f"\n{'槽位':<5} {'匹配英雄':<14} {'费用':<5} {'星级':<5} {'置信度':<7} 原始OCR文字")
    print("-" * 70)
    if not detections:
        print("  OCR未读到任何文字 — 校准坐标可能未对准名称行，请重新校准")
    for i, d in enumerate(detections):
        matched = d['name'] if d['name'] else "【未匹配】"
        print(f"  {i+1:<4} {matched:<14} {d['cost']}费   "
              f"{'★'*d['stars']:<5} {d['confidence']:.2f}    [{d['raw_ocr']}]")

    unmatched = [d['raw_ocr'] for d in detections if not d['name'] and d['raw_ocr']]
    if unmatched:
        print("\n[!] 以下OCR文字未匹配到heroes.json里的英雄，需要补充数据:")
        for t in unmatched:
            print(f"   -> [{t}]")

    if not args.no_preview:
        preview = img.copy()
        for d in detections:
            x1, y1, x2, y2 = d["bbox"]
            cv2.rectangle(preview, (x1, y1), (x2, y2), (0, 220, 80), 2)
            label = f"{d['name']} {d['cost']}g {'★'*d['stars']}"
            cv2.putText(preview, label, (x1, y1 - 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 220, 80), 2)

        scale = min(1280 / img.shape[1], 720 / img.shape[0], 1.0)
        small = cv2.resize(preview, (int(img.shape[1]*scale), int(img.shape[0]*scale)))
        cv2.imshow("OCR Result (任意键关闭)", small)
        cv2.waitKey(0)
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
