# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

"""弹簧板不重叠 + 弹簧对敌人是障碍。"""
import glob
import importlib.util
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame
pygame.init()

path = [f for f in glob.glob(_os.path.join(_ROOT, "*.py"))
        if "pygame" in open(f, encoding="utf-8").read()][0]
spec = importlib.util.spec_from_file_location("tankgame", path)
m = importlib.util.module_from_spec(spec)
sys.modules["tankgame"] = m
spec.loader.exec_module(m)

fails = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("  " + str(info) if info else ""))
    if not cond:
        fails.append(name)


def pads_of(world):
    walls, brick, steel, spring, portals, player, enemies, intel, lights = world
    m.SPRING_CELLS = spring
    pads = dict(m.SPRING_PADS)
    return spring, pads, player, enemies, walls, intel, lights


# ---- 1) 同一关里板与板不重叠 ----
w1 = m.build_world(3)
s1, pads1, *_ = pads_of(w1)
ok = True
items = list(pads1.items())
for i in range(len(items)):
    for j in range(i + 1, len(items)):
        (ax, ay), _ = items[i]
        (bx, by), _ = items[j]
        if abs(ax - bx) < 3 and abs(ay - by) < 3:
            ok = False
check("同关弹簧板互不重叠", ok, f"{len(pads1)} 块")
check("每块板恰好 9 格", len(s1) == 9 * len(pads1), f"{len(s1)} 格 / {len(pads1)} 块")

# ---- 2) 重建世界不会残留旧板 ----
w2 = m.build_world(4)
s2, pads2, *_ = pads_of(w2)
check("重建世界后弹簧板数量仍为 3~5", 3 <= len(pads2) <= 5, len(pads2))
check("重建世界后弹簧格数 = 9×板数（无旧格残留）", len(s2) == 9 * len(pads2),
      f"{len(s2)} vs {9 * len(pads2)}")
still = set(pads1) & set(pads2)
check("旧板位置不被沿用为新板（清空生效）", len(still) == 0, len(still))

# ---- 3) 敌人把弹簧当障碍 ----
walls, brick, steel, spring, portals, player, enemies, intel, lights = w2
hits = 0
jumps = 0
max_disp = 0
for frame in range(600):
    # 让玩家每 30 帧换个位置，逼敌人动起来
    if frame % 30 == 0:
        player.gx = 5 + (frame // 30) % (m.GRID_W - 10)
        player.gy = 5 + (frame // 60) % (m.GRID_H - 10)
    for e in list(enemies):
        old = (e.gx, e.gy)
        e.behave(player, walls, enemies, intel, lights, frame)
        if e.occupied_cells() & m.SPRING_CELLS:
            hits += 1
        disp = max(abs(e.gx - old[0]), abs(e.gy - old[1]))
        max_disp = max(max_disp, disp)
        if disp > 1:
            jumps += 1
check("敌人从不进入弹簧格", hits == 0, f"命中 {hits}")
check("敌人不会被弹簧弹飞（单帧位移<=1 格）", jumps == 0, f"最大位移 {max_disp}")

print("fails:", fails)
sys.exit(1 if fails else 0)
