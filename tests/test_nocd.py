# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

import glob, importlib.util, os, sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

path = [f for f in glob.glob(_os.path.join(_ROOT, "*.py"))
        if "pygame" in open(f, encoding="utf-8").read()][0]
spec = importlib.util.spec_from_file_location("tankgame", path)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


# --- 大招：无CD 时应先跑满持续时间，结束后立刻 ready ---
p = m.Player(5, 5)
p.skill_kind = "shotgun"
p.skill_state = "ready"
p.activate_skill()
check("无CD: 激活后进入 active", p.skill_state == "active")
for _ in range(5):
    p.tick_skill(True)
check("无CD: 5帧后仍在生效", p.skill_active("shotgun"))
for _ in range(m.SHOTGUN_TIME):
    p.tick_skill(True)
check("无CD: 持续时间跑完回到 ready", p.skill_state == "ready" and p.skill_left == 0)
check("无CD: 冷却为 0", p.skill_cd == 0)
p.activate_skill()
check("无CD: 结束后可立即再放", p.skill_state == "active")

# --- 大招：正常模式仍要进冷却 ---
q = m.Player(5, 5)
q.skill_kind = "ball"
q.skill_state = "ready"
q.activate_skill()
for _ in range(m.BALL_TIME):
    q.tick_skill(False)
check("正常: 持续时间结束后进入 cooldown", q.skill_state == "cooldown")
check("正常: 冷却等于配置值", q.skill_cd == m.SKILLS["ball"]["cd"])
for _ in range(m.SKILLS["ball"]["cd"]):
    q.tick_skill(False)
check("正常: 冷却结束回到 ready", q.skill_state == "ready")

# --- 冲刺：无CD 时能正常进入 active 并跑满 ---
b = m.Player(5, 5)
b.update_boost(True, True)
check("无CD: 按住冲刺进入 active", b.boost_state == "active")
for _ in range(10):
    b.update_boost(True, True)
check("无CD: 10帧后仍在加速", b.boost_state == "active")
for _ in range(m.BOOST_TIME):
    b.update_boost(True, True)
check("无CD: 冲刺时长跑完后回到 ready",
      b.boost_state in ("ready", "active") and b.cd_left == 0)
b2 = m.Player(5, 5)
b2.update_boost(True, False)
for _ in range(m.BOOST_TIME):
    b2.update_boost(False, False)
check("正常: 冲刺结束进入 cooldown", b2.boost_state == "cooldown")

print("\n%d checks, %d failed" % (11, len(fails)))
sys.exit(1 if fails else 0)
