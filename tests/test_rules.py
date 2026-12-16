# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

"""第 4 关以后规则单测：敌人上限表、通关阈值、build_world 敌人数量。"""
import importlib.util
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame
pygame.init()

path = os.environ.get("TANK_FILE") or _os.path.join(_ROOT, "坦克大战.py")
spec = importlib.util.spec_from_file_location("tankgame", path)
m = importlib.util.module_from_spec(spec)
sys.modules["tankgame"] = m
spec.loader.exec_module(m)

fails = []


def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  [{info}]" if info else ""))
    if not ok:
        fails.append(name)


want_cap = {1: 3, 2: 4, 3: 4, 4: 5, 5: 6, 6: 6, 7: 7, 8: 7, 9: 8, 10: 8, 11: 8, 12: 8, 20: 8}
got_cap = {st: m.stage_enemy_cap(st) for st in want_cap}
check("敌人上限表", got_cap == want_cap, f"{got_cap}")

want_th = {1: 25, 2: 45, 3: 70, 4: 95, 5: 125, 6: 155, 7: 190, 8: 225, 9: 265, 10: 305, 11: 345, 20: 705}
got_th = {st: m.stage_clear_threshold(st) for st in want_th}
check("通关阈值表", got_th == want_th, f"{got_th}")

for st in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12):
    _, _, _, _, _, _, enemies, _, _ = m.build_world(st)
    start = m.stage_tuning(st)["start"]
    check(f"第 {st} 关开局敌人 = {start}", len(enemies) == start, f"实际 {len(enemies)} 个")

print("fails:", fails)
sys.exit(1 if fails else 0)
