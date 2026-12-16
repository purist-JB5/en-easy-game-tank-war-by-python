# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

import glob, math, os, random, sys, threading, time
import pygame

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

path = [f for f in glob.glob(_os.path.join(_ROOT, "*.py"))
        if "pygame" in open(f, encoding="utf-8").read()][0]

import importlib.util
spec = importlib.util.spec_from_file_location("tankmod", path)
mod = importlib.util.module_from_spec(spec)
sys.modules["tankmod"] = mod
spec.loader.exec_module(mod)

# 本局强制 8 个敌人（正常最多 5 个），用来验证“名额 4 个 + 其余绕圈”
mod.stage_enemy_cap = lambda stage: 8

# 测试用临时榜单，绝不碰桌面真实数据
TEST_LB = os.path.join(os.environ.get("TEMP", _OUT), "tank_scores_circle_test.json")
with open(TEST_LB, "w", encoding="utf-8") as f:
    f.write("[]")
mod.LB_FILE = TEST_LB

# 玩家不挨打，才能跑满 30 秒观察绕圈
_orig_take_hit = mod.Player.take_hit


def _no_damage(self, invincible_flag=False):
    return False


mod.Player.take_hit = _no_damage

REC = []
_orig_behave = mod.Enemy.behave


def _patched(self, player, walls, others, intel, lights, frame, chase=True):
    nb = _orig_behave(self, player, walls, others, intel, lights, frame, chase=chase)
    REC.append((frame, id(self), self.state, self.gx, self.gy,
                player.gx, player.gy, chase))
    return nb


mod.Enemy.behave = _patched

STOP = threading.Event()
_shots = {}
_t0 = time.time()
_orig_flip = pygame.display.flip


def _flip():
    _orig_flip()
    if time.time() - _t0 >= 30 and "circle_game.png" not in _shots:
        p = os.path.join(_OUT, "circle_game.png")
        pygame.image.save(pygame.display.get_surface(), p)
        _shots["circle_game.png"] = p


pygame.display.flip = _flip


def post(type_, **kw):
    pygame.event.post(pygame.event.Event(type_, kw))


def driver():
    time.sleep(1.0)
    post(pygame.MOUSEBUTTONDOWN, pos=(610, 556), button=1)   # 开始
    time.sleep(0.4)
    post(pygame.MOUSEBUTTONDOWN, pos=(838, 304), button=1)   # 选大招
    time.sleep(3.4)
    dirs = [pygame.K_RIGHT, pygame.K_DOWN, pygame.K_LEFT, pygame.K_UP]
    rnd = random.Random(3)
    t_end = time.time() + 34
    while time.time() < t_end and not STOP.is_set():
        d = rnd.choice(dirs)
        post(pygame.KEYDOWN, key=d)
        post(pygame.KEYUP, key=d)
        post(pygame.KEYDOWN, key=pygame.K_SPACE)
        post(pygame.KEYUP, key=pygame.K_SPACE)
        time.sleep(0.35)
    post(pygame.QUIT)
    time.sleep(1.5)
    STOP.set()


threading.Thread(target=driver, daemon=True).start()

try:
    mod.main()
except SystemExit:
    pass
except Exception:
    import traceback
    traceback.print_exc()
    os._exit(1)

if not REC:
    print("没有记录到任何敌人")
    sys.exit(2)

frames = sorted({r[0] for r in REC})
by_frame = {}
for r in REC:
    by_frame.setdefault(r[0], []).append(r)

max_engage = 0
circle_frames = 0
for f, rows in by_frame.items():
    n = sum(1 for r in rows if r[2] == "engage")
    max_engage = max(max_engage, n)
    if any(r[2] == "circle" for r in rows):
        circle_frames += 1

per = {}
for r in REC:
    per.setdefault(r[1], []).append(r)

print(f"采样帧数 {len(frames)}，参战敌人 {len(per)} 个")
print(f"同时处于 engage 的最大数量 = {max_engage}（上限应为 {mod.MAX_CHASERS}）")
print(f"出现绕圈状态的帧数 = {circle_frames} / {len(frames)}")

circle_ok = 0
intrude = 0
circle_all = 0
for eid, rows in per.items():
    crows = [r for r in rows if r[2] == "circle"]
    if not crows:
        continue
    xs = [r[3] for r in crows]
    ys = [r[4] for r in crows]
    dists = [math.hypot(r[3] - r[5], r[4] - r[6]) for r in crows]
    span = (max(xs) - min(xs)) + (max(ys) - min(ys))
    bad = sum(1 for d in dists if d < mod.CIRCLE_INNER - 0.5)
    intrude += bad
    circle_all += len(dists)
    print(f"  敌人 {crows[0][3]},{crows[0][4]}：绕圈 {len(crows)} 帧，"
          f"离玩家 {min(dists):.1f}~{max(dists):.1f} 格，走过 {span} 格，入内圈 {bad} 帧")
    if span >= 5:
        circle_ok += 1

ratio = intrude / max(1, circle_all)
print(f"绕圈敌人进入近身圈（<{mod.CIRCLE_INNER} 格）的比例 = {ratio*100:.1f}%")

print("shots:", _shots)
ok = (max_engage <= mod.MAX_CHASERS and circle_ok >= 1 and ratio < 0.05)
sys.exit(0 if ok else 4)
