"""
Shop Slot Calibration Tool
==========================
使用方式：
  1. 进游戏，商店有棋子时按 Ctrl+Alt+C 截一张图（或用已有截图）
  2. 运行本工具，传入截图路径
  3. 在弹出窗口里，用鼠标框选第1个槽位的【名称文字区域】
  4. 工具自动计算全部5个槽位坐标并保存到 data/slot_config.json

运行命令：
  .venv\Scripts\python.exe tools\calibrate_slots.py --image <截图路径>
  .venv\Scripts\python.exe tools\calibrate_slots.py --image dataset\images\train\frame_0000.png
"""

import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
import json
import argparse
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

CONFIG_PATH = Path(__file__).parent.parent / "data" / "slot_config.json"
NUM_SLOTS = 5

# Mouse state
_drawing = False
_start = (-1, -1)
_end = (-1, -1)
_done = False


def _mouse_cb(event, x, y, flags, param):
    global _drawing, _start, _end, _done
    if event == cv2.EVENT_LBUTTONDOWN:
        _drawing = True
        _start = (x, y)
        _end = (x, y)
    elif event == cv2.EVENT_MOUSEMOVE and _drawing:
        _end = (x, y)
    elif event == cv2.EVENT_LBUTTONUP:
        _drawing = False
        _end = (x, y)
        _done = True


def select_region(image: np.ndarray, prompt: str) -> tuple[int, int, int, int]:
    """Let user draw a rectangle on the image. Returns (x1,y1,x2,y2)."""
    global _drawing, _start, _end, _done
    _drawing = False
    _start = _end = (-1, -1)
    _done = False

    win = "Calibration"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    cv2.setMouseCallback(win, _mouse_cb)

    while True:
        display = image.copy()
        # Instructions overlay
        cv2.putText(display, prompt, (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        cv2.putText(display, "拖动鼠标框选区域, 完成后按 ENTER 确认, 按 R 重新框选",
                    (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)

        if _start != (-1, -1) and _end != (-1, -1):
            x1, y1 = min(_start[0], _end[0]), min(_start[1], _end[1])
            x2, y2 = max(_start[0], _end[0]), max(_start[1], _end[1])
            cv2.rectangle(display, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(display, f"({x1},{y1}) -> ({x2},{y2})",
                        (x1, y1 - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

        cv2.imshow(win, display)
        key = cv2.waitKey(30) & 0xFF

        if key == 13 and _done:  # Enter
            break
        elif key == ord('r'):
            _start = _end = (-1, -1)
            _done = False

    cv2.destroyAllWindows()
    x1 = min(_start[0], _end[0])
    y1 = min(_start[1], _end[1])
    x2 = max(_start[0], _end[0])
    y2 = max(_start[1], _end[1])
    return x1, y1, x2, y2


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True, help="截图路径")
    args = parser.parse_args()

    img = cv2.imread(args.image)
    if img is None:
        print(f"无法读取图片：{args.image}")
        sys.exit(1)

    full_h, full_w = img.shape[:2]
    print(f"图片尺寸: {full_w}×{full_h}")

    # Step 1: 框选整个商店条带区域
    print("\n步骤1: 框选整个商店区域（从最左边棋子到最右边棋子，包含名称行）")
    sx1, sy1, sx2, sy2 = select_region(img, "步骤1: 框选【整个商店条带】（5个槽位全部包含）")
    shop_strip = img[sy1:sy2, sx1:sx2]

    # Step 2: 在商店条带内框选第1个槽位的名称文字行
    print("\n步骤2: 框选第1个槽位的【名称文字区域】（只框名字那一行）")
    nx1, ny1, nx2, ny2 = select_region(
        shop_strip, "步骤2: 在商店条带内，框选第1个槽位的【英雄名称文字行】"
    )

    # 计算名称行相对于单个槽位的比例
    slot_w = (sx2 - sx1) // NUM_SLOTS
    name_h = ny2 - ny1

    # 每个槽位的名称区域（绝对像素坐标，相对整张截图）
    slots = []
    for i in range(NUM_SLOTS):
        slot_x1 = sx1 + i * slot_w
        slot_x2 = slot_x1 + slot_w
        slot_name_y1 = sy1 + ny1
        slot_name_y2 = sy1 + ny2
        slots.append({
            "slot": i,
            "name_region": [slot_x1, slot_name_y1, slot_x2, slot_name_y2]
        })

    config = {
        "image_size": [full_w, full_h],
        "shop_strip": [sx1, sy1, sx2, sy2],
        "slot_width": slot_w,
        "num_slots": NUM_SLOTS,
        "slots": slots,
    }

    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

    print(f"\n✅ 保存成功: {CONFIG_PATH}")

    # Preview
    preview = img.copy()
    for s in slots:
        x1, y1, x2, y2 = s["name_region"]
        cv2.rectangle(preview, (x1, y1), (x2, y2), (0, 255, 0), 2)
        cv2.putText(preview, f"槽{s['slot']+1}", (x1 + 4, y1 - 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

    scale = min(1280 / full_w, 720 / full_h, 1.0)
    preview_small = cv2.resize(preview, (int(full_w * scale), int(full_h * scale)))
    cv2.imshow("校准结果预览 (按任意键关闭)", preview_small)
    cv2.waitKey(0)
    cv2.destroyAllWindows()

    print("\n配置内容:")
    for s in slots:
        print(f"  槽位{s['slot']+1}: {s['name_region']}")
    print("\n下一步: 运行 scripts/test_ocr_shop.py --image <同一张截图> 验证识别效果")


if __name__ == "__main__":
    main()
