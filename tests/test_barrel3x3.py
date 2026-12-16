# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

"""测试：3×3 火药桶（结构 / 3 次命中点燃 / 3 秒倒计时 / 爆炸半径 6 + 中心 3×3 / 模板位置不重叠）。"""
import importlib.util
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame
pygame.init()

path = os.environ.get("TANK_FILE") or [f for f in os.listdir(_ROOT)
                                       if f.endswith(".py")][0]
if not os.path.isabs(path):
    path = os.path.join(_ROOT, path)

spec = importlib.util.spec_from_file_location("tankgame", path)
m = importlib.util.module_from_spec(spec)
sys.modules["tankgame"] = m
spec.loader.exec_module(m)

fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("  " + str(extra) if extra else ""))
    if not cond:
        fails.append(name)


# 模板里每个桶都是 3x3 且不和其他元素重叠
for name, fn in (("a", m._tmpl_a), ("b", m._tmpl_b), ("c", m._tmpl_c), ("d", m._tmpl_d),
                 ("e", m._tmpl_e), ("f", m._tmpl_f), ("g", m._tmpl_g), ("h", m._tmpl_h),
                 ("i", m._tmpl_i)):
    d = fn()
    others = set()
    for k, v in d.items():
        if k != "barrels":
            others |= v
    pads = m._barrel_pads_from_cells(d["barrels"])
    cells = set()
    for px, py in pads:
        cells |= {(px + dx, py + dy) for dx in range(3) for dy in range(3)}
    check(f"模板 {name}: 桶是 3×3 且不重叠",
          cells == d["barrels"] and len(cells) == 9 * len(pads) and not (cells & others),
          f"pads={pads}")

# 结构登记
m.GRASS_CELLS.clear(); m.WATER_CELLS.clear(); m.MUD_CELLS.clear()
m.SPIKE_CELLS.clear(); m.MINE_CELLS.clear()
m.BARREL_CELLS.clear(); m.BARREL_FUSE.clear(); m.BARREL_HITS.clear()
m.BARREL_PADS.clear(); m.BARREL_PAD_OF.clear()
m._add_barrel_pad(20, 20)
check("登记后 9 格都在 BARREL_CELLS", len(m.BARREL_CELLS) == 9 and (22, 22) in m.BARREL_CELLS)
check("9 格都映射回左上角", all(m.BARREL_PAD_OF[c] == (20, 20) for c in m.BARREL_CELLS))

# 3 次命中点燃 + 3 秒倒计时
check("第1次命中直接记录", m.hit_barrel_cell((20, 20), 100) and m.BARREL_HITS.get((20, 20)) == 1
      and (20, 20) not in m.BARREL_FUSE)
check("第2次命中记录为 2", m.hit_barrel_cell((22, 22), 110) and m.BARREL_HITS.get((20, 20)) == 2)
check("第3次命中点燃引信", m.hit_barrel_cell((21, 21), 120)
      and m.BARREL_FUSE.get((20, 20)) == 120 + m.BARREL_FUSE_FRAMES)
check("点燃后再打不再重置倒计时", m.hit_barrel_cell((20, 21), 150)
      and m.BARREL_FUSE.get((20, 20)) == 120 + m.BARREL_FUSE_FRAMES)


class Dummy:
    def __init__(self, gx, gy, hp=3):
        self.gx, self.gy, self.hp, self.shield, self.invincible = gx, gy, hp, 0, 0
        self.invuln_timer = 0

    def occupied_cells(self):
        return {(self.gx + dx, self.gy + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}

    def take_hit(self, from_enemy=True):
        self.hp -= 1


center = (21, 21)
near = Dummy(center[0] + 4, center[1])      # 在十字上
diag = Dummy(center[0] + 2, center[1] + 2)  # 靠中心 3x3
far = Dummy(center[0] + 8, center[1])       # 超出半径 6
enemies = [near, diag, far]
walls = set()
m.BRICK_CELLS.clear()
m.EXPLOSIONS.clear()
m.tick_barrels(120 + m.BARREL_FUSE_FRAMES, walls, enemies, None)
check("倒计时到期后整块 3×3 移除", not m.BARREL_CELLS and not m.BARREL_PADS
      and not m.BARREL_PAD_OF and (20, 20) not in m.BARREL_FUSE)
check("爆炸命中横向 4 格处", near.hp == 2, near.hp)
check("爆炸命中斜向 2,2（中心 3×3）", diag.hp == 2, diag.hp)
check("爆炸不命中横向 8 格处", far.hp == 3, far.hp)
cells = m.EXPLOSIONS[0][3] if m.EXPLOSIONS else set()
check("爆炸范围各方向宽 3 且长到 6 格", (27, 21) in cells and (27, 22) in cells
      and (15, 21) in cells and (15, 20) in cells and (20, 27) in cells
      and (27, 23) not in cells and (28, 21) not in cells, len(cells))
check("爆炸范围不含横向 7 格外", (28, 21) not in cells and (21, 28) not in cells)

print("fails:", fails)
sys.exit(0 if not fails else 4)
