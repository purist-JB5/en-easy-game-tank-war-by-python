# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

"""新增大招校验：激光炮 / 时缓 / 追踪弹。"""
import importlib.util
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame
pygame.init()

SRC = os.environ.get("TANK_FILE") or _os.path.join(_ROOT, "坦克大战.py")
src = open(SRC, encoding="utf-8").read()
spec = importlib.util.spec_from_file_location("tankg2", SRC)
m = importlib.util.module_from_spec(spec)
sys.modules["tankg2"] = m
spec.loader.exec_module(m)

fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


check("6 个大招都在 SKILLS 里", set(m.SKILLS) == {"shotgun", "ball", "invuln", "laser", "slow", "homing"})
check("激光 5s/15s", m.LASER_TIME == 300 and m.LASER_CD == 900)
check("时缓 5s/20s", m.SLOW_TIME == 300 and m.SLOW_CD == 1200)
check("追踪弹 5s/18s", m.HOMING_TIME == 300 and m.HOMING_CD == 1080)
check("选技能界面有 6 张卡", all(k in src for k in ('"laser": pygame.Rect', '"slow": pygame.Rect', '"homing": pygame.Rect')))
check("时缓逻辑存在", 'player.skill_active("slow") and (frame % 2)' in src)

# 激光：在真实地图上放一个同列/同行的敌人
walls, brick, steel, spring, portals, player, enemies, intel, lights = m.build_world(1)
m.BRICK_CELLS, m.STEEL_CELLS = brick, steel
m.BEAMS.clear()
path = None
for d in m.DIRS:
    gx, gy = player.gx, player.gy
    cells = []
    ok = True
    for _ in range(10):
        gx, gy = gx + d[0], gy + d[1]
        if not (0 <= gx < m.GRID_W and 0 <= gy < m.GRID_H) or (gx, gy) in steel:
            break
        cells.append((gx, gy))
    if len(cells) >= 5:
        cell = next((c for c in cells if c not in walls), None)
        if cell is not None:
            path = (d, cell)
            break
check("测试找到可用射线", path is not None)
if path:
    d, cell = path
    player.dir = d
    e = m.Enemy(cell[0], cell[1])
    e.hp = 1
    hits = m.fire_laser(player, 10, walls, enemies + [e])
    check("激光命中路径上的敌人", e in hits)
    check("激光产生光束记录", len(m.BEAMS) == 1)
    # 沿路径的砖块被击碎（如果中间有）
    hit_cells = m.BEAMS[0]
    check("光束从玩家中心出发", hit_cells[0] == player.center()[0] and hit_cells[1] == player.center()[1])
    # 钢块挡停：在路径上放一块钢，激光不应穿过
    m.BEAMS.clear()
    gx, gy = player.gx + d[0], player.gy + d[1]
    old_steel = set(m.STEEL_CELLS)
    if 0 <= gx < m.GRID_W and 0 <= gy < m.GRID_H:
        m.STEEL_CELLS = old_steel | {(gx, gy)}
        m.fire_laser(player, 11, walls, [])
        check("钢块会挡住激光", len(m.BEAMS) == 1 and
              m.BEAMS[0][2] == gx * m.POINT + m.POINT // 2 and m.BEAMS[0][3] == gy * m.POINT + m.POINT // 2)
        m.STEEL_CELLS = old_steel

# 追踪弹：飞出后自己找最近目标
b = m.Bullet(100, 100, m.RIGHT, True)
b.homing = True
near = m.Enemy(8, 6)
far = m.Enemy(40, 6)
near.hp = 1
far.hp = 1
m.HOMING_TARGETS = [far, near]
b.target = far
b.update()
check("追踪弹自己改追最近的敌人", b.target is near)
near.hp = 0
b.update()
check("最近目标死后改追下一个", b.target is far)
b2 = m.Bullet(100, 100, m.RIGHT, True)
b2.homing = True
tg = m.Enemy(10, 10)
tg.hp = 1
m.HOMING_TARGETS = [tg]
d0 = ((b2.x - tg.center()[0]) ** 2 + (b2.y - tg.center()[1]) ** 2) ** 0.5
for _ in range(20):
    b2.update()
d1 = ((b2.x - tg.center()[0]) ** 2 + (b2.y - tg.center()[1]) ** 2) ** 0.5
check("追踪弹会转向目标（距离变小）", d1 < d0 - 50)
m.HOMING_TARGETS = []

# 大招间隔重选规则：第 3、6、9…关
check("第3关重选", m.skill_reselect_stage(3))
check("第7关重选", m.skill_reselect_stage(7))
check("第11关重选", m.skill_reselect_stage(11))
check("第4关不重选", not m.skill_reselect_stage(4))
check("第5关不重选", not m.skill_reselect_stage(5))
check("第6关不重选", not m.skill_reselect_stage(6))
check("第8关不重选", not m.skill_reselect_stage(8))
print("fails:", fails)
sys.exit(0 if not fails else 1)
