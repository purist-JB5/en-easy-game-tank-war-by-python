# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

"""渲染老虎机提示的各帧，拼成一张图看效果。"""
import importlib.util
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame
pygame.init()

path = os.environ.get("TANK_FILE", _os.path.join(_ROOT, "坦克大战.py"))
spec = importlib.util.spec_from_file_location("tankgame", path)
m = importlib.util.module_from_spec(spec)
sys.modules["tankgame"] = m
spec.loader.exec_module(m)

# 固定抽签结果：草丛 / 泥沼 / 炸药桶
m.PLACE_PICK = None
orig_build = m.build_world
for _ in range(60):
    m.build_world(4)
    if len(m.STAGE_PICKS.get(4, [])) == 3:
        break
print("picks:", m.STAGE_PICKS[4])

frames = [0, 12, 24, 36, 48, 70]
W, H = 480, 220
sheet = pygame.Surface((W, H * len(frames)))
for i, e in enumerate(frames):
    tile = pygame.Surface((W, H))
    tile.fill((255, 255, 255))
    m.draw_stage_intro(tile, 4, m.load_font(16), m.COLOR_PLAYER_BULLET, W // 2, H // 2, 255, e)
    sheet.blit(tile, (0, i * H))
out = _os.path.join(_OUT, "slot_frames.png")
pygame.image.save(sheet, out)
print("saved", out, sheet.get_size())
