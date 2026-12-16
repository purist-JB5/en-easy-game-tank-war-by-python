# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

import glob, importlib.util, os, sys, time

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


# 用一块 12x12 的合成地图：x=6 一整列砖墙把地图切成两半
saved = (m.GRID_W, m.GRID_H, m.FITS, m.PORTAL_LIST)
m.GRID_W = m.GRID_H = 12
m.PORTAL_LIST = []
walls = {(6, y) for y in range(12)}
m.FITS = {(x, y) for x in range(12) for y in range(12) if m.center_fits(x, y, walls)}

check("初始: 墙两边不连通", m.astar(2, 6, 9, 6, walls) is None)
check("初始: 视线的确被墙挡住", not m.line_of_sight(2 * 16 + 8, 6 * 16 + 8,
                                                  9 * 16 + 8, 6 * 16 + 8, walls))

# 只打掉 1 格 —— 车体是 7 格、跨度 3x3，1 格缺口过不去
walls.discard((6, 6))
m.refresh_fits((6, 6), walls)
check("打掉1格: 视线已通(墙体数据是实时的)",
      m.line_of_sight(2 * 16 + 8, 6 * 16 + 8, 9 * 16 + 8, 6 * 16 + 8, walls))
p1 = m.astar(2, 6, 9, 6, walls)
check("打掉1格: A* 仍然过不去(缺口不够宽)", p1 is None, "1 格缺口对 3x3 车体太窄")

# 打成 3 格竖洞
for c in ((6, 5), (6, 7)):
    walls.discard(c)
    m.refresh_fits(c, walls)
p3 = m.astar(2, 6, 9, 6, walls)
check("打成3格竖洞: A* 通了", p3 is not None)
if p3:
    check("路径确实穿过缺口列 x=6", any(c[0] == 6 for c in p3),
          "路径长度 %d" % len(p3))

# 增量刷新不会把墙里已经不通的格子误加进去
check("墙未打掉的格子没被误加进 FITS", (6, 10) not in m.FITS)
check("缺口附近的车体中心已进 FITS", (5, 6) in m.FITS and (7, 6) in m.FITS)

# 恢复全局
m.GRID_W, m.GRID_H, m.FITS, m.PORTAL_LIST = saved

# 真实地图上的开销：一次 refresh 的耗时
m.FITS = set()
walls_real = {(x, y) for x in range(m.GRID_W) for y in range(m.GRID_H)
              if (x * 7 + y * 13) % 11 == 0}
t0 = time.perf_counter()
for i in range(2000):
    m.refresh_fits((5 + i % 40, 5 + i % 30), walls_real)
dt = (time.perf_counter() - t0) / 2000 * 1e6
check("单次增量刷新足够便宜(<100µs)", dt < 100, "%.1f µs/次" % dt)

print("\n%d checks, %d failed" % (11, len(fails)))
sys.exit(1 if fails else 0)
