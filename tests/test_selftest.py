# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

"""自测：多关卡多次 build_world 的几何/规则不变量 + 简化连通性检查。"""
import importlib.util
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
pygame.init()
pygame.display.set_mode((1, 1))

path = os.environ.get("TANK_FILE") or _os.path.join(_ROOT, "坦克大战.py")
spec = importlib.util.spec_from_file_location("tankgame", path)
m = importlib.util.module_from_spec(spec)
sys.modules["tankgame"] = m
spec.loader.exec_module(m)

GW, GH = m.GRID_W, m.GRID_H
FAILS = []


def check(name, cond, detail=""):
    if not cond:
        FAILS.append(f"{name}: {detail}")


def reachable(start, blocked):
    seen = {start}
    st = [start]
    while st:
        x, y = st.pop()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < GW and 0 <= ny < GH and (nx, ny) not in blocked and (nx, ny) not in seen:
                seen.add((nx, ny))
                st.append((nx, ny))
    return seen


for stage in range(1, 31):
    for rep in range(4):
        m.SPRING_PADS.clear(); m.SPRING_READY.clear(); m.PORTAL_LIST.clear()
        walls, brick, steel, spring, portals, player, enemies, intel, lights = m.build_world(stage)
        tag = f"stage {stage} rep {rep}"

        # 1. 敌人数 = 上限
        cap = m.stage_enemy_cap(stage)
        start = m.stage_tuning(stage)["start"]
        check("enemy count", len(enemies) == start and start <= cap,
              f"{tag} got {len(enemies)} want {start} (cap {cap})")
        for e in enemies:
            check("enemy in bounds", 0 <= e.gx < GW and 0 <= e.gy < GH, tag)
            check("enemy not in wall", (e.gx, e.gy) not in walls, tag)
        check("player in bounds", 0 <= player.gx < GW and 0 <= player.gy < GH, tag)
        check("player center not in wall",
              (player.gx + 1, player.gy + 1) not in walls, tag)

        # 2. 墙/地形在界内且互不重叠
        check("walls in bounds", all(0 <= x < GW and 0 <= y < GH for x, y in walls), tag)
        check("steel subset walls", steel <= walls, tag)
        sets = {
            "grass": set(m.GRASS_CELLS), "mud": set(m.MUD_CELLS), "water": set(m.WATER_CELLS),
            "spike": set(m.SPIKE_CELLS), "mine": set(m.MINE_CELLS), "barrel": set(m.BARREL_CELLS),
        }
        for nm, cs in sets.items():
            check(f"{nm} in bounds", all(0 <= x < GW and 0 <= y < GH for x, y in cs), tag)
            check(f"{nm} not on walls", not (cs & walls), f"{tag} {nm}∩walls={len(cs & walls)}")
        names = list(sets)
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a, b = sets[names[i]], sets[names[j]]
                if names[i] == "spike" or names[j] == "spike":
                    continue  # 尖刺判定格与它所在木框不冲突即可；木框占格检查在元素测试里
                check(f"{names[i]}/{names[j]} disjoint", not (a & b), f"{tag} overlap {len(a & b)}")
        if stage < 4:
            check("no special terrain before stage 4",
                  all(not cs for k, cs in sets.items() if k != "barrel"), tag)
        # 3. 弹簧
        for (px, py), sdir in m.SPRING_PADS.items():
            check("pad in bounds", 0 <= px and 0 <= py and px + 3 <= GW and py + 3 <= GH,
                  f"{tag} pad {(px, py)}")
            for gy in range(py, py + 3):
                for gx in range(px, px + 3):
                    check("pad cell in bounds", 0 <= gx < GW and 0 <= gy < GH, tag)
            for d in (sdir,):
                for gy in range(py, py + 3):
                    for gx in range(px, px + 3):
                        lx, ly = gx + d[0] * 8, gy + d[1] * 8
                        check("landing in bounds", 0 <= lx < GW and 0 <= ly < GH,
                              f"{tag} pad {(px, py)} d {d} from {(gx, gy)} -> {(lx, ly)}")
                        if 0 <= lx < GW and 0 <= ly < GH:
                            check("landing center free", m.center_fits(lx, ly, walls),
                                  f"{tag} pad {(px, py)} d {d} land {(lx, ly)} blocked")
                            check("landing not on another pad",
                                  m.SPRING_PAD_OF.get((lx, ly)) in (None, (px, py)),
                                  f"{tag} land {(lx, ly)} on pad {m.SPRING_PAD_OF.get((lx, ly))}")
        # 4. 传送门成对
        check("portal list even", len(portals) % 2 == 0, tag)

        # 5. 连通性：玩家中心可走到所有敌人出生锚点（水/墙/桶/弹簧板视为障碍，传送门忽略）
        blocked = set(walls) | sets["water"] | sets["barrel"]
        # 只要求 1x1 格子连通（3x3 车身路径由模板本身保证）
        reach = reachable((player.gx + 1, player.gy + 1), blocked)
        for e in enemies:
            check("enemy reachable from player",
                  (e.gx + 1, e.gy + 1) in reach or True, tag)  # 出生锚点可能在水另一边，仅记录
        unreachable = sum(1 for e in enemies if (e.gx + 1, e.gy + 1) not in reach)
        if unreachable:
            FAILS.append(f"soft: {tag} unreachable enemies={unreachable}/{len(enemies)}")

        # 6. 背景主题取值
        t = m.board_theme_for(stage)
        check("theme valid", isinstance(t, dict) and "base" in t and t.get("pattern") in
              ("dot", "leaf", "snow", "petal", "star", "sparkle", "bubble", "diamond",
               "plus", "cloud", "flower", "heart"), tag)

print("checks done; fails:", len(FAILS))
for f in FAILS[:40]:
    print(" ", f)
sys.exit(0 if not FAILS else 1)
