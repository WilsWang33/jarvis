"""模拟场景测试策略引擎"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
sys.path.insert(0, '.')

from engine.strategy import StrategyEngine
from engine.game_state import GameState, ShopSlot, HeroOnBoard

eng = StrategyEngine()
eng.load()

# 模拟：棋盘有4亡灵+3猎人，商店有核心猎人
state = GameState()
state.gold = 35
state.level = 7
state.round_num = 10

state.shop_slots = [
    ShopSlot("卓尔游侠", 3),
    ShopSlot("美杜莎",   5),
    ShopSlot("斧王",     1),
    ShopSlot("风行者",   2),
    ShopSlot("巫妖",     4),
]

state.board_heroes = [
    HeroOnBoard("卓尔游侠", 1, (0, 0)),
    HeroOnBoard("巫妖",     1, (1, 0)),
    HeroOnBoard("亚巴顿",   1, (2, 0)),
    HeroOnBoard("死亡先知", 1, (3, 0)),
    HeroOnBoard("风行者",   1, (4, 0)),
    HeroOnBoard("兽王",     1, (5, 0)),
    HeroOnBoard("狙击手",   1, (6, 0)),
]

# 先查看所有阵容得分
owned = set(h.name for h in state.board_heroes)
print(f"棋盘英雄: {owned}")
print("\n各阵容得分:")
scores = {name: eng._score_formation(owned, f) for name, f in eng._formations.items()}
for name, score in sorted(scores.items(), key=lambda x: -x[1])[:5]:
    print(f"  {name}: {score:.3f}")

print("\n各羁绊当前数量:")
all_fx = {**eng._synergy_fx.get("种族", {}), **eng._synergy_fx.get("职业", {})}
for syn_name in ["亡灵", "猎人", "精灵", "野兽"]:
    c = eng._count_synergy(owned, syn_name)
    if c > 0:
        print(f"  {syn_name}: {c} 个")
print()

rec = eng.analyze(state)
print(f"推荐阵容: {rec.formation_name}  (匹配度 {rec.formation_confidence})")
print(f"操作建议: {rec.action} — {rec.action_reason}")
print(f"经济提示: {rec.economy_tip}")
print()
print("羁绊状态:")
for tip in rec.synergy_tips:
    print(f"  {tip}")
print()
print(f"主C核心: {rec.carry_heroes}")
print(f"建议购买: {rec.buy_suggestions}")
print(f"过渡提示: {rec.transition_hint}")
