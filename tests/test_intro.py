# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

"""验证：2~3 关有钢块、弹簧第 3 关起；并渲染各关开场提示（新样式）与真实倒计时序列。"""
import glob
import importlib.util
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame
pygame.init()

path = os.environ.get("TANK_FILE") or [f for f in glob.glob(_os.path.join(_ROOT, "*.py"))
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


for stage in (1, 2, 3, 4, 5, 6):
    walls, brick, steel, spring, portals, player, enemies, intel, lights = m.build_world(stage)
    print(f"stage {stage}: walls={len(walls)} steel={len(steel)} spring={len(spring)}")

s1 = m.build_world(1); s2 = m.build_world(2); s3 = m.build_world(3)
check("第1关无钢块、无弹簧", not s1[2] and not s1[3], (len(s1[2]), len(s1[3])))
check("第2关有钢块、无弹簧", bool(s2[2]) and not s2[3], (len(s2[2]), len(s2[3])))
check("第3关有钢块、有弹簧", bool(s3[2]) and bool(s3[3]), (len(s3[2]), len(s3[3])))
for st in (4, 5, 6):
    got = m.stage_new_icons(st)
    check(f"第{st}关提示 3 种特殊地形", len(got) == 3 and set(got) <= set(m.SPECIAL_KINDS), got)

# 渲染各关提示
font = m.load_font(16)
surf = pygame.Surface((900, 5 * 180))
surf.fill((255, 255, 255))
for i, st in enumerate((1, 2, 3, 4, 5)):
    m.draw_stage_intro(surf, st, font, (72, 156, 255), 450, 90 + i * 180)
out = _os.path.join(_OUT, "intro_icons.png")
pygame.image.save(surf, out)
print("saved", out)
print("fails:", fails)
sys.exit(1 if fails else 0)
