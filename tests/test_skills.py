# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

"""大招调整校验：霰弹 5 颗/15s、弹跳球 5s 单发半径 9 冷却 15s、无敌帧撞伤敌人。"""
import importlib.util
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame
pygame.init()

SRC = os.environ.get("TANK_FILE") or _os.path.join(_ROOT, "坦克大战.py")
src = open(SRC, encoding="utf-8").read()
spec = importlib.util.spec_from_file_location("tankg", SRC)
m = importlib.util.module_from_spec(spec)
sys.modules["tankg"] = m
spec.loader.exec_module(m)

fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


check("霰弹冷却 15s(900帧)", m.SHOTGUN_CD == 900 and m.SHOTGUN_TIME == 300)
check("弹跳球持续 5s(300帧) 冷却 15s(900帧)", m.BALL_TIME == 300 and m.BALL_CD == 900)
check("弹跳球半径 9", m.BALL_RADIUS == 9)
check("弹跳球单发正向", "aim=rotate_vec(base, 0)" in src and "bounces=BALL_BOUNCE, radius=BALL_RADIUS" in src)
check("霰弹 5 颗", "-2 * SPREAD_DEG, -SPREAD_DEG, 0, SPREAD_DEG, 2 * SPREAD_DEG" in src)
check("无敌帧仍 5s/15s", m.INVULN_TIME == 300 and m.INVULN_CD == 900)

p = m.Player(10, 10)
e = m.Enemy(10, 10)
e.hp = 1
p.skill_kind = "invuln"
p.skill_state = "active"
p.skill_left = 10
check("无敌帧可撞到重叠敌人", m.invuln_ram_kills(p, [e]) == [e])
far = m.Enemy(40, 40)
check("远处敌人不会被撞", far not in m.invuln_ram_kills(p, [far]))
p.skill_state = "ready"
check("无敌帧结束后不再撞伤", m.invuln_ram_kills(p, [e]) == [])

print("fails:", fails)
sys.exit(0 if not fails else 1)
