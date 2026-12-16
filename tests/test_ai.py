# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

import glob, importlib.util, math, os, sys, threading, time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame  # noqa: F401

path = [f for f in glob.glob(_os.path.join(_ROOT, "*.py"))
        if "pygame" in open(f, encoding="utf-8").read()][0]
spec = importlib.util.spec_from_file_location("tankmod", path)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

records = []
orig_behave = m.Enemy.behave
_t0 = time.time()
shots = []
_orig_flip = pygame.display.flip


def _flip():
    _orig_flip()
    if time.time() - _t0 >= 11.0 and not shots:
        p = os.path.join(_OUT, "ai_idle.png")
        pygame.image.save(pygame.display.get_surface(), p)
        shots.append(p)


pygame.display.flip = _flip


def spy(self, player, walls, others, intel, lights, frame, chase=True):
    nb = orig_behave(self, player, walls, others, intel, lights, frame, chase=chase)
    if frame % 5 == 0:
        records.append((frame, id(self), self.state, chase, intel.active,
                        math.hypot(self.gx - player.gx, self.gy - player.gy)))
    return nb


m.Enemy.behave = spy

_orig_init = m.Player.__init__


def tanky_init(self, gx, gy):
    _orig_init(self, gx, gy)
    self.hp = 999


m.Player.__init__ = tanky_init


def post(type_, **kw):
    pygame.event.post(pygame.event.Event(type_, **kw))


def driver():
    time.sleep(1.0)
    post(pygame.MOUSEBUTTONDOWN, pos=(610, 556), button=1)
    time.sleep(0.4)
    post(pygame.MOUSEBUTTONDOWN, pos=(838, 304), button=1)
    time.sleep(13.0)
    post(pygame.QUIT)
    time.sleep(3.0)
    print("TIMEOUT")
    os._exit(3)


threading.Thread(target=driver, daemon=True).start()
try:
    m.main()
except SystemExit:
    pass

frames = sorted({r[0] for r in records})
if not frames:
    print("FAIL 没有采到 AI 数据")
    sys.exit(4)
last = frames[-1]
byframe = {}
for r in records:
    if r[0] >= last - 600:
        byframe.setdefault(r[0], []).append(r)


def max_near(cells):
    return max(sum(1 for r in rs if r[5] <= cells) for rs in byframe.values())


def max_alert():
    return max(sum(1 for r in rs if r[2] in ("alert", "engage"))
               for rs in byframe.values())


def max_engage():
    return max(sum(1 for r in rs if r[2] == "engage")
               for rs in byframe.values())


print(f"帧 {frames[0]}..{last}，采样帧数 {len(byframe)}")
print(f"最多同时靠近 6/9/12 格 = {max_near(6)}/{max_near(9)}/{max_near(12)}")
print(f"最多同时处于 alert/engage = {max_alert()}，其中 engage = {max_engage()}")
print(f"雷达触发={any(r[4] for r in records)}，"
      f"追击采样={sum(1 for r in records if r[3])}")
print("shot:", shots)

fails = []
if max_near(12) < 1:
    fails.append("没有任何敌人靠近 12 格内")
if max_engage() < 1:
    fails.append("没有任何敌人进入瞄准态")
if max_engage() > m.MAX_CHASERS:
    fails.append(f"同时瞄准人数 {max_engage()} 超过名额上限 {m.MAX_CHASERS}")
print("RESULT:", "PASS 多敌会合围" if not fails else f"FAIL {fails}")
sys.exit(0 if not fails else 5)
