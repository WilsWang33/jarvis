"""
Strategy engine for Dota Auto Chess.

Responsibilities:
  1. Load formation and hero data from JSON files
  2. Given a GameState, score each formation by synergy threshold completion
  3. Produce a Recommendation with actionable advice and real synergy effect descriptions
"""

import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

import json
from dataclasses import dataclass
from pathlib import Path

from engine.game_state import GameState, SynergyInfo

DATA_DIR = Path(__file__).parent.parent / "data"
FORMATIONS_PATH = DATA_DIR / "formations.json"
HEROES_PATH = DATA_DIR / "heroes.json"

INTEREST_THRESHOLDS = [10, 20, 30, 40, 50]


@dataclass
class Recommendation:
    formation_name: str
    formation_confidence: float     # 0~1
    buy_suggestions: list[str]      # Heroes to buy from shop
    avoid_heroes: list[str]         # Heroes that don't fit
    action: str                     # "存钱" | "升级" | "刷新" | "买棋"
    action_reason: str
    economy_tip: str
    synergy_tips: list[str]         # Active synergy effects + what's needed next
    transition_hint: str
    carry_heroes: list[str]


class StrategyEngine:

    def __init__(self):
        self._formations: dict = {}   # formation_name → formation data
        self._heroes: dict = {}       # hero_name → hero data
        self._synergy_fx: dict = {}   # synergy_name → {thresholds, effects, ...}

    def load(self):
        with open(FORMATIONS_PATH, encoding="utf-8") as f:
            raw_formations = json.load(f)
        with open(HEROES_PATH, encoding="utf-8") as f:
            raw_heroes = json.load(f)

        # Separate metadata from actual formations/heroes
        self._synergy_fx = raw_formations.pop("_synergy_effects", {})
        self._formations = {k: v for k, v in raw_formations.items()
                            if isinstance(v, dict) and "core" in v}
        self._heroes = {k: v for k, v in raw_heroes.items()
                        if k != "备注" and isinstance(v, dict)}

        print(f"[StrategyEngine] Loaded {len(self._formations)} formations, "
              f"{len(self._heroes)} heroes, "
              f"{sum(len(v) for v in self._synergy_fx.values())} synergy types")

    # ── Public API ─────────────────────────────────────────────────────────────

    def analyze(self, state: GameState) -> Recommendation:
        owned = set(state.all_hero_names())

        # Score all formations
        scores = {name: self._score_formation(owned, f)
                  for name, f in self._formations.items()}
        best_name = max(scores, key=scores.get)
        best = self._formations[best_name]

        # Synergy tips: all currently active effects + next targets
        synergy_tips = self._build_synergy_tips(owned, best_name, best)

        # What to buy from shop
        core_set = set(best.get("core", []))
        needed = core_set - owned
        buy_suggestions = [h for h in state.shop_hero_names() if h in needed]
        avoid = [h for h in state.shop_hero_names()
                 if h not in core_set][:3]

        action, reason = self._decide_action(state, best, buy_suggestions, owned)
        economy_tip = self._economy_tip(state)

        # Write computed synergies back into GameState for the overlay
        self._update_state_synergies(state, owned)

        return Recommendation(
            formation_name=best_name,
            formation_confidence=round(scores[best_name], 2),
            buy_suggestions=buy_suggestions,
            avoid_heroes=avoid,
            action=action,
            action_reason=reason,
            economy_tip=economy_tip,
            synergy_tips=synergy_tips,
            transition_hint=best.get("transition", ""),
            carry_heroes=best.get("carry", []),
        )

    def top_recommendations(self, state: GameState, top_n: int = 3) -> list[tuple[str, float]]:
        owned = set(state.all_hero_names())
        scores = {name: self._score_formation(owned, f)
                  for name, f in self._formations.items()}
        return sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_n]

    # ── Scoring ────────────────────────────────────────────────────────────────

    def _score_formation(self, owned: set, formation: dict) -> float:
        """
        Score = synergy threshold completion (60%) + core hero overlap (30%) + carry bonus (10%).
        Rewards formations where the player is already close to a synergy threshold.
        """
        key_synergy = formation.get("key_synergy", "")
        thresholds = formation.get("thresholds", [])
        core = set(formation.get("core", []))
        carry = set(formation.get("carry", []))

        # 1. Synergy threshold progress (how close to next threshold)
        syn_score = 0.0
        if key_synergy and thresholds:
            count = self._count_synergy(owned, key_synergy)
            max_threshold = max(thresholds)
            syn_score = min(count / max_threshold, 1.0)
            # Bonus for each threshold already reached
            reached = sum(1 for t in thresholds if count >= t)
            syn_score = syn_score * 0.7 + (reached / len(thresholds)) * 0.3

        # 2. Core hero overlap
        core_score = len(owned & core) / max(len(core), 1)

        # 3. Carry hero bonus
        carry_bonus = len(owned & carry) / max(len(carry), 1) * 0.1

        return syn_score * 0.6 + core_score * 0.3 + carry_bonus

    def _count_synergy(self, owned: set, synergy_name: str) -> int:
        """Count distinct owned heroes contributing to a synergy."""
        return sum(
            1 for h in owned
            if synergy_name in self._heroes.get(h, {}).get("synergies", [])
        )

    # ── Synergy tips ───────────────────────────────────────────────────────────

    def _build_synergy_tips(self, owned: set, formation_name: str, formation: dict) -> list[str]:
        """
        Build synergy tip lines:
        1. Currently ACTIVE effects (with real descriptions)
        2. Next threshold to reach for the target formation's key synergy
        """
        tips: list[str] = []
        all_fx = {**self._synergy_fx.get("种族", {}), **self._synergy_fx.get("职业", {})}

        # --- Active synergy effects ---
        active_synergies: list[tuple[str, int, dict]] = []
        for syn_name, fx in all_fx.items():
            count = self._count_synergy(owned, syn_name)
            if count <= 0:
                continue
            thresholds = fx.get("thresholds", [])
            reached = [t for t in thresholds if count >= t]
            if reached:
                active_synergies.append((syn_name, count, fx))

        # Sort by count desc, show top 4 active
        active_synergies.sort(key=lambda x: x[1], reverse=True)
        for syn_name, count, fx in active_synergies[:4]:
            thresholds = fx.get("thresholds", [])
            effects = fx.get("effects", [])
            # Current active tier
            active_tier_idx = max(
                i for i, t in enumerate(thresholds) if count >= t
            )
            effect_desc = effects[active_tier_idx] if active_tier_idx < len(effects) else ""
            # Next tier
            next_thresholds = [t for t in thresholds if t > count]
            if next_thresholds:
                gap = next_thresholds[0] - count
                tips.append(f"✓ {syn_name} {count}/{next_thresholds[0]}  {effect_desc}（再+{gap}个升级）")
            else:
                tips.append(f"✓ {syn_name} {count}  {effect_desc}【满级】")

        # --- Target formation: next threshold not yet reached ---
        key_synergy = formation.get("key_synergy", "")
        if key_synergy and key_synergy in all_fx:
            count = self._count_synergy(owned, key_synergy)
            fx = all_fx[key_synergy]
            thresholds = fx.get("thresholds", [])
            effects = fx.get("effects", [])
            next_t_list = [t for t in thresholds if t > count]
            if next_t_list:
                next_t = next_t_list[0]
                idx = thresholds.index(next_t)
                effect_desc = effects[idx] if idx < len(effects) else ""
                tips.append(f"→ 目标: {key_synergy} 还差 {next_t - count} 个到 {next_t}（{effect_desc}）")

        return tips

    # ── Action decision ────────────────────────────────────────────────────────

    def _decide_action(self, state: GameState, formation: dict,
                       buy_suggestions: list, owned: set) -> tuple[str, str]:
        gold = state.gold
        level = state.level
        round_num = state.round_num

        # Priority 1: core hero in shop
        if buy_suggestions:
            return "买棋", f"商店有核心棋子: {', '.join(buy_suggestions[:2])}"

        # Priority 2: shop has a hero that activates or advances a synergy
        shop_synergy_hero = self._find_synergy_activating_hero(state, owned)
        if shop_synergy_hero:
            return "买棋", f"买 {shop_synergy_hero} 可提升羁绊"

        # Priority 3: approaching interest threshold — save
        for threshold in INTEREST_THRESHOLDS:
            if threshold - 4 <= gold < threshold:
                return "存钱", f"再存 {threshold - gold}g 达到 {threshold}g 利息档"

        # Priority 4: level up if flush with cash
        if gold > 50 and level < 8:
            return "升级", "金币充裕，升级提高棋子费用池"

        # Priority 5: reroll if enough gold and mid-game
        if gold >= 30 and round_num >= 6:
            return "刷新", "金币足够，刷新寻找核心棋子"

        return "存钱", "等待下一回合利息"

    def _find_synergy_activating_hero(self, state: GameState, owned: set) -> str:
        """Return the first shop hero that would push any synergy to its next threshold."""
        all_fx = {**self._synergy_fx.get("种族", {}), **self._synergy_fx.get("职业", {})}
        for hero_name in state.shop_hero_names():
            if hero_name in owned:
                continue
            hero_synergies = self._heroes.get(hero_name, {}).get("synergies", [])
            for syn in hero_synergies:
                if syn not in all_fx:
                    continue
                count = self._count_synergy(owned, syn)
                thresholds = all_fx[syn].get("thresholds", [])
                # Would buying this hero hit a new threshold?
                if any(count + 1 == t for t in thresholds):
                    return hero_name
        return ""

    # ── Economy ────────────────────────────────────────────────────────────────

    def _economy_tip(self, state: GameState) -> str:
        gold = state.gold
        interest = state.interest_gold()
        parts = [f"利息 +{interest}g"]
        if gold >= 50:
            parts.append("已达最高利息档")
        else:
            next_t = next((t for t in INTEREST_THRESHOLDS if t > gold), None)
            if next_t:
                parts.append(f"差 {next_t - gold}g 到下档")
        if gold < 10:
            parts.append("金币偏少，慎刷新")
        return " | ".join(parts)

    # ── State update ───────────────────────────────────────────────────────────

    def _update_state_synergies(self, state: GameState, owned: set):
        """Compute all synergy counts with real thresholds and write back into GameState."""
        all_fx = {**self._synergy_fx.get("种族", {}), **self._synergy_fx.get("职业", {})}
        synergy_list = []
        for syn_name, fx in all_fx.items():
            count = self._count_synergy(owned, syn_name)
            if count == 0:
                continue
            thresholds = fx.get("thresholds", [])
            synergy_list.append(SynergyInfo(name=syn_name, current=count, thresholds=thresholds))

        state.synergies = sorted(synergy_list, key=lambda s: s.current, reverse=True)
