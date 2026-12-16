# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

"""测试：① 车身任意格压尖刺/地雷会触发；② 炸药桶机器在中心空区域空投。"""
import glob
import os
import sys
import threading
import time
import runpy

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame

path = os.environ.get("TANK_FILE") or [f for f in glob.glob(_os.path.join(_ROOT, "*.py"))
                                       if "pygame" in open(f, encoding="utf-8").read()][0]

import importlib.util
spec = importlib.util.spec_from_file_location("tankgame", path)
m = importlib.util.module_from_spec(spec)
sys.modules["tankgame"] = m
spec.loader.exec_module(m)

fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("  " + str(extra) if extra else ""))
    if not cond:
        fails.append(name)


pygame.init()
pygame.display.set_mode((1, 1))

# ---- ① 车身任意格压尖刺 ----
walls, brick, steel, spring, portals, player, enemies, intel, lights = m.build_world(4)
e = enemies[0]
e.gx, e.gy = 20, 20
body = e.occupied_cells()
edge = sorted(body - {(20, 20)})[0]
m.SPIKE_CELLS.clear()
m.SPIKE_CELLS[edge] = 0
e.hp = 2
e.spike_cd = 0
e.stun = 0
m.trigger_traps(e, 0, walls, enemies, player, False)
check("敌人车身边缘压到伸出的尖刺也会扣血", e.hp == 1 and e.stun > 0, f"edge={edge} hp={e.hp} stun={e.stun}")

m.SPIKE_CELLS[edge] = 0
e.hp = 2
e.spike_cd = 0
m.trigger_traps(e, 120, walls, enemies, player, False)
check("尖刺缩回时车身压着不扣血", e.hp == 2, f"hp={e.hp}")
m.SPIKE_CELLS.clear()

# ---- 地雷：车身边缘踩到也会引爆 ----
m.MINE_CELLS.clear()
m.MINE_CELLS[edge] = None
e.hp = 2
m.trigger_traps(e, 200, walls, enemies, player, False)
check("车身边缘压到地雷会进入引信", m.MINE_CELLS.get(edge) == 260, m.MINE_CELLS.get(edge))
m.MINE_CELLS.clear()
# 外框四个角也算
m.MINE_CELLS[(19, 19)] = None
e.gx, e.gy = 20, 20
m.trigger_traps(e, 300, walls, enemies, player, False)
check("外框边角碰到地雷也算", m.MINE_CELLS.get((19, 19)) == 360, m.MINE_CELLS.get((19, 19)))
m.MINE_CELLS.clear()

# ---- ② 炸药桶空投选点 ----
walls, brick, steel, spring, portals, player, enemies, intel, lights = m.build_world(4)
c = m.pick_barrel_drop_cell(walls, player, enemies, [])
cells3 = {(c[0] + dx, c[1] + dy) for dx in range(3) for dy in range(3)} if c is not None else set()
check("空投点存在且 3×3 在中央区域", c is not None and 8 <= c[0] <= 49 and 4 <= c[1] <= 36, c)
if c is not None:
    ok = all((cc not in walls and cc not in m.WATER_CELLS and cc not in m.GRASS_CELLS
              and cc not in m.MUD_CELLS and cc not in m.SPIKE_CELLS and cc not in m.MINE_CELLS
              and cc not in m.BARREL_CELLS and cc not in m.SPRING_PAD_OF) for cc in cells3)
    check("空投 3×3 不是特殊地形/弹簧/传送门/道具/坦克", ok, c)

# ---- ② 实机：第4关等待 5 秒看空投 ----
shots = {}
_t0 = time.time()
_orig_flip = pygame.display.flip


def _flip():
    _orig_flip()
    t = time.time() - _t0
    if t >= 13.0 and "barrel_drop.png" not in shots:
        p = os.path.join(_OUT, "barrel_drop.png")
        pygame.image.save(pygame.display.get_surface(), p)
        shots["barrel_drop.png"] = p


pygame.display.flip = _flip


def post(type_, **kw):
    pygame.event.post(pygame.event.Event(type_, kw))


def driver():
    time.sleep(0.9)
    post(pygame.MOUSEBUTTONDOWN, pos=(610, 669), button=1)   # 开发者
    time.sleep(0.4)
    post(pygame.MOUSEBUTTONDOWN, pos=(610, 472), button=1)   # 弹窗：阶段4
    time.sleep(0.6)
    post(pygame.MOUSEBUTTONDOWN, pos=(490, 300), button=1)   # 选“霰弹”
    time.sleep(13.5)
    post(pygame.QUIT)
    time.sleep(1.5)
    print("TIMEOUT")
    os._exit(3)


_thread = threading.Thread(target=driver, daemon=True)
_thread.start()
try:
    _g = runpy.run_path(path, run_name="__main__")
except SystemExit:
    _g = {}
except Exception:
    import traceback
    traceback.print_exc()
    os._exit(1)
if _g:
    print("after run: barrels=", len(_g.get("BARREL_CELLS", ())),
          "drops=", len(_g.get("BARREL_DROPS", ())),
          "bullets=", len(_g.get("bullets", ())))

print("shot:", shots)
print("fails:", fails)
sys.exit(0 if not fails and shots else 4)
