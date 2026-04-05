"""
Dataset Collection Tool

使用 Ctrl+Shift+C 截图保存到 dataset/images/train/（游戏内可用，不占用游戏按键）。
按 Ctrl+Shift+Q 退出。

可通过 --hotkey 参数自定义触发键（搭配 Ctrl+Shift 使用）：
    --hotkey c   → Ctrl+Shift+C（默认）
    --hotkey f   → Ctrl+Shift+F
    --hotkey x   → Ctrl+Shift+X

Usage:
    .venv/Scripts/python.exe tools/capture_dataset.py
    .venv/Scripts/python.exe tools/capture_dataset.py --split val
    .venv/Scripts/python.exe tools/capture_dataset.py --hotkey f
"""

import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
import argparse
import time
from pathlib import Path

import cv2
import win32api
import win32con

sys.path.insert(0, str(Path(__file__).parent.parent))

from capture.screen_capture import ScreenCapture

SAVE_DIR = Path(__file__).parent.parent / "dataset" / "images"

# Virtual key codes for modifier keys
VK_CTRL = win32con.VK_CONTROL
VK_ALT  = win32con.VK_MENU   # VK_MENU is the Windows VK code for Alt


def is_pressed(vk: int) -> bool:
    """Return True if the given virtual key is currently held down."""
    return bool(win32api.GetAsyncKeyState(vk) & 0x8000)


def combo_pressed(trigger_vk: int) -> bool:
    """Return True if Ctrl+Alt+<trigger> are all held simultaneously."""
    return is_pressed(VK_CTRL) and is_pressed(VK_ALT) and is_pressed(trigger_vk)


def char_to_vk(ch: str) -> int:
    """Convert a single ASCII character to its Windows virtual key code."""
    return win32api.VkKeyScan(ch.upper()) & 0xFF


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["train", "val"], default="train")
    parser.add_argument("--hotkey", type=str, default="c",
                        help="Trigger key to combine with Ctrl+Shift (default: c → Ctrl+Shift+C)")
    args = parser.parse_args()

    trigger_char = args.hotkey.lower()[0]
    trigger_vk = char_to_vk(trigger_char)
    quit_vk = char_to_vk("q")

    capture_combo = f"Ctrl + Alt + {trigger_char.upper()}"
    quit_combo = "Ctrl + Alt + Q"

    save_path = SAVE_DIR / args.split
    save_path.mkdir(parents=True, exist_ok=True)

    capture = ScreenCapture(target_fps=10)
    if not capture.start():
        print("Game window not found. Start Dota 2 first.")
        sys.exit(1)

    print(f"Saving screenshots to: {save_path}")
    print(f"  {capture_combo:<20} = 截图保存")
    print(f"  {quit_combo:<20} = 退出")
    print("（不需要切换到本窗口，在游戏内直接按快捷键即可）")

    count = len(list(save_path.glob("*.png")))
    last_capture_time = 0.0      # Debounce: prevent duplicate saves from one key press
    DEBOUNCE_SEC = 0.5

    while True:
        frame_obj = capture.get_latest_frame()
        if frame_obj is None:
            time.sleep(0.05)
            continue

        now = time.monotonic()

        # Quit combo
        if combo_pressed(quit_vk):
            print("退出采集工具")
            break

        # Capture combo (with debounce)
        if combo_pressed(trigger_vk) and (now - last_capture_time) > DEBOUNCE_SEC:
            filename = save_path / f"frame_{count:04d}.png"
            cv2.imwrite(str(filename), frame_obj.full)
            print(f"[{count:04d}] Saved: {filename.name}")
            count += 1
            last_capture_time = now

        # Show a small preview window so you know the tool is running
        # (minimizable, doesn't need focus for hotkeys to work)
        try:
            preview = cv2.resize(frame_obj.shop, (800, 100))
            cv2.imshow(f"JARVIS Capture | {capture_combo}=截图  {quit_combo}=退出  已存:{count}张", preview)
            cv2.waitKey(1)  # keep window responsive without blocking
        except Exception:
            pass

        time.sleep(0.05)  # ~20 polls/sec is sufficient for hotkey detection

    cv2.destroyAllWindows()
    capture.stop()
    print(f"采集完成，{args.split} 集共 {count} 张图片")


if __name__ == "__main__":
    main()
