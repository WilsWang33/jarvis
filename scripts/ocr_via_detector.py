# -*- coding: utf-8 -*-
import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
import traceback
from pathlib import Path
import cv2
sys.path.insert(0, str(Path(__file__).parent.parent))

IMAGE = sys.argv[1] if len(sys.argv) > 1 else r"dataset\images\train\frame_0021.png"
img = cv2.imread(IMAGE)
crop = img[538:606, 698:1087]  # slot 2: 食人魔魔法师

from recognition.hero_detector import HeroDetector
det = HeroDetector()
det.load()

sys.stdout.buffer.write(b"--- Testing _ocr_crop ---\n")
result = det._ocr_crop(crop)
sys.stdout.buffer.write(f"_ocr_crop returned: {result}\n".encode("utf-8", errors="replace"))

sys.stdout.buffer.write(b"\n--- Testing full detect ---\n")
detections = det.detect(img)
for d in detections:
    line = f"slot raw=[{d['raw_ocr']}] matched=[{d['name']}]\n"
    sys.stdout.buffer.write(line.encode("utf-8", errors="replace"))
