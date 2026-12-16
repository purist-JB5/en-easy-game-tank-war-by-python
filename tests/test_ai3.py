# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

"""模拟测试：验证“名额 4 个 + 每帧刷新 + 3 格宽光柱 + 绕圈”是否按设计工作。

指标：
1. 同时 enter 瞄准态（engage）的人数，永远不超过当帧名额上限；
2. 名额是否落在最近的有视线敌人身上（允许 2 格追赶余量）；
3. 没名额的敌人绕圈时是否保持在内圈之外；
4. 有没有人被卡在原地不动（超过 4 秒没换格、又不是正常站桩）。
"""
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

mod.stage_enemy_cap = lambda stage: 8          # 强制 8 敌
TEST_LB = os.path.join(os.environ.get("TEMP", _OUT), "tank_scores_ai3.json")
with open(TEST_LB, "w", encoding="utf-8") as f:
    f.write("[]")
mod.LB_FILE = TEST_LB
mod.Player.take_hit = lambda self, invincible_flag=False: False

REC = []
_orig_behave = mod.Enemy.behave


def _patched(self, player, walls, others, intel, lights, frame, chase=True):
    nb = _orig_behave(self, player, walls, others, intel, lights, frame, chase=chase)
    try:
        seen = self._see_player(player, walls)
    except Exception:
        seen = False
    open_dirs = sum(1 for d in ((1, 0), (-1, 0), (0, 1), (0, -1))
                    if (player.gx + d[0], player.gy + d[1]) not in walls)
    REC.append((frame, id(self), self.state, self.gx, self.gy,
                player.gx, player.gy, chase, seen, open_dirs,
                bool(self.wait_light), bool(self.parked),
                bool(self.path), self.target is not None))
    return nb


mod.Enemy.behave = _patched

SHOTS = [0]
_orig_bullet_init = mod.Bullet.__init__


def _bullet_init(self, *a, **kw):
    _orig_bullet_init(self, *a, **kw)
    if not getattr(self, "is_player", True):
        SHOTS[0] += 1


mod.Bullet.__init__ = _bullet_init

CANSHOOT = [0]
_orig_can_shoot = mod.Enemy._can_shoot


def _can_shoot(self, player, walls):
    ok = _orig_can_shoot(self, player, walls)
    if ok:
        CANSHOOT[0] += 1
    return ok


mod.Enemy._can_shoot = _can_shoot

_shots = {}
_t0 = time.time()
_orig_flip = pygame.display.flip


def _flip():
    _orig_flip()
    if time.time() - _t0 >= 32 and "ai3_game.png" not in _shots:
        p = os.path.join(_OUT, "ai3_game.png")
        pygame.image.save(pygame.display.get_surface(), p)
        _shots["ai3_game.png"] = p


pygame.display.flip = _flip


def post(type_, **kw):
    pygame.event.post(pygame.event.Event(type_, kw))


def driver():
    time.sleep(1.0)
    post(pygame.MOUSEBUTTONDOWN, pos=(610, 556), button=1)
    time.sleep(0.4)
    post(pygame.MOUSEBUTTONDOWN, pos=(838, 304), button=1)
    time.sleep(3.4)
    rnd = random.Random(7)
    end = time.time() + 36
    while time.time() < end:
        k = rnd.choice([pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT])
        post(pygame.KEYDOWN, key=k)
        post(pygame.KEYUP, key=k)
        post(pygame.KEYDOWN, key=pygame.K_SPACE)
        post(pygame.KEYUP, key=pygame.K_SPACE)
        time.sleep(0.45)
    post(pygame.QUIT)
    time.sleep(1.2)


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
    print("没有采样")
    sys.exit(2)

frames = sorted({r[0] for r in REC})
by_frame = {}
for r in REC:
    by_frame.setdefault(r[0], []).append(r)

max_engage = 0
over_cap = 0
chosen_bad = 0
chosen_frames = 0
for f, rows in by_frame.items():
    engage = sum(1 for r in rows if r[2] == "engage")
    max_engage = max(max_engage, engage)
    open_dirs = rows[0][9]
    cap = max(1, min(mod.MAX_CHASERS, open_dirs))
    if engage > cap:
        over_cap += 1
    vis = sorted((math.hypot(r[3] - r[5], r[4] - r[6]), r[1])
                 for r in rows if r[8])
    chosen = {r[1] for r in rows if r[7]}
    if vis and chosen:
        chosen_frames += 1
        cap_limit = min(cap, len(vis))
        worst_ok = vis[cap_limit - 1][0] + mod.CHASER_MARGIN
        dist_of = {eid: d for d, eid in vis}
        if any(dist_of.get(eid, 1e9) > worst_ok for eid in chosen):
            chosen_bad += 1

per = {}
for r in REC:
    per.setdefault(r[1], []).append(r)

circle_all = 0
intrude = 0
max_still = 0
worst = []
for eid, rows in per.items():
    rows = sorted(rows, key=lambda r: r[0])
    cx = cy = None
    still = 0
    run_rows = []
    for r in rows:
        if (r[3], r[4]) != (cx, cy):
            cx, cy = r[3], r[4]
            still = 0
            run_rows = []
        else:
            still += 1
            run_rows.append(r)
            if r[2] != "engage" and still > max_still:
                max_still = still
                worst = list(run_rows)
        if r[2] == "circle":
            circle_all += 1
            if math.hypot(r[3] - r[5], r[4] - r[6]) < mod.CIRCLE_INNER - 0.5:
                intrude += 1

ratio = intrude / max(1, circle_all)
bad_chosen = chosen_bad / max(1, chosen_frames)

print(f"采样帧 {len(frames)}，敌人 {len(per)} 个")
eng_frames = sum(1 for rows in by_frame.values()
                 if any(r[2] == "engage" for r in rows))
print(f"有人在瞄准的帧 = {eng_frames}/{len(frames)} "
      f"（{eng_frames/max(1,len(frames))*100:.0f}%）")
print(f"敌方开火次数 = {SHOTS[0]}，_can_shoot 为真的采样 = {CANSHOOT[0]}")
print(f"同时 engage 最大 = {max_engage}（当帧上限 <= {mod.MAX_CHASERS}，超限帧 {over_cap}）")
print(f"名额落点异常帧 = {chosen_bad}/{chosen_frames}（允许 2 格余量）")
print(f"绕圈进内圈比例 = {ratio*100:.1f}%（上限目标 <5%）")
print(f"非站桩最长原地不动 = {max_still} 帧（>240 视为卡死）")
if max_still > 240 and worst:
    w = worst
    print("  卡死诊断：位置 (%d,%d)，状态=%s，帧 %d..%d"
          % (w[0][3], w[0][4], {r[2] for r in w}, w[0][0], w[-1][0]))
    print("  等待红绿灯帧数 = %d，站桩(parked)=%d，有路径=%d，有目标=%d"
          % (sum(1 for r in w if r[10]), sum(1 for r in w if r[11]),
             sum(1 for r in w if r[12]), sum(1 for r in w if r[13])))
    print("  离玩家距离 = %.1f，chase 帧 = %d，seen 帧 = %d"
          % (math.hypot(w[0][3] - w[0][5], w[0][4] - w[0][6]),
             sum(1 for r in w if r[7]), sum(1 for r in w if r[8])))
print("shots:", _shots)

ok = (over_cap == 0 and bad_chosen <= chosen_frames * 0.15
      and ratio < 0.05 and max_still < 240)
print("RESULT:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 4)
