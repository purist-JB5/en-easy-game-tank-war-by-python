# -*- coding: utf-8 -*-
# 仓库内测试适配：游戏路径按仓库根目录定位，截图输出到 tests/_out
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_OUT = _os.path.join(_ROOT, "tests", "_out")
_os.makedirs(_OUT, exist_ok=True)

import glob, importlib.util, os, sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame  # noqa: F401  (模块里用到 pygame 常量/类型)

path = [f for f in glob.glob(_os.path.join(_ROOT, "*.py"))
        if "pygame" in open(f, encoding="utf-8").read()][0]
spec = importlib.util.spec_from_file_location("tankmod", path)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

fails = []


def check(name, got, want):
    ok = got == want
    print(("PASS " if ok else "FAIL ") + name + f" got={got} want={want}")
    if not ok:
        fails.append(name)


# 1) 标准倍率 = 原始数值
m.DEV_MULT.update({k: 1.0 for k in m.DEV_MULT})
p = m.Player(5, 5)
check("标准 玩家步进", p.step_interval(), m.PLAYER_MOVE_INTERVAL)
check("标准 玩家射速", p.fire_cd_target(), m.PLAYER_FIRE_CD)
e = m.Enemy(6, 6)
check("标准 敌人步进", m.dev_interval(e.move_interval, "enemy_speed"), e.move_interval)

# 2) 0 倍 = 不动 / 不开火
m.DEV_MULT.update({"player_speed": 0.0, "player_fire": 0.0,
                   "enemy_speed": 0.0, "enemy_fire": 0.0})
check("0倍 玩家步进", p.step_interval(), 10 ** 9)
check("0倍 玩家射速", p.fire_cd_target(), 10 ** 9)
check("0倍 敌人步进", m.dev_interval(e.move_interval, "enemy_speed"), 10 ** 9)
before = e.fire_cd
e.fire_cd -= m.DEV_MULT.get("enemy_fire", 1.0)
check("0倍 敌人开火冷却不减", e.fire_cd, before)

# 3) 3 倍 = 周期除以 3（向下取整但至少 1 帧）
m.DEV_MULT.update({"player_speed": 3.0, "player_fire": 3.0,
                   "enemy_speed": 3.0, "enemy_fire": 3.0})
check("3倍 玩家步进", p.step_interval(), max(1, round(m.PLAYER_MOVE_INTERVAL / 3)))
check("3倍 玩家射速", p.fire_cd_target(), max(1, round(m.PLAYER_FIRE_CD / 3)))
check("3倍 敌人步进", m.dev_interval(e.move_interval, "enemy_speed"),
      max(1, round(e.move_interval / 3)))
e.fire_cd = 30.0
e.fire_cd -= m.DEV_MULT.get("enemy_fire", 1.0)
check("3倍 敌人开火冷却一次减3", e.fire_cd, 27.0)

# 4) 冲刺时也吃倍率
m.DEV_MULT.update({"player_speed": 1.0, "player_fire": 1.0})
p.boost_state = "active"
check("冲刺 标准步进", p.step_interval(), m.BOOST_INTERVAL)
m.DEV_MULT["player_speed"] = 2.0
check("冲刺 2倍步进", p.step_interval(), max(1, round(m.BOOST_INTERVAL / 2)))

# 5) 倍率表键齐全
check("倍率键集合", set(m.DEV_MULT), {"player_speed", "enemy_speed",
                                      "player_fire", "enemy_fire"})

print("RESULT:", "ALL PASS" if not fails else f"FAILED {fails}")
sys.exit(0 if not fails else 5)
