"""Quick smoke test for the strategy engine."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from engine.game_state import GameState, GameStateManager, HeroOnBoard, ShopSlot
from engine.strategy import StrategyEngine

strategy = StrategyEngine()
strategy.load()

state = GameState(
    board_heroes=[
        HeroOnBoard("\u9f99\u9a91\u58eb", stars=2),
        HeroOnBoard("\u6df7\u6c8c\u9a91\u58eb", stars=1),
        HeroOnBoard("\u659c\u738b", stars=2),
    ],
    bench_heroes=["\u9f99\u5c06"],
    shop_slots=[
        ShopSlot("\u6708\u4e4b\u9a91\u58eb", cost=4),
        ShopSlot("\u6697\u5f71\u8428\u6ee1", cost=2),
        ShopSlot("\u659c\u738b", cost=1),
        ShopSlot("", cost=0),
        ShopSlot("\u706b\u5973", cost=4),
    ],
    gold=37,
    level=6,
    round_num=12,
)

rec = strategy.analyze(state)
print("--- RECOMMENDATION ---")
print(f"Formation : {rec.formation_name} ({rec.formation_confidence*100:.0f}%)")
print(f"Action    : {rec.action} - {rec.action_reason}")
print(f"Buy       : {rec.buy_suggestions}")
print(f"Economy   : {rec.economy_tip}")
print(f"Synergies : {rec.synergy_tips}")
print(f"Carry     : {rec.carry_heroes}")
print()
print(state.summary())

top = strategy.top_recommendations(state, top_n=3)
print("\nTop 3 formations:")
for name, score in top:
    print(f"  {name}: {score*100:.0f}%")
