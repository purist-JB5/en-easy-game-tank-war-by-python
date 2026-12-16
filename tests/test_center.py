# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

import glob, importlib.util, os, sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

path = [f for f in glob.glob(_os.path.join(_ROOT, "*.py"))
        if "pygame" in open(f, encoding="utf-8").read()][0]
spec = importlib.util.spec_from_file_location("tankgame", path)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (("  " + extra) if extra else ""))
    if not cond:
        fails.append(name)


SPRING = {(1, 1)}
BRICK = {(2, 1)}
STEEL = {(3, 1)}
empty = (0, 0)


def contact(ccell, hcells):
    return m.wall_contact(ccell, hcells, SPRING, BRICK, STEEL)


check("中心在弹簧 → spring", contact((1, 1), [(1, 1), (2, 1)]) == "spring")
check("中心在砖(盒子同时压住弹簧) → brick", contact((2, 1), [(1, 1), (2, 1)]) == "brick",
      "跨缝时以中心为准")
check("中心在钢 → steel", contact((3, 1), [(2, 1), (3, 1)]) == "steel")
check("中心在空格 → 退回弹簧优先", contact(empty, [(1, 1), (2, 1)]) == "spring")
check("中心在空格 → 退回砖", contact(empty, [(2, 1)]) == "brick")
check("中心在空格 → 退回钢", contact(empty, [(3, 1)]) == "steel")
check("什么都没碰到 → None", contact(empty, []) is None)
check("越界中心格不影响判定", contact((-1, 1), [(1, 1)]) == "spring")

# 真实几何：16px 一格，砖(10,10) 与弹簧(11,10) 相邻，缝在 x=176
B10, S11 = {(10, 10)}, {(11, 10)}
b = m.Bullet(172, 168, (1, 0), True)   # 盒子 (166,162,12,12)，横跨 10 和 11 两列
hcells = m.rect_cells(b.rect())
check("跨缝用例确实同时压住两格", (10, 10) in hcells and (11, 10) in hcells, str(hcells))
ccell = (int(b.x // m.POINT), int(b.y // m.POINT))
check("真实子弹: 中心在砖格 → 判砖",
      (ccell == (10, 10)) and
      m.wall_contact(ccell, hcells, S11, B10, set()) == "brick", "中心=%s" % (ccell,))

b2 = m.Bullet(176, 168, (1, 0), True)  # 中心正好压在缝上 → 落在弹簧一侧
hcells2 = m.rect_cells(b2.rect())
ccell2 = (int(b2.x // m.POINT), int(b2.y // m.POINT))
check("真实子弹: 中心压缝 → 归弹簧一半",
      (ccell2 == (11, 10)) and
      m.wall_contact(ccell2, hcells2, S11, B10, set()) == "spring" and
      (10, 10) in hcells2)

# 真实地图：每类墙的中心格都必须判成自己那一类
walls, brick, steel, spring, portals, player, enemies, intel, lights = m.build_world(4)


def cell_contact(c):
    ox, oy = c[0] * m.POINT + m.POINT // 2, c[1] * m.POINT + m.POINT // 2
    bb = m.Bullet(ox, oy, (1, 0), True)
    return m.wall_contact((int(bb.x // m.POINT), int(bb.y // m.POINT)),
                          m.rect_cells(bb.rect()), spring, brick, steel)


bad_brick = [c for c in brick if cell_contact(c) != "brick"]
bad_spring = [c for c in spring if cell_contact(c) != "spring"]
bad_steel = [c for c in steel if cell_contact(c) != "steel"]
check("真实地图: 砖格全部判成 brick", not bad_brick, "错 %d" % len(bad_brick))
check("真实地图: 弹簧格全部判成 spring", not bad_spring, "错 %d" % len(bad_spring))
check("真实地图: 钢格全部判成 steel", not bad_steel, "错 %d" % len(bad_steel))

print("\n%d checks, %d failed" % (12, len(fails)))
sys.exit(1 if fails else 0)
