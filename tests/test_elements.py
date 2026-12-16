# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

"""地图元素：1~3 关无特殊地形；4+ 关六种中随机 3 种；尖刺/地雷/炸药桶/水面/草丛行为。"""
import glob
import importlib.util
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame
pygame.init()

path = os.environ.get("TANK_FILE") or [
    f for f in glob.glob(_os.path.join(_ROOT, "*.py"))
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


def all_el():
    return (set(m.GRASS_CELLS) | set(m.MUD_CELLS) | set(m.WATER_CELLS)
            | set(m.SPIKE_CELLS) | set(m.MINE_CELLS) | set(m.BARREL_CELLS))


def present_kinds():
    out = set()
    if m.GRASS_CELLS:
        out.add("grass")
    if m.MUD_CELLS:
        out.add("mud")
    if m.WATER_CELLS:
        out.add("water")
    if m.SPIKE_CELLS:
        out.add("spike")
    if m.MINE_CELLS:
        out.add("mine")
    if m.BARREL_CELLS:
        out.add("barrel")
    return out


def build_with(*need):
    """反复生成第 4 关直到抽中 need 里列出的地形。"""
    for _ in range(80):
        w = m.build_world(4)
        if set(need) <= present_kinds():
            return w
    raise RuntimeError("没能生成含 %s 的第 4 关" % (need,))


# ---- 生成 ----
for stage in (1, 2, 3):
    walls, brick, steel, spring, portals, player, enemies, intel, lights = m.build_world(stage)
    check(f"阶段{stage} 不出现特殊地形", not all_el(), len(all_el()))

for stage in (4, 5, 6):
    walls, brick, steel, spring, portals, player, enemies, intel, lights = m.build_world(stage)
    picks = m.STAGE_PICKS.get(stage, [])
    pcells = set()
    for p in portals:
        pcells |= p.cells()
    solid = walls | m.SPRING_CELLS | pcells
    el = all_el()
    check(f"阶段{stage} 随机出现恰好 3 种", len(picks) == 3, picks)
    check(f"阶段{stage} 实际出现的地形与提示一致",
          present_kinds() == set(picks), (sorted(present_kinds()), picks))
    check(f"阶段{stage} 提示图标与抽中一致", m.stage_new_icons(stage) == picks)
    check(f"阶段{stage} 元素不与墙/弹簧/传送门重叠", not (el & solid))
    hard = set(m.WATER_CELLS) | set(m.SPIKE_CELLS) | set(m.MINE_CELLS) | set(m.BARREL_CELLS)
    check(f"阶段{stage} 危险/阻挡元素不在玩家/敌人身上",
          not any(c in hard for e in [player] + enemies for c in e.occupied_cells()))
    check(f"阶段{stage} 地图连通",
          all((e.gx, e.gy) in m.FITS for e in enemies) and (player.gx, player.gy) in m.FITS)

# ---- 定时尖刺 ----
walls, brick, steel, spring, portals, player, enemies, intel, lights = build_with("spike")
sc = next(iter(m.SPIKE_CELLS))
check("尖刺伸出 2 秒缩回 2 秒", m.spike_extended(sc, 0) and not m.spike_extended(sc, 120)
      and m.spike_extended(sc, 240))
player.hp = 3
player.spike_cd = 0
player.stun = 0
player.gx, player.gy = sc
m.trigger_traps(player, 0, walls, enemies, player, True)
check("尖刺伸出踩上扣 1 血 + 眩晕", player.hp == 2 and player.stun == 18, (player.hp, player.stun))
player.spike_cd = 0
player.hp = 3
m.trigger_traps(player, 120, walls, enemies, player, True)
check("尖刺缩回时安全", player.hp == 3, player.hp)

# ---- 地雷：延迟 1 秒、3×3 ----
walls, brick, steel, spring, portals, player, enemies, intel, lights = build_with("mine")
mc = next(iter(m.MINE_CELLS))
player.gx, player.gy = mc
m.MINE_CELLS[mc] = None
m.trigger_traps(player, 10, walls, enemies, player, True)
check("地雷踩上延迟 60 帧", m.MINE_CELLS[mc] == 70, m.MINE_CELLS[mc])


class Dummy:
    def __init__(self, gx, gy):
        self.gx, self.gy = gx, gy
        self.hp = 3

    def occupied_cells(self):
        return {(self.gx + dx, self.gy + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}


# ---- 炸药桶：十字半径 6 + 中心 3×3 ----
cx, cy = 30, 20
near = Dummy(cx + 4, cy)
diag = Dummy(cx + 2, cy + 2)
far = Dummy(cx + 8, cy)
allies = [near, diag, far]
m.BARREL_CELLS.discard((cx, cy)); m.MINE_CELLS.pop((cx, cy), None)
m.explode_cell(cx, cy, 0, walls, allies, player, cross_radius=m.BARREL_BLAST_RADIUS)
check("炸药桶爆炸命中横向 4 格处", near.hp == 2, near.hp)
check("炸药桶爆炸命中斜向 2,2（中心 3×3）", diag.hp == 2, diag.hp)
check("炸药桶爆炸不命中横向 8 格车体", far.hp == 3, far.hp)

near.hp = diag.hp = far.hp = 3
m.explode_cell(cx, cy, 0, walls, allies, player, cross_radius=None)
check("地雷 3×3 命中斜向 2,2 的 3x3 车体", diag.hp == 2, diag.hp)
check("地雷 3×3 不命中 6 格外", far.hp == 3, far.hp)

# ---- 水面挡坦克 ----
walls, brick, steel, spring, portals, player, enemies, intel, lights = build_with("water")
wc = next(iter(m.WATER_CELLS))
ok = player.can_place(wc[0], wc[1], m.RIGHT, walls, [])
check("水面挡住坦克落位", ok is False)

# ---- 草丛隐身 ----
walls, brick, steel, spring, portals, player, enemies, intel, lights = build_with("grass")
gc = next(iter(m.GRASS_CELLS))
player.gx, player.gy = gc
e = enemies[0]
check("玩家在草丛里敌人看不见", e._see_player(player, walls) is False)

print("\nfails:", fails)
sys.exit(1 if fails else 0)
