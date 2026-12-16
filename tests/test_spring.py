# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

"""弹簧逻辑单元测试：3x3 大板、固定朝向、固定飞 8 格（可隔墙飞，只判断落地点）、
整板冷却 5 秒、落地砸敌、放置限定（离边、避出生点、落点带可站）。"""
import glob
import importlib.util
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
pygame.init()
pygame.display.set_mode((100, 100))

path = os.environ.get("TANK_FILE") or [f for f in glob.glob(_os.path.join(_ROOT, "*.py"))
        if "pygame" in open(f, encoding="utf-8").read()][0]
spec = importlib.util.spec_from_file_location("tankgame", path)
mod = importlib.util.module_from_spec(spec)
sys.modules["tankgame"] = mod
spec.loader.exec_module(mod)

fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("  " + extra if extra else ""))
    if not cond:
        fails.append(name)


def landing_of(cell, d):
    return (cell[0] + d[0] * mod.SPRING_RANGE, cell[1] + d[1] * mod.SPRING_RANGE)


def landing_valid(cell, d, walls):
    t = landing_of(cell, d)
    return (0 <= t[0] < mod.GRID_W and 0 <= t[1] < mod.GRID_H
            and mod.center_fits(t[0], t[1], walls) and t not in mod.SPRING_CELLS)


walls, brick, steel, spring, portals, player, enemies, intel, lights = mod.build_world(3)

pads = list(mod.SPRING_PADS)
check("弹簧板 3~5 块", 3 <= len(pads) <= 5, str(len(pads)))
check("每块板 9 格", len(spring) == 9 * len(pads), "%d 格 / %d 块" % (len(spring), len(pads)))
check("弹簧不在墙体里", all(c not in walls for c in spring))
check("弹簧有朝向", all(c in mod.SPRING_DIRS for c in spring))
check("同一块板朝向一致",
      all(len({mod.SPRING_DIRS[(px + dx, py + dy)]
               for dx in range(3) for dy in range(3)}) == 1 for px, py in pads))
check("弹簧是 8 格射程", mod.SPRING_RANGE == 8)

# 放置限定
anchors = mod.build_spawn_anchors()
for pad in pads:
    d = mod.SPRING_PADS[pad]
    check(f"板 {pad} 距地图边缘 ≥2", pad[0] >= 2 and pad[1] >= 2
          and pad[0] + 2 <= mod.GRID_W - 3 and pad[1] + 2 <= mod.GRID_H - 3)
    far = all(abs((pad[0] + dx) - ax) > 3 or abs((pad[1] + dy) - ay) > 3
              for dx in range(3) for dy in range(3)
              for ax, ay in anchors + [(mod.GRID_W // 2, mod.GRID_H // 2)])
    check(f"板 {pad} 远离出生点", far)
    ok = all(landing_valid((pad[0] + i, pad[1] + j), d, walls)
             and landing_of((pad[0] + i, pad[1] + j), d) not in mod.SPRING_PAD_OF
             for i in range(3) for j in range(3))
    check(f"板 {pad} 落点带 (3x3) 全部可站", ok)

# 从板内不同入口触发，都恰好飞 8 格
pad = sorted(pads)[0]
d = mod.SPRING_PADS[pad]
for off in ((0, 0), (2, 2), (1, 1)):
    cell = (pad[0] + off[0], pad[1] + off[1])
    mod.SPRING_READY.clear()
    player.gx, player.gy = cell
    launched = mod.spring_launch(player, walls, enemies, 0)
    dx, dy = player.gx - cell[0], player.gy - cell[1]
    check(f"入口 {off} 触发并恰好 8 格", launched and (dx, dy) == (d[0] * 8, d[1] * 8),
          f"dir={d} move=({dx},{dy})")
    check(f"入口 {off} 落点可站", mod.center_fits(player.gx, player.gy, walls)
          and (player.gx, player.gy) not in mod.SPRING_CELLS)

cell = (pad[0] + 1, pad[1] + 1)
mod.SPRING_READY.clear()
player.gx, player.gy = cell
mod.spring_launch(player, walls, enemies, 0)
check("整板冷却 5 秒", mod.SPRING_READY.get(pad) == mod.SPRING_COOL)

# 冷却期间同一块板任何格都不触发
other = (pad[0], pad[1] + 2)
player.gx, player.gy = other
check("冷却中不触发（板内其它格也不行）", not mod.spring_launch(player, walls, enemies, 1))
check("冷却到期后可再触发", mod.spring_launch(player, walls, enemies, mod.SPRING_COOL + 1))

# 隔墙飞：在中间（离起点 5 格）放 3x3 墙，落点不变，照样飞 8 格过去
pad2 = sorted(pads)[-1]
cell2 = (pad2[0] + 1, pad2[1] + 1)
d2 = mod.SPRING_PADS[pad2]
mid = (cell2[0] + d2[0] * 5, cell2[1] + d2[1] * 5)
walls_mid = set(walls)
for dx in (-1, 0, 1):
    for dy in (-1, 0, 1):
        walls_mid.add((mid[0] + dx, mid[1] + dy))
mod.SPRING_READY.clear()
player.gx, player.gy = cell2
launched = mod.spring_launch(player, walls_mid, enemies, 0)
dx2, dy2 = player.gx - cell2[0], player.gy - cell2[1]
check("中间有墙照样飞 8 格（隔墙飞）", launched and (dx2, dy2) == (d2[0] * 8, d2[1] * 8),
      f"move=({dx2},{dy2})")

# 落点被堵：不触发
tgt = landing_of(cell2, d2)
walls_end = set(walls)
for dx in (-1, 0, 1):
    for dy in (-1, 0, 1):
        walls_end.add((tgt[0] + dx, tgt[1] + dy))
mod.SPRING_READY.clear()
player.gx, player.gy = cell2
check("落点被墙堵住时不触发", not mod.spring_launch(player, walls_end, enemies, 0))
check("未触发时不进入冷却", mod.SPRING_READY.get(pad2) is None)

# 落地砸敌
landing = landing_of(cell2, d2)
enemy = enemies[0]
enemy.hp = 2
enemy.gx, enemy.gy = landing
hp_before = enemy.hp
mod.SPRING_READY.clear()
player.gx, player.gy = cell2
mod.spring_launch(player, walls, enemies, 0)
check("落地砸到敌人扣血", enemy.hp == hp_before - 1, f"hp {hp_before}->{enemy.hp} 落点 {landing}")

print()
print("fails:", fails)
sys.exit(0 if not fails else 1)
