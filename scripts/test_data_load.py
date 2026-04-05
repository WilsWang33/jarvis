"""验证 heroes.json 和 formations.json 加载是否正常"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

import json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from engine.strategy import StrategyEngine

eng = StrategyEngine()
eng.load()
print()

with open('data/heroes.json', encoding='utf-8') as f:
    raw = json.load(f)

heroes = {k: v for k, v in raw.items() if k != '备注'}

synergy_count = {}
for h, d in heroes.items():
    for s in d.get('synergies', []):
        synergy_count[s] = synergy_count.get(s, 0) + 1

print('--- 种族/职业英雄数量 ---')
for s, c in sorted(synergy_count.items(), key=lambda x: -x[1]):
    bar = '#' * c
    print(f'  {s:<8} {c:2}  {bar}')

print(f'\n共 {len(heroes)} 个英雄')

cost_dist = {}
for h, d in heroes.items():
    c = d.get('cost', 0)
    cost_dist[c] = cost_dist.get(c, 0) + 1
print('\n--- 费用分布 ---')
for cost in sorted(cost_dist):
    print(f'  {cost}费: {cost_dist[cost]}个')
