"""
GameState: central data structure representing the current state of the chess game.
All recognition modules write into this structure; the strategy engine reads from it.
"""

import time
from dataclasses import dataclass, field
from typing import Optional
import threading


@dataclass
class HeroOnBoard:
    name: str
    stars: int = 1         # 1 / 2 / 3
    position: tuple = (0, 0)  # (col, row) on the board grid


@dataclass
class ShopSlot:
    name: str              # Hero name, empty string means slot is empty/locked
    cost: int = 0
    locked: bool = False


@dataclass
class SynergyInfo:
    name: str              # e.g. "骑士", "法师"
    current: int = 0       # How many we have active
    thresholds: list = field(default_factory=list)  # e.g. [2, 4, 6]

    @property
    def active_threshold(self) -> int:
        """Return the highest active synergy threshold."""
        active = [t for t in self.thresholds if self.current >= t]
        return max(active) if active else 0

    @property
    def next_threshold(self) -> Optional[int]:
        """Return the next synergy threshold we haven't reached yet."""
        remaining = [t for t in self.thresholds if self.current < t]
        return min(remaining) if remaining else None


@dataclass
class GameState:
    # Shop
    shop_slots: list[ShopSlot] = field(default_factory=list)    # 5 slots

    # Board (deployed heroes)
    board_heroes: list[HeroOnBoard] = field(default_factory=list)

    # Bench (heroes in reserve, not deployed)
    bench_heroes: list[str] = field(default_factory=list)

    # Economy
    gold: int = 0
    level: int = 1
    xp_current: int = 0
    xp_needed: int = 2

    # Match info
    round_num: int = 1
    hp: int = 100
    win_streak: int = 0
    loss_streak: int = 0

    # Synergies (populated by strategy engine)
    synergies: list[SynergyInfo] = field(default_factory=list)

    # Meta
    last_updated: float = field(default_factory=time.time)
    confidence: float = 1.0   # Overall recognition confidence 0~1

    # ---- Convenience helpers ----

    def all_hero_names(self) -> list[str]:
        """All hero names: board + bench combined."""
        board = [h.name for h in self.board_heroes]
        return board + self.bench_heroes

    def shop_hero_names(self) -> list[str]:
        return [s.name for s in self.shop_slots if s.name]

    def board_hero_names(self) -> list[str]:
        return [h.name for h in self.board_heroes]

    def is_interest_threshold(self) -> bool:
        """True if gold is at or above an interest-earning threshold (10,20,30,40,50)."""
        return self.gold >= 10 and self.gold % 10 == 0

    def interest_gold(self) -> int:
        """Gold earned from interest next round (max 5)."""
        return min(self.gold // 10, 5)

    def can_level_up(self) -> bool:
        return self.gold >= 4  # Leveling costs 4 gold

    def summary(self) -> str:
        board_str = ", ".join(self.board_hero_names()) or "空"
        shop_str = ", ".join(self.shop_hero_names()) or "空"
        syn_str = " | ".join(
            f"{s.name}{s.active_threshold}" for s in self.synergies if s.active_threshold > 0
        ) or "无"
        return (
            f"回合 {self.round_num} | 等级 {self.level} | 金币 {self.gold}g\n"
            f"场上: {board_str}\n"
            f"商店: {shop_str}\n"
            f"羁绊: {syn_str}"
        )


class GameStateManager:
    """
    Thread-safe container for the latest GameState.
    Recognition modules call update(); strategy engine and UI call get().
    """

    def __init__(self):
        self._state = GameState()
        self._lock = threading.RLock()

    def get(self) -> GameState:
        with self._lock:
            return self._state

    def update(self, **kwargs):
        """Merge partial updates into the current state."""
        with self._lock:
            for key, value in kwargs.items():
                if hasattr(self._state, key):
                    setattr(self._state, key, value)
            self._state.last_updated = time.time()

    def replace(self, new_state: GameState):
        with self._lock:
            self._state = new_state
