"""
Dota Chess JARVIS - Main Entry Point

Thread architecture:
  MainThread  : Qt event loop (UI updates)
  CaptureThread   : dxcam screen capture at 15fps (inside ScreenCapture)
  InferenceThread : hero detection + OCR + strategy, produces Recommendation
"""

import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
import time
import threading
import argparse
import numpy as np
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from capture.screen_capture import ScreenCapture, MockCapture
from recognition.hero_detector import HeroDetector
from recognition.number_ocr import NumberRecognizer
from engine.game_state import GameState, GameStateManager, HeroOnBoard, ShopSlot
from engine.strategy import StrategyEngine
from ui.overlay import create_app, OverlayWidget

# Minimum ms between inference runs (frame-diff gated)
INFERENCE_INTERVAL_MS = 200

# Shop ROI: mean |Δ| on uint8 BGR is in [0, 255]. Old 1500 never exceeded → no refresh after 1st frame.
FRAME_DIFF_THRESHOLD = 12.0

# Re-run OCR/strategy at least this often even if shop looks static (gold/round UI, missed diff).
FORCE_INFERENCE_SEC = 2.5


def frames_differ(prev: np.ndarray, curr: np.ndarray) -> bool:
    """Returns True if the two shop crops differ enough to warrant re-inference."""
    if prev is None or curr is None:
        return True
    if prev.shape != curr.shape:
        return True
    if prev.size == 0 or curr.size == 0:
        return True
    diff = float(np.mean(np.abs(curr.astype(np.int16) - prev.astype(np.int16))))
    return diff > FRAME_DIFF_THRESHOLD


class InferenceWorker:
    """
    Runs in a background thread.
    Each iteration: grab latest frame → run detection → update GameState → recommend.
    """

    def __init__(self, capture, detector: HeroDetector,
                 number_rec: NumberRecognizer, state_mgr: GameStateManager,
                 strategy: StrategyEngine, overlay: OverlayWidget):
        self._capture = capture
        self._detector = detector
        self._number_rec = number_rec
        self._state_mgr = state_mgr
        self._strategy = strategy
        self._overlay = overlay
        self._running = False
        self._thread: threading.Thread | None = None
        self._prev_shop_frame: np.ndarray | None = None
        self._last_infer_mono: float = 0.0

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True, name="InferenceThread")
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=3.0)

    def _loop(self):
        while self._running:
            t0 = time.monotonic()

            frame = self._capture.get_latest_frame()
            if frame is None:
                time.sleep(0.05)
                continue

            now = time.monotonic()
            shop_changed = frames_differ(self._prev_shop_frame, frame.shop)
            force_tick = (now - self._last_infer_mono) >= FORCE_INFERENCE_SEC
            if not shop_changed and not force_tick:
                elapsed = (time.monotonic() - t0) * 1000
                sleep_ms = max(0, INFERENCE_INTERVAL_MS - elapsed)
                time.sleep(sleep_ms / 1000)
                continue

            try:
                self._run_inference(frame)
            except Exception as e:
                print(f"[InferenceWorker] Error: {e}")
                import traceback; traceback.print_exc()
            finally:
                self._prev_shop_frame = frame.shop.copy()
                self._last_infer_mono = time.monotonic()

            elapsed = (time.monotonic() - t0) * 1000
            sleep_ms = max(0, INFERENCE_INTERVAL_MS - elapsed)
            time.sleep(sleep_ms / 1000)

    def _run_inference(self, frame):
        t_start = time.monotonic()

        # 1. Detect shop heroes — pass full frame, detector uses calibrated coords
        shop_detections = self._detector.detect(frame.full)
        shop_slots = [
            ShopSlot(name=d["name"], cost=d.get("cost", 0))
            for d in shop_detections
        ]

        # 2. Board heroes — not yet calibrated, returns []
        board_detections = self._detector.detect_board(frame.full)
        board_heroes = [
            HeroOnBoard(name=d["name"], stars=d.get("stars", 1))
            for d in board_detections
        ]

        # 3. OCR numbers
        numbers = self._number_rec.recognize(frame)

        # 4. Update state
        self._state_mgr.update(
            shop_slots=shop_slots,
            board_heroes=board_heroes,
            gold=numbers["gold"],
            level=numbers["level"],
            round_num=numbers["round_num"],
        )

        state = self._state_mgr.get()

        # 5. Strategy recommendation
        rec = self._strategy.analyze(state)

        # 6. Push to UI (thread-safe via Qt signal)
        self._overlay.update_recommendation(rec)
        self._overlay.set_status(
            f"回合 {state.round_num} | 耗时 {int((time.monotonic()-t_start)*1000)}ms"
        )


def run(mock_image: str | None = None, demo: bool = False):
    # --- Qt App ---
    app, overlay = create_app()

    # --- AI modules (always needed for strategy engine) ---
    state_mgr = GameStateManager()
    strategy = StrategyEngine()

    print("[Main] Loading models...")
    strategy.load()

    # --- Demo mode: skip capture and heavy detector entirely ---
    if demo:
        print("[Main] Demo mode: skipping capture and detector.")
        print("[Main] Models loaded.")
        _inject_demo_state(state_mgr, strategy, overlay)
        overlay.set_status("演示模式 | 非真实数据")
        overlay.show()
        sys.exit(app.exec())

    # --- Normal / mock mode: load detector ---
    detector = HeroDetector(use_openvino=True)
    number_rec = NumberRecognizer()
    detector.load()
    print("[Main] Models loaded.")

    # --- Capture ---
    if mock_image:
        capture = MockCapture(mock_image)
        capture.start()
        overlay.set_status("图片测试模式")
        worker = InferenceWorker(capture, detector, number_rec, state_mgr, strategy, overlay)
        worker.start()
    else:
        capture = ScreenCapture(target_fps=15)
        worker = InferenceWorker(capture, detector, number_rec, state_mgr, strategy, overlay)

        started = capture.start()
        if started:
            overlay.set_status("已连接游戏")
            worker.start()
        else:
            print("[Main] Game not found. Waiting for Dota 2 to launch...")
            overlay.set_status("等待游戏启动...")

            def retry_capture():
                if capture.start():
                    retry_timer.stop()
                    worker.start()
                    overlay.set_status("已连接游戏")

            retry_timer = QTimer()
            retry_timer.timeout.connect(retry_capture)
            retry_timer.start(5000)

    overlay.show()
    exit_code = app.exec()

    worker.stop()
    capture.stop()
    sys.exit(exit_code)


def _inject_demo_state(state_mgr: GameStateManager, strategy: StrategyEngine,
                       overlay: OverlayWidget):
    """Inject a fake game state for UI testing without a running game."""
    from engine.game_state import HeroOnBoard, ShopSlot
    from engine.strategy import Recommendation

    state = GameState(
        board_heroes=[
            HeroOnBoard("龙骑士", stars=2),
            HeroOnBoard("混沌骑士", stars=1),
            HeroOnBoard("斧王", stars=2),
        ],
        bench_heroes=["龙将"],
        shop_slots=[
            ShopSlot("月之骑士", cost=4),
            ShopSlot("暗影萨满", cost=2),
            ShopSlot("斧王", cost=1),
            ShopSlot("", cost=0),
            ShopSlot("火女", cost=4),
        ],
        gold=37,
        level=6,
        round_num=12,
    )
    state_mgr.replace(state)

    rec = strategy.analyze(state)
    overlay.update_recommendation(rec)
    overlay.set_status("演示模式 | 非真实数据")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Dota Chess JARVIS")
    parser.add_argument("--mock", type=str, default=None, help="Path to a test screenshot image")
    parser.add_argument("--demo", action="store_true", help="Run with fake injected state (no game needed)")
    args = parser.parse_args()

    run(mock_image=args.mock, demo=args.demo)
