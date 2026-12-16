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


# 第 4 关才有钢墙/弹簧墙/传送门，用它来验证"只有砖墙可破坏"
walls, brick, steel, spring, portals, player, enemies, intel, lights = m.build_world(4)
check("测试地图同时有钢墙和弹簧墙", bool(steel) and bool(spring),
      "钢%d 簧%d 砖%d" % (len(steel), len(spring), len(brick)))
check("三类墙体互不重叠",
      not (steel & spring) and not (brick & steel) and not (brick & spring))

n_before = len(walls)
sc = sorted(steel)[0]
hit = m.break_bricks([sc], walls, brick)
check("打钢墙: 一格都不碎", hit == 0 and sc in walls and sc in steel)
check("打钢墙: 墙体总数不变", len(walls) == n_before)

spc = sorted(spring)[0]
check("弹簧是地面元素：不在墙体里", spc not in walls and spc in spring)

bc = sorted(brick)[0]
hit = m.break_bricks([bc], walls, brick)
check("打砖墙: 碎 1 格", hit == 1)
check("打砖墙: 碰撞集和砖集同步移除", bc not in walls and bc not in brick)

# 一发子弹盖住两格砖 -> 两格都碎（不再只碎第一格）
pair = sorted(brick)[:2]
hit = m.break_bricks(pair, walls, brick)
check("跨两格砖: 两格都碎", hit == 2 and all(c not in brick for c in pair))

# 混着传：砖碎、钢/簧不动
mix_brick = sorted(brick)[0]
hit = m.break_bricks([mix_brick, sc, spc], walls, brick)
check("混合命中: 只碎砖", hit == 1 and sc in walls and mix_brick not in walls)

# FITS 与实时墙体保持一致（碎砖只会让它变大，不会留下非法可走格）
bad = [c for c in list(m.FITS)[:4000] if not m.center_fits(c[0], c[1], walls)]
check("FITS 里没有与当前墙体矛盾的格子", not bad, "越界 %d 个" % len(bad))

print("\n%d checks, %d failed" % (11, len(fails)))
sys.exit(1 if fails else 0)
