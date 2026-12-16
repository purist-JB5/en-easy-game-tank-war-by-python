import random
import math
import os
import json
import datetime
import heapq
import pygame

# ===================== 基础常量 =====================
# 游戏区域尺寸（玩法逻辑100%保留不变）
GAME_W, GAME_H = 960, 720
POINT = 16
GRID_W, GRID_H = GAME_W // POINT, GAME_H // POINT

# 总窗口尺寸 + 游戏区偏移（左侧固定侧边栏，不遮挡游戏视野）
SCREEN_W, SCREEN_H = 1220, 760
GAME_OFFSET_X = 240
GAME_OFFSET_Y = 20

FPS = 60
BULLET_SPEED = 7
ENEMY_BULLET_SPEED = 9
PLAYER_FIRE_CD = 15
KILL_SCORE = 1
STAGE1_THRESHOLD = 25
STAGE2_THRESHOLD = 45
STAGE3_THRESHOLD = 70
COUNTDOWN_FRAMES = 3 * FPS
HINT_FRAMES = 120     # 开场提示停留帧数（2 秒）
HINT_FADE = 30        # 提示淡出帧数（0.5 秒）

STAGE_NEW_ICONS = {
    1: ["brick"],
    2: ["steel"],
    3: ["spring"],
}
SPECIAL_KINDS = ("grass", "mud", "water", "spike", "mine", "barrel")
STAGE_PICKS = {}
STAGE_ICON_SIZE = 48
_STAGE_ICON_CACHE = {}


def stage_icon(name):
    """把地图元素的迷你贴图缩成提示用图标（带缓存）。"""
    surf = _STAGE_ICON_CACHE.get(name)
    if surf is not None:
        return surf
    if name == "spring":
        base = pygame.Surface((48, 48), pygame.SRCALPHA)
        draw_spring(base, 0, 0, UP, False, 3)
        surf = pygame.transform.smoothscale(base, (STAGE_ICON_SIZE, STAGE_ICON_SIZE))
    else:
        base = pygame.Surface((POINT, POINT), pygame.SRCALPHA)
        if name == "brick":
            pygame.draw.rect(base, COLOR_WALL, (0, 0, POINT, POINT), border_radius=2)
            pygame.draw.rect(base, COLOR_WALL_EDGE, (0, 0, POINT, POINT), 1, border_radius=2)
            pygame.draw.rect(base, COLOR_WALL_HI, (2, 2, POINT - 4, 3))
        elif name == "steel":
            draw_steel(base, 0, 0)
        elif name == "grass":
            draw_grass(base, 0, 0)
            draw_grass_top(base, 0, 0)
        elif name == "mud":
            draw_mud(base, 0, 0)
        elif name == "water":
            draw_water(base, 0, 0)
        elif name == "spike":
            draw_spike(base, 0, 0, True)
        elif name == "mine":
            draw_mine(base, 0, 0, None, 0)
        elif name == "barrel":
            base = pygame.Surface((3 * POINT, 3 * POINT), pygame.SRCALPHA)
            draw_barrel(base, 0, 0, False, 0)
        surf = pygame.transform.smoothscale(base, (STAGE_ICON_SIZE, STAGE_ICON_SIZE))
    _STAGE_ICON_CACHE[name] = surf
    return surf


_INTRO_FONTS = {}


def _intro_fonts():
    fs = _INTRO_FONTS.get("v")
    if fs is None:
        fs = (load_font(21), load_font(44))
        _INTRO_FONTS["v"] = fs
    return fs


def stage_new_icons(stage):
    """本关开场要提示的新元素：1~3 关固定，第 4 关起为随机抽中的 3 种。"""
    if stage in STAGE_NEW_ICONS:
        return STAGE_NEW_ICONS[stage]
    return STAGE_PICKS.get(stage, [])


def hint_frames_for(stage):
    return 190 if len(stage_new_icons(stage)) > 1 else HINT_FRAMES


def draw_stage_intro(screen, stage, font, color, cx, cy, alpha=255, elapsed=0):
    """开场提示：小字“本关新增”+ 蓝色粗体“特殊地形”+ 一排浅蓝底圆角图标卡片。
    图标像老虎机一样滚动，然后自左向右依次停下（elapsed 为提示已播放的帧数）。"""
    icons = stage_new_icons(stage)
    alpha = max(0, min(255, int(alpha)))
    small_f, big_f = _intro_fonts()
    if not icons:
        row = big_f.render("本关无新增特殊地形", True, CANDY_INK)
        if alpha < 255:
            row.set_alpha(alpha)
        screen.blit(row, row.get_rect(center=(cx, cy)))
        return
    icon_size = STAGE_ICON_SIZE
    card = icon_size + 12
    gap = 14
    n = len(icons)
    total = n * card + (n - 1) * gap
    small_h = small_f.get_height()
    big_h = big_f.get_height()
    y1 = 12 + small_h // 2
    y2 = 12 + small_h + 4 + big_h // 2
    top = 12 + small_h + 4 + big_h + 14
    layer_w = max(total, 300)
    layer = pygame.Surface((layer_w, top + card), pygame.SRCALPHA)
    t1 = small_f.render("本关新增", True, CANDY_INK_SUB)
    layer.blit(t1, t1.get_rect(center=(layer_w // 2, y1)))
    t2 = big_f.render("特殊地形", True, CANDY_BLUE)
    layer.blit(t2, t2.get_rect(center=(layer_w // 2, y2)))
    pool = ["brick", "steel", "spring"] + list(SPECIAL_KINDS)
    x = (layer_w - total) // 2
    for i, name in enumerate(icons):
        rect = pygame.Rect(x, top, card, card)
        stop = 38 + i * 18
        spinning = n > 1 and elapsed < stop
        if spinning:
            show = pool[((elapsed // 5) + i * 4) % len(pool)]
            dy = -3 if (elapsed // 5) % 2 else 3
        else:
            show = name
            dy = 0
        pygame.draw.rect(layer, (244, 248, 255), rect, border_radius=14)
        just_stopped = n > 1 and 0 <= elapsed - stop < 6
        edge = (255, 206, 96) if just_stopped else (190, 212, 246)
        pygame.draw.rect(layer, edge, rect, 3 if just_stopped else 2, border_radius=14)
        icon_s = stage_icon(show)
        if n > 1 and 0 <= elapsed - stop < 8:
            k = 1.0 + 0.14 * (1 - (elapsed - stop) / 8.0)
            icon_s = pygame.transform.smoothscale(
                icon_s, (int(icon_size * k), int(icon_size * k)))
            layer.blit(icon_s, icon_s.get_rect(center=(x + card // 2, top + card // 2)))
        else:
            layer.blit(icon_s, (x + 6, top + 6 + dy))
        x += card + gap
    if alpha < 255:
        layer.set_alpha(alpha)
    screen.blit(layer, (cx - layer_w // 2, cy - (top + card) // 2))
GRACE_FRAMES = 3 * FPS
LB_TOP = 10
LB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tank_scores.json")
ENEMY_FIRE_MIN, ENEMY_FIRE_MAX = 60, 105
ENEMY_FIRE_RANGE = (ENEMY_FIRE_MIN, ENEMY_FIRE_MAX)
ALERT_R = 250
SCOUT_R = 400
SCOUT_HALF = 90  # 视野半角：±90°，即正前方整个半平面
FIRE_HALF = 50
DESIRED_FIRE_DIST = 145
FIRE_DIST_TOL = 45
PARK_HYST = 20
RING_RADIUS = DESIRED_FIRE_DIST
RING_CELLS = round(RING_RADIUS / POINT)
MIN_RING_DEG = 55
RING_SWEEP_DEG = 30
ALLY_REPEL = 3
PATROL_SPREAD = 7
PATROL_RANGE = 10
AIM_MARGIN = 14
ENEMY_REACTION = 14
ENEMY_FAST_MOVE_STAGE = 4
ENEMY_MOVE_CUR = 4
SAFE_R = 160
WALL_GROUPS_BY_STAGE = {1: 12, 2: 14, 3: 15, 4: 16}
ASTAR_MIN_REFRESH = 26
FAIL_LIMIT = 4
ASTAR_MOVE_INTERVAL = 4
STUCK_LIMIT = 10
PATH_HOLD = 12
MOVE_COMMIT = 22
ENGAGE_ROUTE_TICK = 15
PLAYER_MOVE_INTERVAL = 3
BOOST_INTERVAL = 2
BOOST_TIME = 90
BOOST_CD = 150
MAX_HP = 3
MAX_POWERUPS = 3
POWERUP_SPAWN_CD = 420
DROP_CHANCE = 0.22
RAPID_TIME = 300
RAPID_FIRE_CD = 6
DOUBLE_TIME = 300
FAKE_HP_TIME = 480
SHOTGUN_TIME = 300
SHOTGUN_CD = 900
BALL_TIME = 300
BALL_CD = 900
INVULN_TIME = 300
INVULN_CD = 900
LASER_TIME = 300
LASER_CD = 900
SLOW_TIME = 300
SLOW_CD = 1200
HOMING_TIME = 300
HOMING_CD = 1080
BALL_BOUNCE = 5
BALL_RADIUS = 9
SPREAD_DEG = 18
BEAMS = []
ENEMY_BULLET_SLOW = 1.0
HOMING_TARGETS = []
SKILL_RESELECT_EVERY = 4   # 每隔几关重新选一次大招（第 3 关起）


def skill_reselect_stage(stage):
    return stage >= 3 and (stage - 3) % SKILL_RESELECT_EVERY == 0
SKILLS = {
    "shotgun": {"name": "霰弹", "time": SHOTGUN_TIME, "cd": SHOTGUN_CD, "desc": "开启后每发扇出 5 颗"},
    "ball": {"name": "弹跳球", "time": BALL_TIME, "cd": BALL_CD, "desc": "每发一颗大球，反弹 5 次"},
    "invuln": {"name": "无敌帧", "time": INVULN_TIME, "cd": INVULN_CD, "desc": "免疫伤害，并能撞伤敌人"},
    "laser": {"name": "激光炮", "time": LASER_TIME, "cd": LASER_CD, "desc": "穿透敌人和砖墙的激光"},
    "slow": {"name": "时缓", "time": SLOW_TIME, "cd": SLOW_CD, "desc": "敌人变慢，我方变快"},
    "homing": {"name": "追踪弹", "time": HOMING_TIME, "cd": HOMING_CD, "desc": "发射追踪最近敌人的导弹"},
}
STEEL_RATIO = 0.35
SPRING_RATIO = 0.25
PORTAL_PAIRS = 2
PORTAL_CD = 5 * FPS  # 传送门冷却 5 秒
SPRING_PUSH = 1
PORTAL_COLORS = [(80, 220, 255), (255, 120, 200)]
LIGHT_SWITCH_CD = 20
LIGHT_TEMP_TTL = 60
LIGHT_MAX_WAIT = 90
# 渐进节奏表：每关的敌人上限、开局敌人、开局补人延迟、补充间隔、开火间隔、
# 通关累计分数、特殊地形种类数、伤害地形种类上限、炸药桶空投间隔（帧）
STAGE_TUNING = {
    1:  dict(enemies=3, start=3, first_delay=0,   respawn=135, fire=(58, 92),  picks=0, max_hazard=0, barrel_drop=720, threshold=25),
    2:  dict(enemies=4, start=3, first_delay=0,   respawn=125, fire=(54, 88),  picks=0, max_hazard=0, barrel_drop=720, threshold=45),
    3:  dict(enemies=4, start=4, first_delay=0,   respawn=112, fire=(50, 82),  picks=0, max_hazard=0, barrel_drop=720, threshold=70),
    4:  dict(enemies=5, start=5, first_delay=0,   respawn=108, fire=(46, 78),  picks=3, max_hazard=1, barrel_drop=720, threshold=95),
    5:  dict(enemies=6, start=5, first_delay=0,   respawn=100, fire=(43, 74),  picks=3, max_hazard=3, barrel_drop=720, threshold=125),
    6:  dict(enemies=6, start=6, first_delay=0,   respawn=98,  fire=(40, 70),  picks=3, max_hazard=3, barrel_drop=600, threshold=155),
    7:  dict(enemies=7, start=6, first_delay=0,   respawn=92,  fire=(40, 70),  picks=4, max_hazard=3, barrel_drop=600, threshold=190),
    8:  dict(enemies=7, start=7, first_delay=0,   respawn=88,  fire=(36, 66),  picks=4, max_hazard=3, barrel_drop=600, threshold=225),
    9:  dict(enemies=8, start=7, first_delay=0,   respawn=84,  fire=(36, 66),  picks=4, max_hazard=3, barrel_drop=480, threshold=265),
    10: dict(enemies=8, start=8, first_delay=0,   respawn=80,  fire=(32, 62),  picks=4, max_hazard=3, barrel_drop=480, threshold=305),
}


def stage_tuning(stage):
    """第 11 关起：8 敌、1.8 秒补人、开火 50~95、4 种地形、每关 +40 分。"""
    t = STAGE_TUNING.get(stage)
    if t is not None:
        return t
    return dict(enemies=8, start=8, first_delay=0, respawn=76, fire=(32, 62),
                picks=4, max_hazard=3, barrel_drop=480,
                threshold=305 + (stage - 10) * 40)


def stage_enemy_cap(stage):
    return stage_tuning(stage)["enemies"]


def stage_passed_score(stage):
    """进入 stage 关时的默认分数：上一关通关分数（第1关为0）。"""
    return stage_clear_threshold(stage - 1) if stage > 1 else 0


def stage_clear_threshold(stage):
    return stage_tuning(stage)["threshold"]
RESPAWN_COOLDOWN = 150
SAFE_SPAWN_DIST = 8 * POINT
INFO_VALID_FRAME = 900
INFO_REFRESH_CD = 30
LEAD_FRAMES = 90        # 拦截提前量：按玩家速度外推 1.5 秒后的位置
LEAD_MAX_CELLS = 8      # 提前量最多外推 8 格，避免跨图乱冲
MAX_CHASERS = 4         # 同时“锁定瞄准玩家”的名额上限：玩家上下左右各一个，再多就会互相堵死
CHASER_MARGIN = 2       # 名额每帧刷新：新人要比在职的近 2 格以上才顶替（防止名额横跳）
CHASER_PROTECT = 20     # 刚拿到名额的暗保帧数，这期间不会被别人抢走
RING_STABLE = 90        # 环点选中后至少保持 1.5 秒，减少“一直调整绕路”的观感
CIRCLE_INNER = 8        # 近身隔离带：没名额的敌人不进入离玩家 8 格以内
CIRCLE_MAX_OUTER = 14   # 绕圈航道的外边界：再远就出了 360° 警戒圈（约 13 格），会失去目标
CIRCLE_MIN_OUTER = 10   # 地形挤的时候，尽量别比这个更近
CIRCLE_POINTS = 20      # 环上采样点数（按周长取，段长 5~7 格）
AUDIO_R = 24 * POINT    # 雷达/听觉半径：24 格
AUDIO_DELAY = 45        # 玩家静止 0.75 秒后开始暴露动静
AUDIO_INTERVAL = 30     # 之后每隔 0.5 秒给附近敌人一次线索
MAX_ENEMY_LIMIT = 20  # 敌人数量硬上限，保证稳定60帧

# 调试面板滑块：速度倍率 / 射速倍率（1.00 = 标准，0 = 停住/不开火，最大 3 倍）
SLIDER_MAX = 3.0
SLIDER_STEP = 0.05
SLIDER_KEYS = (
    ("player_speed", "我方速度"),
    ("enemy_speed", "敌人速度"),
    ("player_fire", "我方射速"),
    ("enemy_fire", "敌人射速"),
)
DEV_MULT = {key: 1.0 for key, _ in SLIDER_KEYS}


def dev_interval(base_frames, key):
    """把“每 N 帧动一次”按倍率换算；倍率 0 表示完全不动。"""
    m = DEV_MULT.get(key, 1.0)
    if m <= 0:
        return 10 ** 9
    return max(1, int(round(base_frames / m)))


def dev_cd(base_frames, key):
    """把“冷却 N 帧”按倍率换算；倍率 0 表示永不冷却完（即不开火）。"""
    m = DEV_MULT.get(key, 1.0)
    if m <= 0:
        return 10 ** 9
    return max(1, int(round(base_frames / m)))

UP, RIGHT, DOWN, LEFT = (0, -1), (1, 0), (0, 1), (-1, 0)
DIRS = [UP, RIGHT, DOWN, LEFT]
DIR_ROT = {UP: 0, RIGHT: 1, DOWN: 2, LEFT: 3}
BASE_SHAPE = [(0, -1), (-1, 0), (0, 0), (1, 0), (-1, 1), (0, 1), (1, 1)]
BASE_BODY = [(0, -1), (-1, 0), (0, 0), (1, 0), (-1, 1), (0, 1), (1, 1)]
TETRO = [
    [(0, 0), (1, 0), (2, 0), (3, 0)],
    [(0, 0), (1, 0), (0, 1), (1, 1)],
    [(1, 0), (0, 1), (1, 1), (2, 1)],
    [(2, 0), (0, 1), (1, 1), (2, 1)],
    [(0, 0), (0, 1), (1, 1), (2, 1)],
    [(1, 0), (2, 0), (0, 1), (1, 1)],
    [(0, 0), (1, 0), (1, 1), (2, 1)],
]
COLOR_PLAYER = (46, 134, 255)
COLOR_ENEMY = (232, 84, 62)
COLOR_PLAYER_BULLET = (60, 170, 255)
COLOR_ENEMY_BULLET = (246, 126, 54)
COLOR_WALL = (246, 178, 170)
COLOR_WALL_EDGE = (206, 118, 112)
COLOR_WALL_HI = (255, 228, 220)
COLOR_HP = (72, 199, 116)
COLOR_HP_LOST = (208, 204, 214)
COLOR_PU_HEAL = (52, 200, 120)
COLOR_PU_SHIELD = (86, 160, 255)
COLOR_PU_RAPID = (255, 172, 44)
COLOR_PU_DOUBLE = (176, 124, 250)
COLOR_FAKE_HP = (86, 200, 255)
COLOR_STEEL = (104, 116, 148)
COLOR_STEEL_EDGE = (52, 60, 92)
COLOR_STEEL_HI = (150, 164, 196)
COLOR_SPRING = (226, 160, 36)
COLOR_SPRING_EDGE = (152, 92, 52)
COLOR_SPRING_HI = (224, 158, 104)
BG = (252, 246, 236)

# 背景主题（从第 1 关起每关轮换，12 套循环；底色 + 同色系小图案）
BOARD_THEMES = [
    dict(name="奶油", base=(250, 242, 230), rim_l=(255, 253, 247), rim_d=(212, 196, 170), pattern="dot"),
    dict(name="薄荷", base=(232, 244, 231), rim_l=(252, 255, 251), rim_d=(176, 204, 172), pattern="leaf"),
    dict(name="冰蓝", base=(228, 238, 250), rim_l=(248, 252, 255), rim_d=(168, 190, 220), pattern="snow"),
    dict(name="樱花", base=(252, 238, 244), rim_l=(255, 248, 251), rim_d=(214, 176, 192), pattern="petal"),
    dict(name="暖橙", base=(252, 238, 220), rim_l=(255, 250, 242), rim_d=(212, 178, 134), pattern="star"),
    dict(name="淡紫", base=(240, 234, 252), rim_l=(252, 249, 255), rim_d=(186, 172, 214), pattern="sparkle"),
    dict(name="海盐", base=(232, 246, 248), rim_l=(249, 255, 255), rim_d=(176, 204, 212), pattern="bubble"),
    dict(name="柠檬", base=(250, 248, 224), rim_l=(255, 255, 246), rim_d=(206, 200, 150), pattern="diamond"),
    dict(name="苔绿", base=(236, 246, 226), rim_l=(252, 255, 246), rim_d=(188, 206, 166), pattern="plus"),
    dict(name="暮粉", base=(250, 236, 238), rim_l=(255, 248, 249), rim_d=(208, 178, 182), pattern="cloud"),
    dict(name="天青", base=(230, 242, 246), rim_l=(249, 254, 255), rim_d=(172, 198, 208), pattern="flower"),
    dict(name="灰蓝", base=(236, 240, 248), rim_l=(252, 254, 255), rim_d=(178, 188, 210), pattern="heart"),
]


def board_theme_for(stage):
    if stage is not None and stage >= 1:
        return BOARD_THEMES[(stage - 1) % len(BOARD_THEMES)]
    return BOARD_THEMES[0]


def _shade_col(col, f):
    return tuple(max(0, min(255, int(round(v * f)))) for v in col)


def _star_points(cx, cy, r1, r2, n=5, rot=-1.57079632679):
    import math
    pts = []
    for i in range(n * 2):
        r = r1 if i % 2 == 0 else r2
        a = rot + math.pi * i / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def _bg_pattern(surf, t, stage):
    import math
    import random
    base = t["base"]
    kind = t["pattern"]
    light = _shade_col(base, 1.13)
    dark = _shade_col(base, 0.855)
    rnd = random.Random(stage * 17 + 3 if stage else 3)
    count = {"dot": 95, "leaf": 85, "snow": 75, "petal": 90, "star": 80, "sparkle": 80,
             "bubble": 80, "diamond": 85, "plus": 80, "cloud": 75, "flower": 75, "heart": 80}[kind]
    for _ in range(count):
        cx, cy = rnd.uniform(8, GAME_W - 8), rnd.uniform(8, GAME_H - 8)
        col = light if rnd.random() < 0.45 else dark
        if kind == "dot":
            r = rnd.uniform(3.0, 5.5)
            pygame.draw.circle(surf, col, (int(cx), int(cy)), int(round(r)))
        elif kind == "leaf":
            L, Wd = rnd.uniform(11, 18), rnd.uniform(5, 7)
            ang = rnd.uniform(0, math.pi)
            ca, sa = math.cos(ang), math.sin(ang)
            pts = []
            for deg in range(0, 361, 30):
                tr = math.radians(deg)
                x, y = L * math.cos(tr), Wd * math.sin(tr)
                pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
            pygame.draw.polygon(surf, col, pts)
        elif kind == "snow":
            r = rnd.uniform(5, 8)
            ang = rnd.uniform(0, math.pi / 3)
            for i in range(3):
                a = ang + i * math.pi / 3
                dx, dy = math.cos(a) * r, math.sin(a) * r
                pygame.draw.line(surf, col, (cx - dx, cy - dy), (cx + dx, cy + dy), 2)
        elif kind == "petal":
            r = rnd.uniform(5, 8)
            ang = rnd.uniform(0, 2 * math.pi)
            ca, sa = math.cos(ang), math.sin(ang)
            pts = []
            for deg in (0, 60, 120, 180, 240, 300):
                tr = math.radians(deg)
                x, y = r * 1.3 * math.cos(tr), r * 0.75 * math.sin(tr)
                pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
            pygame.draw.polygon(surf, col, pts)
        elif kind == "star":
            r = rnd.uniform(6, 9)
            pygame.draw.polygon(surf, col, _star_points(cx, cy, r, r * 0.45, rot=rnd.uniform(0, 2 * math.pi)))
        elif kind == "sparkle":
            r = rnd.uniform(5, 8)
            pts = [(cx, cy - r), (cx + r * 0.3, cy - r * 0.3), (cx + r, cy),
                   (cx + r * 0.3, cy + r * 0.3), (cx, cy + r), (cx - r * 0.3, cy + r * 0.3),
                   (cx - r, cy), (cx - r * 0.3, cy - r * 0.3)]
            pygame.draw.polygon(surf, col, pts)
        elif kind == "bubble":
            r = rnd.uniform(4, 7.5)
            pygame.draw.circle(surf, col, (int(cx), int(cy)), int(round(r)), 2)
        elif kind == "diamond":
            r = rnd.uniform(5, 8)
            pts = [(cx, cy - r), (cx + r * 0.75, cy), (cx, cy + r), (cx - r * 0.75, cy)]
            pygame.draw.polygon(surf, col, pts)
        elif kind == "plus":
            r = rnd.uniform(4, 6.5)
            t2 = r * 0.36
            pts = [(cx - t2, cy - r), (cx + t2, cy - r), (cx + t2, cy - t2), (cx + r, cy - t2),
                   (cx + r, cy + t2), (cx + t2, cy + t2), (cx + t2, cy + r), (cx - t2, cy + r),
                   (cx - t2, cy + t2), (cx - r, cy + t2), (cx - r, cy - t2), (cx - t2, cy - t2)]
            pygame.draw.polygon(surf, col, pts)
        elif kind == "cloud":
            r = rnd.uniform(4, 6)
            for ox, oy, k in ((-r * 0.9, 0, 0.9), (0, -r * 0.35, 1.15), (r * 0.9, 0, 0.9)):
                pygame.draw.circle(surf, col, (int(cx + ox), int(cy + oy)), int(round(r * k)))
        elif kind == "flower":
            r = rnd.uniform(4.2, 6.2)
            ang = rnd.uniform(0, 2 * math.pi)
            for i in range(5):
                a = ang + 2 * math.pi * i / 5
                px, py = cx + math.cos(a) * r * 1.05, cy + math.sin(a) * r * 1.05
                pygame.draw.circle(surf, col, (int(px), int(py)), int(round(r * 0.55)))
            pygame.draw.circle(surf, light if col == dark else dark, (int(cx), int(cy)), int(round(r * 0.45)))
        elif kind == "heart":
            r = rnd.uniform(4, 6)
            ang = rnd.uniform(0, 2 * math.pi)
            ca, sa = math.cos(ang), math.sin(ang)
            for ox, oy, k in ((-r * 0.5, -r * 0.4, 0.55), (r * 0.5, -r * 0.4, 0.55)):
                pygame.draw.circle(surf, col, (int(cx + ox * ca - oy * sa), int(cy + ox * sa + oy * ca)), int(round(r * k)))
            pts = [(cx - r * 1.0, cy - r * 0.05), (cx + r * 1.0, cy - r * 0.05), (cx, cy + r * 1.15)]
            pts = [(cx + (px - cx) * ca - (py - cy) * sa, cy + (px - cx) * sa + (py - cy) * ca) for px, py in pts]
            pygame.draw.polygon(surf, col, pts)


def draw_board_bg(surf, stage):
    """背景：主题底色 + 低对比小图案散落 + 板边内嵌厚度（无格线、无棋盘）。"""
    t = board_theme_for(stage)
    surf.fill(t["base"])
    _bg_pattern(surf, t, stage)
    r = 5
    pygame.draw.rect(surf, t["rim_l"], (0, 0, GAME_W, r))
    pygame.draw.rect(surf, t["rim_l"], (0, 0, r, GAME_H))
    pygame.draw.rect(surf, t["rim_d"], (0, GAME_H - r, GAME_W, r))
    pygame.draw.rect(surf, t["rim_d"], (GAME_W - r, 0, r, GAME_H))


PANEL_BG = (255, 251, 244)
PANEL_EDGE = (58, 66, 104)
PANEL_ACCENT = (72, 156, 255)
TEXT_MAIN = (47, 54, 84)
TEXT_SUB = (120, 126, 150)
DEV_BTN_BG = (238, 233, 225)
DEV_BTN_EDGE = (160, 156, 150)
SIDEBAR_BG = (252, 246, 236)

# ---- 糖果风配色（开心消消乐那种明亮、饱和、圆润的感觉）----
CANDY_BG = (255, 255, 255)        # 奶油白卡片
CANDY_EDGE = (58, 66, 104)        # 卡片深蓝描边
CANDY_INK = (47, 54, 84)          # 卡片上的深色字
CANDY_INK_SUB = (122, 128, 152)
CANDY_ORANGE = (255, 152, 62)
CANDY_PINK = (255, 92, 132)
CANDY_GREEN = (72, 199, 116)
CANDY_BLUE = (72, 156, 255)
CANDY_PURPLE = (166, 118, 250)
CANDY_YELLOW = (255, 205, 66)
CANDY_TRACK = (226, 232, 244)     # 进度条底槽

FITS = set()
BRICK_CELLS = set()
STEEL_CELLS = set()
SPRING_CELLS = set()
SPRING_DIRS = {}        # 弹簧格 -> 弹射方向（固定朝向，整块 3x3 同向）
SPRING_READY = {}       # 弹簧板（左上角）-> 冷却结束帧
SPRING_PADS = {}        # 弹簧板左上角 -> 方向
SPRING_PAD_OF = {}      # 弹簧格 -> 所属弹簧板左上角
SPRING_RANGE = 8        # 弹射格数（固定 8 格，遇障碍停在障碍前）
SPRING_COOL = 300       # 冷却帧数（5 秒）
BARREL_CELLS = set()
GRASS_CELLS = set()       # 草丛：可穿，遮挡敌我视线
MUD_CELLS = set()         # 泥沼：可穿，移动速度减半
WATER_CELLS = set()       # 水面：坦克不可穿，子弹可过
SPIKE_CELLS = {}          # 尖刺陷阱格 -> 相位偏移（定时伸缩，同条同相位）
MINE_CELLS = {}           # 地雷格 -> None(未触发) 或 引爆帧
BARREL_FUSE = {}          # 炸药桶格 -> 引爆帧（第 3 次命中后开始倒计时）
BARREL_HITS = {}          # 炸药桶格 -> 已被打中的次数（0~2）
BARREL_FUSE_FRAMES = 180  # 点燃后到爆炸的倒计时帧数（3 秒）
BARREL_PADS = []          # 3×3 炸药桶的左上角列表
BARREL_PAD_OF = {}        # 炸药桶格 -> 左上角（9 格都登记）
BARREL_BLAST_RADIUS = 6   # 炸药桶爆炸十字半径（中心另有 3×3）
MUD_SLOW = 4              # 泥沼减速倍率（移动间隔 ×4，速度变为 1/4）
EXPLOSIONS = []           # [格x, 格y, 起始帧] 爆炸闪光
BARREL_DROP_INTERVAL = 720   # 炸药桶机器：每 12 秒尝试投送一个
BARREL_DROP_MAX = 6          # 场上同时存在的炸药桶上限
BARREL_TELEGRAPH = 48        # 投送预警帧数（0.8 秒）
BARREL_DROPS = []            # [格x, 格y, 落下帧] 正在空投的炸药桶
PORTAL_LIST = []
FONT_SMALL = None


# ===================== 侧边栏调试面板类 =====================
class Slider:
    """一条横向滑块：0 → 标准(1.00×) → 3×，可拖动。"""

    def __init__(self, key, label):
        self.key = key
        self.label = label
        self.value = 1.0
        self.track = pygame.Rect(0, 0, 0, 0)
        self.row_y = 0

    def set_from_x(self, x):
        if self.track.width <= 0:
            return
        t = (x - self.track.x) / float(self.track.width)
        t = max(0.0, min(1.0, t))
        v = round(t * SLIDER_MAX / SLIDER_STEP) * SLIDER_STEP
        self.value = round(max(0.0, min(SLIDER_MAX, v)), 2)

    def handle_x(self):
        if self.track.width <= 0:
            return self.track.x
        return self.track.x + self.track.width * (self.value / SLIDER_MAX)


# ===================== 音效（FC 8-bit 风格，纯代码合成，无外部文件） =====================
_SFX = {}
_SFX_TRIED = False
_SFX_MUTED = [False]
_SFX_VOL = [1.0]
_BGM_VOL = [1.0]


def _build_sfx():
    """用 numpy 合成一组 16bit 单声道音效；任何失败都静默跳过。"""
    global _SFX_TRIED
    if _SFX_TRIED:
        return
    _SFX_TRIED = True
    try:
        import numpy as np
        try:
            pygame.mixer.quit()
        except Exception:
            pass
        pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
        sr = 22050

        def tone(dur, f0, f1=None, wave="square", vol=0.35, noise=0.0, duty=0.5):
            n = max(1, int(sr * dur))
            t = np.linspace(0.0, 1.0, n, endpoint=False)
            f = f0 + ((f1 if f1 is not None else f0) - f0) * t
            phase = 2 * np.pi * np.cumsum(f) / sr
            if wave == "square":
                v = np.where(phase / (2 * np.pi) % 1.0 < duty, 1.0, -1.0)
            elif wave == "saw":
                v = (phase / (2 * np.pi) % 1.0) * 2 - 1
            elif wave == "tri":
                v = 2 / np.pi * np.arcsin(np.sin(phase))
            else:
                v = np.sin(phase)
            if noise:
                v = v * (1 - noise) + np.random.uniform(-1, 1, n) * noise
            env = np.minimum(1.0, np.arange(n) / max(1, int(0.003 * sr))) * (1 - t) ** 1.5
            return v * env * vol

        def mix(*parts):
            m = max(len(p) for p in parts)
            out = np.zeros(m)
            for p in parts:
                out[:len(p)] += p
            return out

        def seq(*parts):
            return np.concatenate(parts)

        def snd(data):
            data = np.clip(data, -1, 1)
            pcm = (data * 32767).astype(np.int16)
            return pygame.mixer.Sound(buffer=pcm.tobytes())

        def crumble(dur=0.13, grain=18.0, vol=0.5, thud=0.3):
            n = max(1, int(sr * dur))
            t = np.linspace(0.0, 1.0, n, endpoint=False)
            nz = np.random.uniform(-1, 1, n)
            k = 6
            hp = nz - np.convolve(nz, np.ones(k) / k, "same")
            g = 0.4 + 0.6 * np.abs(np.sin(2 * np.pi * grain * t * (1 - 0.5 * t)))
            env = (1 - t) ** 1.6 * np.minimum(1.0, np.arange(n) / max(1, int(0.002 * sr)))
            body = tone(0.05, 170, 75, "tri", thud)
            out = np.zeros(n)
            out += hp * g * env * vol
            m = min(n, len(body))
            out[:m] += body[:m]
            return out

        specs = {
            "shoot": mix(tone(0.07, 620, 190, "sine", 0.42), tone(0.07, 620, 190, "square", 0.08, duty=0.35), tone(0.03, 500, 200, "sine", 0.14, noise=0.7)),
            "laser": tone(0.25, 2400, 600, "saw", 0.28, 0.12),
            "eshot": tone(0.09, 380, 220, "square", 0.22),
            "hit": crumble(0.13, 70.0, 0.5, 0.3),
            "edie": mix(tone(0.28, 240, 70, "square", 0.35, 0.35),
                        tone(0.25, 900, 300, "square", 0.20, 0.2)),
            "boom": mix(tone(0.50, 110, 30, "tri", 0.45, 0.65),
                        tone(0.35, 500, 80, "square", 0.25, 0.5)),
            "hurt": tone(0.25, 340, 70, "saw", 0.38, 0.15),
            "spring": seq(tone(0.09, 280, 900, "tri", 0.34),
                          tone(0.22, 900, 260, "tri", 0.28)),
            "spike": tone(0.05, 2400, 1400, "square", 0.22),
            "pu": seq(tone(0.07, 659, None, "square", 0.26),
                      tone(0.07, 880, None, "square", 0.26),
                      tone(0.12, 1319, None, "square", 0.28)),
            "skill": seq(tone(0.06, 523, None, "square", 0.26),
                         tone(0.06, 659, None, "square", 0.26),
                         tone(0.06, 784, None, "square", 0.26),
                         tone(0.14, 1047, None, "square", 0.28)),
            "bounce": tone(0.05, 1200, 1000, "square", 0.20),
            "clear": seq(tone(0.12, 523, None, "square", 0.28),
                         tone(0.12, 659, None, "square", 0.28),
                         tone(0.12, 784, None, "square", 0.28),
                         tone(0.12, 1047, None, "square", 0.28),
                         tone(0.34, 1319, None, "square", 0.30)),
            "over": seq(tone(0.18, 392, None, "square", 0.28),
                        tone(0.18, 330, None, "square", 0.28),
                        tone(0.18, 294, None, "square", 0.28),
                        tone(0.42, 262, None, "square", 0.30)),
            "click": tone(0.04, 1000, 800, "square", 0.15),
        }
        for name, data in specs.items():
            _SFX[name] = snd(data)
    except Exception:
        _SFX.clear()


def sfx_play(name, volume=1.0):
    if _SFX_MUTED[0] or not _SFX:
        return
    s = _SFX.get(name)
    if s is not None:
        try:
            s.set_volume(min(1.0, max(0.0, volume * _SFX_VOL[0])))
            s.play()
        except Exception:
            pass


# ===================== 背景音乐（8 首，pygame.mixer.music） =====================
BGM_START_TRACK = "大野木宣幸 - Battle City.mp3"
BGM_OTHER_TRACKS = [
    "Michael Hunter - Theme From San Andreas.flac",
    "前沢秀憲,禎清宏 - 迷路要塞1 (3D).mp3",
    "近藤浩治 - 地上BGM (スーパーマリオブラザーズ).mp3",
    "Laura Shigihara - Brainiac Maniac (In-Game).flac",
    "Soundroll - Trouble Maker.flac",
    "Toby Fox - Death By Glamour.flac",
    "Toby Fox - MEGALOVANIA.flac",
]
BGM_BASE_VOLUME = 0.45
_BGM = {"order": [], "idx": 0, "playing": False, "muted": False, "suspended": False}


def _bgm_path(name):
    base = os.path.dirname(os.path.abspath(__file__))
    for d in (os.path.join(base, "bgm"), r"F:\deepseek\bgm"):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
    return None


def bgm_apply_volume():
    try:
        pygame.mixer.music.set_volume(min(1.0, BGM_BASE_VOLUME * _BGM_VOL[0]))
    except Exception:
        pass


def bgm_set_volume(vol):
    _BGM_VOL[0] = max(0.0, min(1.5, vol))
    bgm_apply_volume()


def bgm_play_current(fade_ms=0):
    try:
        if not _BGM["order"]:
            return
        for _ in range(len(_BGM["order"])):
            name = _BGM["order"][_BGM["idx"]]
            path = _bgm_path(name)
            if path is None:
                _BGM["idx"] = (_BGM["idx"] + 1) % len(_BGM["order"])
                continue
            pygame.mixer.music.load(path)
            bgm_apply_volume()
            _BGM["suspended"] = False
            if _BGM["muted"]:
                pygame.mixer.music.play()
                pygame.mixer.music.pause()
            else:
                pygame.mixer.music.play(fade_ms=int(fade_ms))
            _BGM["playing"] = True
            return
        _BGM["playing"] = False
    except Exception:
        _BGM["playing"] = False


def bgm_start_battle(fade_ms=1500):
    """开局：Battle City 开头淡入，其余 7 首打乱后循环。"""
    try:
        if not pygame.mixer.get_init():
            return
        others = list(BGM_OTHER_TRACKS)
        random.shuffle(others)
        _BGM["order"] = [BGM_START_TRACK] + others
        _BGM["idx"] = 0
        _BGM["muted"] = _SFX_MUTED[0]
        bgm_play_current(fade_ms=fade_ms)
    except Exception:
        pass


def bgm_next(fade_ms=0):
    if not _BGM["order"]:
        return
    _BGM["idx"] = (_BGM["idx"] + 1) % len(_BGM["order"])
    bgm_play_current(fade_ms=fade_ms)


def bgm_enter_stage(fade_ms=1500):
    """每一关开始：淡入下一首（还没开局则从 Battle City 开始）。"""
    if not _BGM["order"]:
        bgm_start_battle(fade_ms=fade_ms)
    else:
        bgm_next(fade_ms=fade_ms)


def bgm_update():
    """每帧调用：当前曲目放完就淡入下一首。"""
    if not _BGM["order"] or _BGM["muted"] or _BGM["suspended"]:
        return
    try:
        if not pygame.mixer.music.get_busy():
            bgm_next(fade_ms=1000)
    except Exception:
        pass


def bgm_set_muted(muted):
    _BGM["muted"] = muted
    try:
        if not _BGM["order"]:
            return
        if muted:
            pygame.mixer.music.pause()
        else:
            pygame.mixer.music.unpause()
    except Exception:
        pass


def bgm_fadeout(ms=700):
    """关卡结束/游戏结束时淡出。"""
    try:
        if _BGM["order"]:
            _BGM["suspended"] = True
            pygame.mixer.music.fadeout(int(ms))
    except Exception:
        pass


def bgm_stop():
    try:
        pygame.mixer.music.stop()
    except Exception:
        pass
    _BGM["order"] = []
    _BGM["idx"] = 0
    _BGM["playing"] = False
    _BGM["suspended"] = False


class DebugPanel:
    def __init__(self, x, y, width, font):
        self.x = x
        self.y = y
        self.width = width
        self.font = font
        self.tick_font = load_font(12)
        self.open = True
        self.height_open = 440
        self.height_closed = 34

        self.player_invincible = False
        self.skill_no_cd = False
        self.enemy_target = 5
        self.stage_text = ""
        self.stage_focus = False
        self.stage_box = pygame.Rect(x, y, 1, 1)
        self.buttons = {}
        self.sliders = [Slider(key, label) for key, label in SLIDER_KEYS]
        self.dragging = None
        self.sections = []
        self.enemy_text_y = y
        self.toggle_rect = pygame.Rect(x, y, width, self.height_closed)
        self._rebuild_rects()

    def values(self):
        return {s.key: s.value for s in self.sliders}

    def reset_sliders(self):
        for s in self.sliders:
            s.value = 1.0
        self.dragging = None

    def mouse_down(self, pos):
        if not self.open:
            return False
        for s in self.sliders:
            if s.track.inflate(14, 18).collidepoint(pos):
                self.dragging = s
                s.set_from_x(pos[0])
                return True
        return False

    def mouse_move(self, pos):
        if self.dragging is not None:
            self.dragging.set_from_x(pos[0])

    def mouse_up(self):
        self.dragging = None

    def _rebuild_rects(self):
        self.sections = []
        if not self.open:
            return
        bx = self.x + 10
        cw = self.width - 20
        y = self.y + self.height_closed + 8
        bh, gap = 26, 6
        half = (cw - gap) // 2

        self.buttons = {}
        self.stage_box = pygame.Rect(bx + 40, y, cw - 40, bh)
        y += bh + gap + 8

        self.buttons["invincible"] = pygame.Rect(bx, y, half, bh)
        self.buttons["skillnocd"] = pygame.Rect(bx + half + gap, y, half, bh)
        y += bh + gap + 2

        self.buttons["fullheal"] = pygame.Rect(bx, y, half, bh)
        self.buttons["fill_enemy"] = pygame.Rect(bx + half + gap, y, half, bh)
        y += bh + gap
        self.buttons["refresh_pu"] = pygame.Rect(bx, y, cw, bh)
        y += bh + gap + 4

        self.buttons["enemy_minus"] = pygame.Rect(bx, y, 30, bh)
        self.buttons["enemy_plus"] = pygame.Rect(bx + cw - 30, y, 30, bh)
        self.enemy_text_y = y
        y += bh + 8

        self.divider_y = y
        y += 8
        row = 44
        for i, s in enumerate(self.sliders):
            ry = y + i * row
            s.row_y = ry
            s.track = pygame.Rect(bx, ry + 32, cw, 6)
        self.caption_y = y + row * len(self.sliders) + 2
        y = self.caption_y + 16
        self.height_open = min(y - self.y + 6, SCREEN_H - self.y - 4)

    def handle_click(self, pos):
        if self.toggle_rect.collidepoint(pos):
            self.open = not self.open
            self._rebuild_rects()
            return "toggle", None
        if not self.open:
            return None, None
        if self.stage_box.collidepoint(pos):
            self.stage_focus = True
            return "stage_focus", None
        self.stage_focus = False
        for name, rect in self.buttons.items():
            if rect.collidepoint(pos):
                if name == "invincible":
                    self.player_invincible = not self.player_invincible
                    return "toggle_inv", None
                elif name == "skillnocd":
                    self.skill_no_cd = not self.skill_no_cd
                    return "toggle_skillcd", None
                elif name == "fullheal":
                    return "full_heal", None
                elif name == "fill_enemy":
                    return "fill_enemy", None
                elif name == "refresh_pu":
                    return "refresh_powerups", None
                elif name == "enemy_minus":
                    self.enemy_target = max(1, self.enemy_target - 1)
                    return "enemy_target", self.enemy_target
                elif name == "enemy_plus":
                    self.enemy_target = min(MAX_ENEMY_LIMIT, self.enemy_target + 1)
                    return "enemy_target", self.enemy_target
        return None, None

    def draw(self, surf, cur_stage, cur_enemy_count):
        hover = self.toggle_rect.collidepoint(pygame.mouse.get_pos())
        bg = shade(PANEL_ACCENT, 0.8) if hover else PANEL_BG
        pygame.draw.rect(surf, bg, self.toggle_rect, border_radius=6)
        pygame.draw.rect(surf, CANDY_EDGE, self.toggle_rect, 2, border_radius=6)
        arrow = "▼" if self.open else ">"
        title = self.font.render(f"{arrow} 调试面板", True, TEXT_MAIN)
        surf.blit(title, (self.x + 10, self.toggle_rect.y + 7))

        if not self.open:
            return

        panel_rect = pygame.Rect(self.x, self.y + self.height_closed,
                                 self.width, self.height_open - self.height_closed)
        pygame.draw.rect(surf, (255, 255, 255), panel_rect, border_radius=8)
        pygame.draw.rect(surf, CANDY_EDGE, panel_rect, 2, border_radius=8)

        def draw_btn(rect, text, active=False):
            h = rect.collidepoint(pygame.mouse.get_pos())
            if active:
                c_bg = COLOR_HP
                c_fg = (10, 30, 20)
            elif h:
                c_bg = shade(DEV_BTN_BG, 1.25)
                c_fg = TEXT_MAIN
            else:
                c_bg = DEV_BTN_BG
                c_fg = TEXT_SUB
            pygame.draw.rect(surf, c_bg, rect, border_radius=5)
            pygame.draw.rect(surf, CANDY_EDGE, rect, 1, border_radius=6)
            t = self.font.render(text, True, c_fg)
            surf.blit(t, t.get_rect(center=rect.center))

        lab = self.font.render("阶段", True, TEXT_MAIN)
        surf.blit(lab, (self.x + 10, self.stage_box.y + 6))
        box_bg = (255, 255, 255) if self.stage_focus else DEV_BTN_BG
        pygame.draw.rect(surf, box_bg, self.stage_box, border_radius=5)
        pygame.draw.rect(surf, CANDY_BLUE if self.stage_focus else CANDY_EDGE,
                         self.stage_box, 2, border_radius=5)
        shown = self.stage_text if self.stage_text else f"当前 {cur_stage}"
        txt_col = TEXT_MAIN if self.stage_text else TEXT_SUB
        t = self.font.render(shown, True, txt_col)
        surf.blit(t, (self.stage_box.x + 8, self.stage_box.y + 6))
        if self.stage_focus and (pygame.time.get_ticks() // 400) % 2 == 0:
            cx = self.stage_box.x + 8 + t.get_width() + 1
            if not self.stage_text:
                cx = self.stage_box.x + 8
            pygame.draw.line(surf, TEXT_MAIN, (cx, self.stage_box.y + 5),
                             (cx, self.stage_box.y + self.stage_box.height - 5), 2)
        draw_btn(self.buttons["invincible"], "无敌", self.player_invincible)
        draw_btn(self.buttons["skillnocd"], "技能无CD", self.skill_no_cd)
        draw_btn(self.buttons["fullheal"], "回满状态", False)
        draw_btn(self.buttons["fill_enemy"], "补满敌人", False)
        draw_btn(self.buttons["refresh_pu"], "刷新地面道具", False)
        draw_btn(self.buttons["enemy_minus"], "-", False)
        draw_btn(self.buttons["enemy_plus"], "+", False)

        info = self.font.render(f"目标 {self.enemy_target} / 当前 {cur_enemy_count}",
                                True, TEXT_SUB)
        surf.blit(info, info.get_rect(center=(panel_rect.centerx, self.enemy_text_y + 13)))

        pygame.draw.line(surf, PANEL_EDGE, (self.x + 10, self.divider_y),
                         (self.x + self.width - 10, self.divider_y), 1)

        for s in self.sliders:
            self._draw_slider(surf, s)
        self._draw_caption(surf)

    def _draw_slider(self, surf, s):
        bx, cw, ry = s.track.x, s.track.width, s.row_y
        name = self.font.render(s.label, True, TEXT_MAIN)
        surf.blit(name, (bx, ry))
        val = self.font.render(f"{s.value:.2f}×", True, COLOR_PLAYER_BULLET)
        surf.blit(val, (bx + cw - val.get_width(), ry))

        cy = s.track.centery
        pygame.draw.line(surf, (222, 226, 236), (bx, cy), (bx + cw, cy), 4)
        hx = int(s.handle_x())
        pygame.draw.line(surf, shade(PANEL_ACCENT, 0.75), (bx, cy), (hx, cy), 3)

        for frac in (0.0, 1 / 3, 0.5, 2 / 3, 1.0):
            tx = int(bx + cw * frac)
            big = abs(frac - 1 / 3) < 1e-6
            col = PANEL_ACCENT if big else (172, 176, 192)
            h = 6 if big else 4
            pygame.draw.line(surf, col, (tx, cy - h), (tx, cy + h), 1)

        pygame.draw.line(surf, CANDY_EDGE, (hx, cy - 8), (hx, cy + 8), 2)
        pygame.draw.circle(surf, PANEL_ACCENT, (hx, cy), 3)

    def _draw_caption(self, surf):
        bx = self.sliders[0].track.x
        cw = self.sliders[0].track.width
        y = self.caption_y
        zero = self.tick_font.render("0", True, TEXT_SUB)
        std = self.tick_font.render("标准 1.00×", True, PANEL_ACCENT)
        top = self.tick_font.render("3×", True, TEXT_SUB)
        surf.blit(zero, (bx, y))
        surf.blit(std, (int(bx + cw / 3) - std.get_width() // 2, y))
        surf.blit(top, (bx + cw - top.get_width(), y))


# ===================== 工具函数 =====================
def rot_cells(cells, n):
    r = list(cells)
    for _ in range(n % 4):
        r = [(-y, x) for x, y in r]
    return r

def shape_of(d):
    return rot_cells(BASE_SHAPE, DIR_ROT[d])

def body_of(d):
    return rot_cells(BASE_BODY, DIR_ROT[d])

def angle_deg(v1, v2):
    dot = v1[0] * v2[0] + v1[1] * v2[1]
    l1 = math.hypot(v1[0], v1[1])
    l2 = math.hypot(v2[0], v2[1])
    if l1 == 0 or l2 == 0:
        return 0.0
    c = max(-1.0, min(1.0, dot / (l1 * l2)))
    return math.degrees(math.acos(c))

def rotate_vec(v, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)

def center_fits(x, y, walls):
    for d in DIRS:
        cells = {(x + dx, y + dy) for dx, dy in body_of(d)}
        ok = all(0 <= cx < GRID_W and 0 <= cy < GRID_H and (cx, cy) not in walls
                and (cx, cy) not in WATER_CELLS and (cx, cy) not in BARREL_CELLS
                for cx, cy in cells)
        if ok:
            return True
    return False

def refresh_fits(cell, walls):
    """砖墙被打掉后增量刷新 FITS（A* 可走格）。

    坦克车体覆盖以中心为基准的 ±1 格，所以一个格子变空只会影响它 3×3 邻域内
    中心的 FITS 结果；墙只会被打掉、不会重建，FITS 单调变大，不需要反向失效。
    """
    global FITS
    pc = portal_cells()
    cx, cy = cell
    for gx in range(cx - 1, cx + 2):
        for gy in range(cy - 1, cy + 2):
            if not (0 <= gx < GRID_W and 0 <= gy < GRID_H):
                continue
            if (gx, gy) in pc or (gx, gy) in FITS:
                continue
            if center_fits(gx, gy, walls):
                FITS.add((gx, gy))

def break_bricks(cells, walls, bricks):
    """摧毁命中的砖墙格，返回实际打掉的格数。

    唯一的地形破坏入口：只有砖墙可破坏，钢墙与弹簧墙永远不在 bricks 里，
    因此传进来也不会被删；墙体集合同步移除并增量刷新 A* 可走格。
    """
    hit = 0
    for c in cells:
        if c not in bricks:
            continue
        bricks.discard(c)
        walls.discard(c)
        refresh_fits(c, walls)
        hit += 1
    return hit

def wall_contact(ccell, hcells, spring, brick, steel):
    """判定子弹这一帧撞到的墙类型：'spring' / 'brick' / 'steel' / None。

    以子弹中心所在格 ccell 为唯一接触点；只有中心落在空格时才退回
    “判定盒覆盖了哪些格子”的旧规则（弹簧优先）。这样盒子骑在砖/簧接缝上
    时不再两边都算，跨缝的问题从根上消失。
    """
    if ccell in spring:
        return "spring"
    if ccell in brick:
        return "brick"
    if ccell in steel:
        return "steel"
    if any(c in spring for c in hcells):
        return "spring"
    if any(c in brick for c in hcells):
        return "brick"
    if any(c in steel for c in hcells):
        return "steel"
    return None

def overlap(a, b):
    return (a[0] < b[0] + b[2] and a[0] + a[2] > b[0] and
            a[1] < b[1] + b[3] and a[1] + a[3] > b[1])

def shade(color, factor):
    return tuple(max(0, min(255, round(v * factor))) for v in color)

def load_leaderboard():
    try:
        with open(LB_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return [e for e in data if isinstance(e, dict)]
    except Exception:
        pass
    return []

def save_leaderboard(entries):
    try:
        with open(LB_FILE, "w", encoding="utf-8") as f:
            json.dump(entries, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def add_score(entries, score, duration):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    entry = {"score": score, "time": ts, "duration": max(0, int(duration))}
    entries.append(entry)
    entries.sort(key=lambda e: e.get("score", 0), reverse=True)
    return entries[:LB_TOP], entry

def pixel_to_cell(x, y):
    return int(x // POINT), int(y // POINT)

def portal_cells():
    s = set()
    for p in PORTAL_LIST:
        s |= p.cells()
    return s

def rect_cells(rect):
    x, y, w, h = rect
    x0, x1 = int(x // POINT), int((x + w) // POINT)
    y0, y1 = int(y // POINT), int((y + h) // POINT)
    return [(gx, gy) for gx in range(x0, x1 + 1) for gy in range(y0, y1 + 1)
            if 0 <= gx < GRID_W and 0 <= gy < GRID_H]

def line_of_sight(x1, y1, x2, y2, walls):
    steps = int(max(abs(x2 - x1), abs(y2 - y1)) // (POINT / 2))
    if steps < 1:
        return True
    portal = portal_cells()
    for i in range(steps + 1):
        t = i / steps
        cx = int((x1 + (x2 - x1) * t) // POINT)
        cy = int((y1 + (y2 - y1) * t) // POINT)
        if (cx, cy) in walls or (cx, cy) in portal:
            return False
    return True

def gen_random_walls(cx, cy, special=False, groups=12, steel_ok=False):
    walls = set()
    clusters = []
    placed = 0
    for _ in range(400):
        if placed >= groups:
            break
        s = rot_cells(random.choice(TETRO), random.randint(0, 3))
        mx = min(p[0] for p in s)
        my = min(p[1] for p in s)
        s = [(p[0] - mx, p[1] - my) for p in s]
        gx = random.randint(0, GRID_W - 4)
        gy = random.randint(0, GRID_H - 4)
        cells = [(gx + a, gy + b) for a, b in s]
        if any(x < 0 or y < 0 or x >= GRID_W or y >= GRID_H for x, y in cells):
            continue
        if any(c in walls for c in cells):
            continue
        if any(math.hypot(x - cx, y - cy) * POINT < SAFE_R for x, y in cells):
            continue
        walls.update(cells)
        clusters.append(cells)
        placed += 1
    brick, steel, spring = set(), set(), set()
    if special or steel_ok:
        order = list(range(len(clusters)))
        random.shuffle(order)
        n_steel = round(len(clusters) * STEEL_RATIO)
        steel_idx = set(order[:n_steel])
        spring_idx = set()      # 弹簧改成地面元素，不再占墙体
        for i, cells in enumerate(clusters):
            if i in steel_idx:
                steel.update(cells)
            elif i in spring_idx:
                spring.update(cells)
            else:
                brick.update(cells)
    else:
        brick.update(walls)
    return walls, brick, steel, spring

def bfs_reachable(start, walls):
    seen = {start}
    queue = [start]
    while queue:
        x, y = queue.pop(0)
        for dx, dy in DIRS:
            nx, ny = x + dx, y + dy
            if (0 <= nx < GRID_W and 0 <= ny < GRID_H
                    and (nx, ny) not in walls and (nx, ny) not in seen):
                seen.add((nx, ny))
                queue.append((nx, ny))
    return seen

def seal_islands(walls, start):
    reachable = bfs_reachable(start, walls)
    for x in range(GRID_W):
        for y in range(GRID_H):
            if (x, y) not in walls and (x, y) not in reachable:
                walls.add((x, y))
    return walls

def nearest_free(gx, gy, walls):
    if (gx, gy) not in walls:
        return (gx, gy)
    for r in range(1, max(GRID_W, GRID_H)):
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                nx, ny = gx + dx, gy + dy
                if 0 <= nx < GRID_W and 0 <= ny < GRID_H and (nx, ny) not in walls:
                    return (nx, ny)
    return None

def astar(sx, sy, tx, ty, walls, blocked=None):
    blocked = blocked or set()
    if (sx, sy) == (tx, ty):
        return [(sx, sy)]
    openq = [(0, (sx, sy))]
    came = {}
    g_score = {(sx, sy): 0}
    while openq:
        _, cur = heapq.heappop(openq)
        if cur == (tx, ty):
            path, c = [], cur
            while c in came:
                path.append(c)
                c = came[c]
            path.append((sx, sy))
            path.reverse()
            return path
        cx, cy = cur
        for dx, dy in DIRS:
            nx, ny = cx + dx, cy + dy
            if not (0 <= nx < GRID_W and 0 <= ny < GRID_H):
                continue
            if (nx, ny) not in FITS or (nx, ny) in blocked:
                continue
            ng = g_score[cur] + 1
            if ng < g_score.get((nx, ny), 1e9):
                g_score[(nx, ny)] = ng
                came[(nx, ny)] = cur
                h = abs(nx - tx) + abs(ny - ty)
                heapq.heappush(openq, (ng + h, (nx, ny)))
    return None

def is_narrow(cell, walls):
    x, y = cell
    if cell in walls:
        return False
    free_dirs = []
    for dx, dy in DIRS:
        nx, ny = x + dx, y + dy
        if 0 <= nx < GRID_W and 0 <= ny < GRID_H and (nx, ny) not in walls:
            free_dirs.append((dx, dy))
    if len(free_dirs) != 2:
        return False
    a, b = free_dirs
    return a[0] == -b[0] and a[1] == -b[1]


def passable_width(cell, walls, direction):
    """这条路有几辆车宽：沿“与通行方向垂直”的方向数连续可走格（含自己），上限 3。
    1 = 独木桥，只能一次一个；2 及以上 = 可以错身，不必吃红绿灯。"""
    x, y = cell
    if cell in walls:
        return 0
    px, py = direction[1], direction[0]      # 垂直方向
    width = 1
    for sign in (1, -1):
        cx, cy = x + px * sign, y + py * sign
        while 0 <= cx < GRID_W and 0 <= cy < GRID_H and (cx, cy) not in walls:
            width += 1
            if width >= 3:
                return 3
            cx += px * sign
            cy += py * sign
    return width


# ===================== 核心类 =====================
class Intel:
    def __init__(self):
        self.active = False
        self.witness = (0, 0)
        self.vel = (0.0, 0.0)
        self.born = 0
        self.last_refresh = -INFO_REFRESH_CD
    def see(self, pt, frame, vel=(0.0, 0.0)):
        self.witness = pt
        self.vel = vel
        self.born = frame
        self.last_refresh = frame
        self.active = True
    def chase_point(self):
        # 用玩家最近的速度外推，敌人去“前面的路口”堵人而不是追屁股
        wx, wy = self.witness
        vx, vy = self.vel
        lead = math.hypot(vx, vy) * LEAD_FRAMES
        if lead > LEAD_MAX_CELLS:
            scale = LEAD_MAX_CELLS / lead
            vx, vy = vx * scale, vy * scale
            lead = LEAD_MAX_CELLS
        tx = int(round(wx + vx * LEAD_FRAMES))
        ty = int(round(wy + vy * LEAD_FRAMES))
        tx = max(1, min(GRID_W - 2, tx))
        ty = max(1, min(GRID_H - 2, ty))
        return (tx, ty)
    def expired(self, frame):
        return self.active and frame - self.born > INFO_VALID_FRAME
    def invalidate(self):
        self.active = False

class TrafficManager:
    """随机地图没法预设路口，所以规则是“就地判宽窄”：
    - 宽 >= 2 的地方不设灯（身体检查已经保证不重叠），允许错身；
    - 宽 == 1 的窄道才设灯，一次只放一个，并且把前方 2 格一起预约；
    - 排队按优先级：追捕者 > 绕圈 > 巡逻，同级先到先得；
    - 等满 LIGHT_MAX_WAIT 帧强制放行，谁都不会被饿死。"""
    def __init__(self):
        self.lights = {}
        self.reserved = {}      # cell -> (owner, until, priority)
    def _ensure(self, cell, static=False):
        if cell not in self.lights:
            self.lights[cell] = {"owner": None, "last_owner": None,
                                 "hold_until": 0, "static": static,
                                 "last_seen": 0, "waiter": None, "wait_from": 0,
                                 "owner_priority": 2, "waiter_priority": 99}
        return self.lights[cell]
    def add_static(self, cell):
        self._ensure(cell, static=True)
    def add_temp(self, cell):
        self._ensure(cell, static=False)
    def reserve(self, unit, cell, direction, count, frame):
        """窄道短段预约：把前进方向接下来 count 格占住，防止在出口和对面顶死。"""
        cx, cy = cell
        prio = getattr(unit, "light_priority", 2)
        for _ in range(count):
            cx, cy = cx + direction[0], cy + direction[1]
            if not (0 <= cx < GRID_W and 0 <= cy < GRID_H):
                break
            self.reserved[(cx, cy)] = (unit, frame + LIGHT_MAX_WAIT, prio)
    def _reservation_blocks(self, unit, cell, frame, priority):
        r = self.reserved.get(cell)
        if r is None:
            return False
        owner, until, prio = r
        if owner is unit:
            return False
        if frame >= until:
            del self.reserved[cell]
            return False
        # 追捕者优先：优先级更高的一方可以不等
        return priority >= prio
    def _note_waiter(self, L, unit, frame, priority):
        if L.get("waiter") is unit:
            return
        if L.get("waiter") is None or priority < L.get("waiter_priority", 99):
            L["waiter"], L["wait_from"] = unit, frame
            L["waiter_priority"] = priority
    def can_enter(self, unit, cell, frame, priority=2):
        if self._reservation_blocks(unit, cell, frame, priority):
            return False
        if cell not in self.lights:
            return True
        L = self.lights[cell]
        if L["owner"] is unit:
            L["waiter"], L["wait_from"] = None, 0
            return True
        if L["owner"] is not None:
            self._note_waiter(L, unit, frame, priority)
            return (frame - L["wait_from"] >= LIGHT_MAX_WAIT
                    and L["waiter"] is unit)
        if frame >= L["hold_until"] or L["last_owner"] is unit:
            L["waiter"], L["wait_from"] = None, 0
            return True
        self._note_waiter(L, unit, frame, priority)
        return frame - L["wait_from"] >= LIGHT_MAX_WAIT and L["waiter"] is unit
    def notify_enter(self, unit, cell, frame, priority=2):
        L = self._ensure(cell)
        L["owner"] = unit
        L["owner_priority"] = priority
        L["last_owner"] = unit
        L["hold_until"] = 0
        L["waiter"], L["wait_from"] = None, 0
        L["last_seen"] = frame
    def notify_leave(self, unit, cell, frame):
        if cell not in self.lights:
            return
        L = self.lights[cell]
        if L["owner"] is unit:
            L["owner"] = None
            L["last_owner"] = unit
            L["hold_until"] = frame + LIGHT_SWITCH_CD
        L["last_seen"] = frame
    def cleanup(self, frame):
        for cell in list(self.reserved):
            if self.reserved[cell][1] < frame:
                del self.reserved[cell]
        for cell in list(self.lights):
            L = self.lights[cell]
            if (not L["static"] and L["owner"] is None
                    and frame - L["last_seen"] > LIGHT_TEMP_TTL):
                del self.lights[cell]

class Tank:
    def __init__(self, gx, gy, d=UP):
        self.gx, self.gy = gx, gy
        self.dir = d
        self.hp = 1
        self.portal_cd = 0
        self.blocks_portals = False
        self.jump = None
    def rect_list(self):
        out = []
        for dx, dy in shape_of(self.dir):
            out.append((self.gx * POINT + dx * POINT,
                        self.gy * POINT + dy * POINT, POINT, POINT))
        return out
    def tip(self):
        dx, dy = shape_of(self.dir)[0]
        return ((self.gx + dx) * POINT + POINT / 2,
                (self.gy + dy) * POINT + POINT / 2)
    def center(self):
        return (self.gx * POINT + POINT // 2,
                self.gy * POINT + POINT // 2)
    def can_place(self, gx, gy, d, walls, blockers):
        cells = {(gx + dx, gy + dy) for dx, dy in body_of(d)}
        for cx, cy in cells:
            if cx < 0 or cy < 0 or cx >= GRID_W or cy >= GRID_H:
                return False
            if (cx, cy) in walls or (cx, cy) in WATER_CELLS or (cx, cy) in BARREL_CELLS:
                return False
        if self.blocks_portals and cells & portal_cells():
            return False
        for unit in blockers:
            if unit is self:
                continue
            if cells & unit.occupied_cells():
                return False
        return True
    def set_dir(self, new_dir, walls, blockers):
        if new_dir == self.dir:
            return True
        if self.can_place(self.gx, self.gy, new_dir, walls, blockers):
            self.dir = new_dir
            return True
        return False
    def move(self, move_dir, walls, blockers):
        ngx, ngy = self.gx + move_dir[0], self.gy + move_dir[1]
        if self.can_place(ngx, ngy, move_dir, walls, blockers):
            self.dir = move_dir
            self.gx, self.gy = ngx, ngy
            return True
        return False
    def slide(self, move_dir, walls, blockers):
        ngx, ngy = self.gx + move_dir[0], self.gy + move_dir[1]
        if self.can_place(ngx, ngy, self.dir, walls, blockers):
            self.gx, self.gy = ngx, ngy
            return True
        return False
    def occupied_cells(self):
        return {(self.gx + dx, self.gy + dy) for dx, dy in body_of(self.dir)}
    def draw(self, surface, color, anim=True):
        ox = oy = 0.0
        jump = getattr(self, "jump", None)
        if jump is not None:
            if anim:
                jump["t"] += 1
            p = min(1.0, jump["t"] / jump["dur"])
            k = 1.0 - p
            ox = (jump["fx"] - jump["tx"]) * k
            oy = (jump["fy"] - jump["ty"]) * k - math.sin(math.pi * p) * 16
            # 落点影子（起跳时小、落地时收回）
            sh = int(10 + 6 * math.sin(math.pi * p))
            pygame.draw.ellipse(surface, (206, 198, 184),
                                (jump["tx"] - sh, jump["ty"] - 3, sh * 2, 8))
            if p >= 1.0:
                self.jump = None
        rs = [(x + ox, y + oy, w, h) for x, y, w, h in self.rect_list()]
        dark = shade(color, 0.45)
        light = shade(color, 1.22)
        tread = shade(color, 0.6)
        plate = shade(color, 1.08)
        dx, dy = self.dir
        front_cell = (int(round(self.gx + dx)), int(round(self.gy + dy)))

        # 描边放在车身内部（2px），整辆坦克不超出自己的 3x3 格
        cells = {(int(round((x - ox) / POINT)), int(round((y - oy) / POINT))) for x, y, w, h in rs}
        for x, y, w, h in rs:
            pygame.draw.rect(surface, dark, (x, y, w, h), border_radius=4)
        for x, y, w, h in rs:
            gx0, gy0 = int(round((x - ox) / POINT)), int(round((y - oy) / POINT))
            l = 2 if (gx0 - 1, gy0) not in cells else 0
            r = 2 if (gx0 + 1, gy0) not in cells else 0
            t = 2 if (gx0, gy0 - 1) not in cells else 0
            b = 2 if (gx0, gy0 + 1) not in cells else 0
            pygame.draw.rect(surface, color, (x + l, y + t, w - l - r, h - t - b), border_radius=2)

        # 后部车体板（除前格外的 6 格）
        block = [(x, y) for x, y, w, h in rs
                 if (int(round((x - ox) / POINT)), int(round((y - oy) / POINT))) != front_cell]
        bx0 = min(c[0] for c in block)
        by0 = min(c[1] for c in block)
        bx1 = max(c[0] for c in block) + POINT
        by1 = max(c[1] for c in block) + POINT
        block_rect = pygame.Rect(bx0 + 3, by0 + 3, bx1 - bx0 - 6, by1 - by0 - 6)
        pygame.draw.rect(surface, plate, block_rect, border_radius=4)
        # 履带：贴着车体板的两条边
        if dx == 0:
            for tr in (pygame.Rect(block_rect.x + 1, block_rect.y + 1, 6, block_rect.height - 2),
                       pygame.Rect(block_rect.right - 7, block_rect.y + 1, 6, block_rect.height - 2)):
                pygame.draw.rect(surface, tread, tr, border_radius=3)
        else:
            for tr in (pygame.Rect(block_rect.x + 1, block_rect.y + 1, block_rect.width - 2, 6),
                       pygame.Rect(block_rect.x + 1, block_rect.bottom - 7, block_rect.width - 2, 6)):
                pygame.draw.rect(surface, tread, tr, border_radius=3)

        # 炮管：从车体板中心指向前格，停在格内
        cx, cy = block_rect.center
        fx = (self.gx + dx + 0.5) * POINT + ox
        fy = (self.gy + dy + 0.5) * POINT + oy
        ex = fx + dx * (POINT // 2 - 3)
        ey = fy + dy * (POINT // 2 - 3)
        pygame.draw.line(surface, dark, (cx, cy), (ex, ey), 6)
        pygame.draw.line(surface, plate, (cx, cy), (ex, ey), 3)
        # 炮塔
        pygame.draw.circle(surface, dark, (cx, cy), 9)
        pygame.draw.circle(surface, plate, (cx, cy), 7)
        pygame.draw.circle(surface, light, (cx - 2, cy - 2), 2)

class Player(Tank):
    def __init__(self, gx, gy):
        super().__init__(gx, gy, UP)
        self.hp = 3
        self.fire_cd = 0
        self.step_tick = 0
        self.boost_state = "ready"
        self.boost_left = 0
        self.cd_left = 0
        self.shield = 0
        self.rapid_left = 0
        self.double_left = 0
        self.temp_hp = 0
        self.temp_hp_left = 0
        self.skill_kind = None
        self.skill_state = "ready"
        self.skill_left = 0
        self.skill_cd = 0
        self.vel = (0.0, 0.0)   # 当前速度（格/帧），主循环每帧更新
    def apply_powerup(self, kind):
        sfx_play("pu", 0.8)
        if kind == "heal":
            if self.hp < MAX_HP:
                self.hp = min(MAX_HP, self.hp + 1)
            else:
                self.temp_hp = 1
                self.temp_hp_left = FAKE_HP_TIME
        elif kind == "shield":
            self.shield = 1
        elif kind == "rapid":
            self.rapid_left = RAPID_TIME
        elif kind == "double":
            self.double_left = DOUBLE_TIME
    def tick_buff(self):
        for attr in ("rapid_left", "double_left"):
            v = getattr(self, attr)
            if v > 0:
                setattr(self, attr, v - 1)
        if self.temp_hp_left > 0:
            self.temp_hp_left -= 1
            if self.temp_hp_left <= 0:
                self.temp_hp = 0
    def fire_cd_target(self):
        base = RAPID_FIRE_CD if self.rapid_left > 0 else PLAYER_FIRE_CD
        if self.skill_active("slow"):
            base = max(1, base // 2)
        return dev_cd(base, "player_fire")
    def skill_active(self, kind):
        return self.skill_kind == kind and self.skill_state == "active"
    def activate_skill(self):
        if self.skill_state != "ready" or self.skill_kind is None:
            return
        self.skill_state = "active"
        self.skill_left = SKILLS[self.skill_kind]["time"]
        sfx_play("skill", 0.8)
    def tick_skill(self, skill_no_cd_flag):
        # 无CD只跳过冷却，不能打断"生效中"的状态，否则技能 0 帧就结束
        if self.skill_state == "active":
            self.skill_left -= 1
            if self.skill_left <= 0:
                if skill_no_cd_flag:
                    self.skill_state = "ready"
                    self.skill_left = 0
                    self.skill_cd = 0
                else:
                    self.skill_state = "cooldown"
                    self.skill_cd = SKILLS[self.skill_kind]["cd"]
        elif self.skill_state == "cooldown":
            if skill_no_cd_flag:
                self.skill_state = "ready"
                self.skill_cd = 0
            else:
                self.skill_cd -= 1
                if self.skill_cd <= 0:
                    self.skill_state = "ready"
    def take_hit(self, invincible_flag):
        if self.skill_active("invuln"):
            return False
        if invincible_flag or getattr(self, "dev_invincible", False):
            return False
        if self.shield > 0:
            self.shield -= 1
            return False
        if self.temp_hp > 0:
            self.temp_hp -= 1
            return False
        self.hp -= 1
        sfx_play("hurt", 0.9)
        return True
    def update_boost(self, boost_key, skill_no_cd_flag):
        # 无CD只跳过冷却，冲刺该跑满 BOOST_TIME 帧
        if skill_no_cd_flag and self.boost_state == "cooldown":
            self.boost_state = "ready"
            self.cd_left = 0
        if self.boost_state == "active":
            self.boost_left -= 1
            if self.boost_left <= 0:
                if skill_no_cd_flag:
                    self.boost_state = "ready"
                    self.boost_left = 0
                    self.cd_left = 0
                else:
                    self.boost_state = "cooldown"
                    self.cd_left = BOOST_CD
        elif self.boost_state == "cooldown":
            self.cd_left -= 1
            if self.cd_left <= 0:
                self.boost_state = "ready"
        elif boost_key:
            self.boost_state = "active"
            self.boost_left = BOOST_TIME
    def step_interval(self):
        base = BOOST_INTERVAL if self.boost_state == "active" else PLAYER_MOVE_INTERVAL
        if self.skill_active("slow"):
            base = max(1, base // 2)
        return dev_interval(base, "player_speed")
    def move(self, move_dir, walls, blockers):
        ngx, ngy = self.gx + move_dir[0], self.gy + move_dir[1]
        if self.can_place(ngx, ngy, move_dir, walls, blockers):
            self.dir = move_dir
            self.gx, self.gy = ngx, ngy
            return True
        if self.can_place(self.gx, self.gy, move_dir, walls, blockers):
            self.dir = move_dir
        return False

PATROL, ALERT, ENGAGE, CIRCLE = "patrol", "alert", "engage", "circle"

_CIRCLE_RING = {"key": None, "pts": None}


def circle_ring(player, walls):
    """绕圈航道：以玩家为圆心按角度取样，每个方向向外走到走不动为止。

    只设下限 CIRCLE_MIN_OUTER：地形允许就放到更外，圈的形状随地图不规则。
    结果按玩家所在格子缓存，玩家挪动 2 格才重算，避免每帧做上百次贴墙检查。
    """
    key = (player.gx // 2, player.gy // 2, len(walls))
    if _CIRCLE_RING["key"] == key:
        return _CIRCLE_RING["pts"]
    step = 360.0 / CIRCLE_POINTS
    pts = []
    for i in range(CIRCLE_POINTS):
        ang = math.radians(step * i)
        ca, sa = math.cos(ang), math.sin(ang)
        best = None
        r = CIRCLE_INNER + 1
        while r <= 44:
            cx = int(round(player.gx + ca * r))
            cy = int(round(player.gy + sa * r))
            if not (0 <= cx < GRID_W and 0 <= cy < GRID_H):
                break
            if center_fits(cx, cy, walls):
                best = (cx, cy)
            elif best is not None:
                break          # 前面连续能站，这里断了就停在最后能站的位置
            r += 1
        if best is not None:
            d = math.hypot(best[0] - player.gx, best[1] - player.gy)
            if d < CIRCLE_MIN_OUTER:
                # 这个方向被墙挤得太近：只在隔离带之外找一格能站的，保证不入侵内圈
                fallback = None
                for rr in range(CIRCLE_MIN_OUTER - 1, CIRCLE_INNER, -1):
                    cx = int(round(player.gx + ca * rr))
                    cy = int(round(player.gy + sa * rr))
                    if 0 <= cx < GRID_W and 0 <= cy < GRID_H and center_fits(cx, cy, walls):
                        fallback = (cx, cy)
                        break
                best = fallback
        pts.append(best)
    _CIRCLE_RING["key"], _CIRCLE_RING["pts"] = key, pts
    return pts


class Enemy(Tank):
    def __init__(self, gx, gy):
        super().__init__(gx, gy, random.choice(DIRS))
        self.blocks_portals = True
        self.fire_cd = random.randint(*ENEMY_FIRE_RANGE)
        self.react_left = ENEMY_REACTION
        self.state = PATROL
        self.patrol_target = None
        self.path = []
        self.target = None
        self.last_astar_frame = random.randint(0, ASTAR_MIN_REFRESH)
        self.fail_count = 0
        self.move_tick = 0
        self.stuck_tick = 0
        self.wait_light = False
        self.blocked_tick = 0
        self.blocked_dir = None
        self.blocked_until = 0
        self.avoid = {}
        self.last_pos = (gx, gy)
        self.move_interval = ENEMY_MOVE_CUR
        self.ring_angle = None
        self.jam_tick = 0
        self.parked = False
        self.commit_dir = None
        self.commit_tick = 0
        self.route_tick = 0
        self._band = False
        self._dist = 0.0
        self.alert_cd = 0
        self.idle_tick = 0
        self.band_wait = 0
        self.pos_hist = []
        self.no_shoot_tick = 0
        self.stall_cell = (gx, gy)
        self.stall_frames = 0
        self.engage_hold = 0
        self.last_known = None   # 玩家最后出现的位置（线索过期后用来定向搜索）
        self.circle_slot = None  # 绕圈回路的当前点（None = 还没起步，按当前方位角挑）
        self.chase = False       # 当前是否占着“瞄准名额”
        self.chase_hold = 0      # 刚拿到名额的保护帧数
        self.ring_hold = 0       # 环点稳定计时
    def _new_patrol(self, walls, blockers, others, anchor=None):
        best, best_d = None, -1.0
        fallback = None
        for _ in range(60):
            if anchor is not None and random.random() < 0.6:
                gx = anchor[0] + random.randint(-5, 5)
                gy = anchor[1] + random.randint(-5, 5)
            else:
                gx = self.gx + random.randint(-PATROL_RANGE, PATROL_RANGE)
                gy = self.gy + random.randint(-PATROL_RANGE, PATROL_RANGE)
            gx = max(1, min(GRID_W - 2, gx))
            gy = max(1, min(GRID_H - 2, gy))
            if not self.can_place(gx, gy, UP, walls | SPRING_CELLS, blockers):
                continue
            d = min((math.hypot(gx - o.gx, gy - o.gy)
                     for o in others if o is not self), default=99.0)
            if max(abs(gx - self.gx), abs(gy - self.gy)) < 2:
                if fallback is None and (gx, gy) != (self.gx, self.gy):
                    fallback = (gx, gy)
                continue
            if d >= PATROL_SPREAD:
                return (gx, gy)
            if d > best_d:
                best_d, best = d, (gx, gy)
        if best is not None:
            return best
        return fallback
    def _pref_dirs(self, tgx, tgy):
        dx, dy = tgx - self.gx, tgy - self.gy
        px = RIGHT if dx > 0 else LEFT if dx < 0 else None
        py = DOWN if dy > 0 else UP if dy < 0 else None
        primary, secondary = (py, px) if abs(dy) > abs(dx) else (px, py)
        pref = [d for d in (primary, secondary) if d is not None]
        for d in DIRS:
            if d not in pref:
                pref.append(d)
        return pref
    def _ring_cell(self, angle_deg, player):
        px, py = player.center()
        rad = math.radians(angle_deg)
        rx = px + RING_RADIUS * math.cos(rad)
        ry = py + RING_RADIUS * math.sin(rad)
        return (max(0, min(GRID_W - 1, int(rx // POINT))),
                max(0, min(GRID_H - 1, int(ry // POINT))))
    def _ring_valid(self, gx, gy, player, walls, blockers):
        if not self.can_place(gx, gy, self.dir, walls | SPRING_CELLS, blockers):
            return False
        sx, sy = gx * POINT + POINT // 2, gy * POINT + POINT // 2
        px, py = player.center()
        return line_of_sight(sx, sy, px, py, walls)
    def _choose_ring_point(self, player, others, walls, blockers):
        if self.ring_angle is not None:
            gx, gy = self._ring_cell(self.ring_angle, player)
            if self._ring_valid(gx, gy, player, walls, blockers):
                return (gx, gy)
            # 当前环点被砖/队友挡住：先在这个角度附近顺延找人，
            # 不整体重挑（整体重挑会让远处敌人看起来一直在调整绕路）
            for step in (15, 30, 45):
                a = (self.ring_angle + step) % 360
                gx, gy = self._ring_cell(a, player)
                if self._ring_valid(gx, gy, player, walls, blockers):
                    self.ring_angle = a
                    return (gx, gy)
            self.ring_angle = None
        def ally_d(gx, gy):
            return min((math.hypot(gx - o.gx, gy - o.gy)
                        for o in others if o is not self), default=99.0)
        cands = []
        px, py = player.gx, player.gy
        # 只有四个方向：上/下/左/右；优先离自己最近的可用点
        anchors = ((px + RING_CELLS, py, 0), (px - RING_CELLS, py, 180),
                   (px, py + RING_CELLS, 90), (px, py - RING_CELLS, 270))
        for gx, gy, ang in anchors:
            if 0 <= gx < GRID_W and 0 <= gy < GRID_H and \
                    self._ring_valid(gx, gy, player, walls, blockers):
                self_d = math.hypot(gx - self.gx, gy - self.gy)
                cands.append((self_d, -ally_d(gx, gy), gx, gy, ang))
        if cands:
            cands.sort(key=lambda c: (c[0], c[1]))
            self_d, neg_ally, gx, gy, ang = cands[0]
            self.ring_angle = ang
            self.ring_hold = RING_STABLE
            return (gx, gy)
        return None
    def _repel_dir(self, others):
        near = [o for o in others
                if o is not self and max(abs(o.gx - self.gx), abs(o.gy - self.gy)) <= ALLY_REPEL]
        if not near:
            return None
        o = min(near, key=lambda z: (z.gx - self.gx) ** 2 + (z.gy - self.gy) ** 2)
        dx, dy = self.gx - o.gx, self.gy - o.gy
        if abs(dx) >= abs(dy):
            return RIGHT if dx > 0 else LEFT
        return DOWN if dy > 0 else UP
    def _back_off_dir(self, player):
        dx, dy = self.gx - player.gx, self.gy - player.gy
        if dx == 0 and dy == 0:
            return None
        if abs(dx) >= abs(dy):
            return RIGHT if dx > 0 else LEFT
        return DOWN if dy > 0 else UP
    def _in_scout_cone(self, player):
        ex, ey = self.center()
        px, py = player.center()
        return angle_deg(self.dir, (px - ex, py - ey)) <= SCOUT_HALF
    def _see_player(self, player, walls):
        """射界：炮口正前方 3 格宽、SCOUT_R 长的直带。
        3 格宽 = 坦克自己的身宽，左右各放宽一格；带的中间被钢墙/边界挡住就看不见。
        360° 的警戒（ALERT_R）不在这里算，由 intel 负责。"""
        if (player.gx, player.gy) in GRASS_CELLS:
            return False
        ex, ey = self.center()
        px, py = player.center()
        dx, dy = px - ex, py - ey
        dist = math.hypot(dx, dy)
        if dist > SCOUT_R:
            return False
        if dist < 1e-6:
            return True
        rx, ry = self.dir
        if dx * rx + dy * ry <= 0:
            return False                    # 在炮口背后
        if abs(dx * ry - dy * rx) > 1.5 * POINT:
            return False                    # 偏出正前方 3 列
        return line_of_sight(ex, ey, px, py, walls)
    def _can_shoot(self, player, walls):
        ex, ey = self.center()
        px, py = player.center()
        if math.hypot(px - ex, py - ey) > ALERT_R:
            return False
        if not line_of_sight(ex, ey, px, py, walls):
            return False
        if angle_deg(self.dir, (px - ex, py - ey)) > FIRE_HALF:
            return False
        return True
    def _aim(self, tx, ty, walls, blockers):
        sx, sy = self.center()
        dx, dy = tx - sx, ty - sy
        if abs(dx) >= abs(dy) + AIM_MARGIN:
            want = RIGHT if dx > 0 else LEFT
        elif abs(dy) > abs(dx) + AIM_MARGIN:
            want = DOWN if dy > 0 else UP
        else:
            want = self.dir
        self.set_dir(want, walls | SPRING_CELLS, blockers)
    def _replan(self, target, walls, blockers, frame):
        blocked = set()
        for b in blockers:
            if b is self:
                continue
            blocked |= b.occupied_cells()
        if self.blocks_portals:
            blocked |= portal_cells()
        blocked |= SPRING_CELLS
        blocked |= set(MINE_CELLS)
        for c, until in list(self.avoid.items()):
            if until <= frame:
                del self.avoid[c]
            else:
                blocked.add(c)
        tx, ty = target
        if (tx, ty) in blocked or (tx, ty) not in FITS:
            # 追击点常常正好落在玩家（或队友）身上，吸附到附近可站立格，否则永远寻路失败
            best, best_d = None, 99
            for dx in range(-3, 4):
                for dy in range(-3, 4):
                    c = (tx + dx, ty + dy)
                    if c in FITS and c not in blocked:
                        d = abs(dx) + abs(dy)
                        if d < best_d:
                            best_d, best = d, c
            if best is None:
                self.fail_count += 1
                return False
            tx, ty = best
        path = astar(self.gx, self.gy, tx, ty, walls, blocked)
        self.last_astar_frame = frame
        if path is None:
            self.fail_count += 1
            return False
        self.fail_count = 0
        self.path = path
        return True
    def _try_step(self, d, walls, blockers, lights, frame):
        nxt = (self.gx + d[0], self.gy + d[1])
        narrow = passable_width(nxt, walls, d) <= 1
        if narrow and lights is not None:
            if nxt not in lights.lights:
                lights.add_temp(nxt)
            if not lights.can_enter(self, nxt, frame,
                                    priority=getattr(self, "light_priority", 2)):
                self.wait_light = True
                return "light"
        old = (self.gx, self.gy)
        ewalls = walls | SPRING_CELLS | set(MINE_CELLS)
        moved = self.slide(d, ewalls, blockers) or self.move(d, ewalls, blockers)
        if moved and lights is not None:
            lights.notify_enter(self, (self.gx, self.gy), frame,
                                priority=getattr(self, "light_priority", 2))
            lights.notify_leave(self, old, frame)
            if narrow:
                # 窄道：把前方 2 格一并预约，避免在出口处和对面顶死
                lights.reserve(self, (self.gx, self.gy), d, 2, frame)
        self.wait_light = False
        return "move" if moved else "blocked"
    def _follow_path(self, walls, blockers, lights, frame):
        if not self.path:
            return False
        nxt = self.path[1] if len(self.path) > 1 else self.path[0]
        dx, dy = nxt[0] - self.gx, nxt[1] - self.gy
        primary = (dx, dy) if (dx, dy) in DIRS else None
        if primary is not None:
            st = self._try_step(primary, walls, blockers, lights, frame)
            if st == "move":
                self.blocked_tick = 0
                self.blocked_dir = None
                if len(self.path) > 1:
                    self.path.pop(0)
                if len(self.path) <= 1:
                    self.path = []
                return True
            if st == "light":
                return False
            self.blocked_tick += 1
            if self.blocked_tick < 2:
                return False
            self.avoid[nxt] = frame + 120
            self.path = []
            self.blocked_tick = 0
            return False
        self.path = []
        return False
    def _break_oscillation(self, frame):
        """两步往返（A→B→A）时，把来回经过的格子短期拉黑，逼它换一条路。"""
        now = (self.gx, self.gy)
        for c in self.pos_hist[-3:]:
            if c != now:
                self.avoid[c] = frame + 150
        self.pos_hist = []
        self.path = []
        self.patrol_target = None
        self.idle_tick = 0
        self.ring_angle = None
        self.fail_count = 0
        self.last_astar_frame = -9999      # 下一帧立刻重新规划
        self.state = PATROL

    def _circle_target(self, player, walls):
        """沿封闭回路取下一个点；环上该点缺失（地形挤）就顺时针跳过，不原地反复试。"""
        ring = circle_ring(player, walls)
        if self.circle_slot is None:
            ang = math.degrees(math.atan2(self.gy - player.gy, self.gx - player.gx)) % 360
            self.circle_slot = int(round(ang / (360.0 / CIRCLE_POINTS))) % CIRCLE_POINTS
        for _ in range(CIRCLE_POINTS):
            pt = ring[self.circle_slot % CIRCLE_POINTS]
            if pt is not None:
                return pt
            self.circle_slot = (self.circle_slot + 1) % CIRCLE_POINTS
        return None

    def _circle_advance(self):
        if self.circle_slot is not None:
            self.circle_slot = (self.circle_slot + 1) % CIRCLE_POINTS

    def behave(self, player, walls, others, intel, lights, frame, chase=True):
        if getattr(self, "stun", 0) > 0:
            self.stun -= 1
            return None
        blockers = others + [player]
        if self.alert_cd > 0:
            self.alert_cd -= 1
        if self.idle_tick > 0:
            self.idle_tick -= 1
        if self.ring_hold > 0:
            self.ring_hold -= 1
        see = self._see_player(player, walls)
        if see:
            intel.see((player.gx, player.gy), frame, getattr(player, "vel", (0.0, 0.0)))
            self.last_known = (player.gx, player.gy)
            if self.react_left > 0:
                self.react_left -= 1
        elif not self._can_shoot(player, walls):
            # 炮口还没对准/被墙挡：重新计时；一旦炮口对上人，反应时间继续走
            self.react_left = ENEMY_REACTION
        target = None
        want_move = True
        if not see and intel.active and not intel.expired(frame):
            # 360° 警戒已经知道玩家在哪：先把炮口转过去。
            # 转过去之后才会落进“正前方 3 格”的射界里，才能瞄准开火。
            ex, ey = self.center()
            px, py = player.center()
            if math.hypot(px - ex, py - ey) <= ALERT_R and \
                    line_of_sight(ex, ey, px, py, walls):
                self._aim(px, py, walls, blockers)
        if see:
            self.engage_hold = 20
        elif self.engage_hold > 0:
            self.engage_hold -= 1
        if see and chase:
            self.state = ENGAGE
            self.circle_slot = None
            ring = self._choose_ring_point(player, others, walls, blockers)
            if ring is None:
                target = (player.gx, player.gy)
                near_ok = True
            else:
                target = ring
                near_ok = math.hypot(self.gx - target[0], self.gy - target[1]) <= 1
            if self.target != target:
                self.path = []
                self.last_astar_frame = frame - ASTAR_MIN_REFRESH
            px, py = player.center()
            self._aim(px, py, walls, blockers)
            ex, ey = self.center()
            dist = math.hypot(px - ex, py - ey)
            in_band = abs(dist - DESIRED_FIRE_DIST) <= FIRE_DIST_TOL
            if in_band:
                near_ok = True
            self._band, self._dist = in_band, dist
            arrived = in_band and near_ok
            if near_ok and not in_band:
                # 站在环形点旁但距离不理想：先稳住开枪；憋 0.75 秒仍不合适就允许挪动调整
                self.band_wait += 1
                if self.band_wait >= 45:
                    self.band_wait = 0
                    self.ring_angle = None
                    want_move = True
                else:
                    want_move = False
            elif self.parked:
                self.band_wait = 0
                want_move = (not arrived or
                             dist > DESIRED_FIRE_DIST + FIRE_DIST_TOL + PARK_HYST or
                             dist < DESIRED_FIRE_DIST - FIRE_DIST_TOL - PARK_HYST)
            else:
                self.band_wait = 0
                want_move = not arrived
            self.parked = not want_move
        elif (not chase) and (see or (intel.active and not intel.expired(frame)
                                     and self.alert_cd <= 0)):
            # 名额已满：在玩家外围沿封闭回路绕大圈。
            # A* 只负责相邻环点之间绕墙/避死角，不规划全局路线，也不在原地反复试。
            self.state = CIRCLE
            self.ring_angle = None
            self.parked = False
            target = self._circle_target(player, walls)
            if target is not None and math.hypot(target[0] - self.gx,
                                                 target[1] - self.gy) < 1.2:
                self._circle_advance()
                target = self._circle_target(player, walls)
            if target is not None and math.hypot(self.gx - player.gx,
                                                 self.gy - player.gy) <= CIRCLE_INNER:
                # 已经踏进近身隔离带：立刻换下一个环点，把位置让给瞄准的队友
                self._circle_advance()
                target = self._circle_target(player, walls)
            if target is None:
                self.state = PATROL
                self.idle_tick = max(self.idle_tick, 12)
        elif self.engage_hold > 0 and self.state == ENGAGE:
            # 刚脱离视野：原地稳住一小会儿，别立刻掉头去追情报点。
            # 注意切回 ALERT：这一帧已经没有名额了，不能再计入“同时在瞄准”的人数。
            self.state = ALERT
            self.parked = True
            want_move = False
            target = None
        elif intel.active and not intel.expired(frame) and chase and self.alert_cd <= 0:
            self.state = ALERT
            self.ring_angle = None
            self.parked = False
            target = intel.chase_point()
            if math.hypot(target[0] - self.gx, target[1] - self.gy) < 1.2:
                self.last_known = target
                self.state = PATROL
                self.path = []
                self.patrol_target = None
                self.alert_cd = 20
                self.idle_tick = max(self.idle_tick, 12)
                target = None
        else:
            if intel.expired(frame):
                intel.invalidate()
            self.state = PATROL
            self.ring_angle = None
            self.parked = False
            if self.idle_tick > 0:
                target = None
            elif self.patrol_target is None:
                self.patrol_target = self._new_patrol(walls, blockers, others, self.last_known)
                target = self.patrol_target
            else:
                target = self.patrol_target
                if math.hypot(target[0] - self.gx, target[1] - self.gy) < 1.2:
                    self.patrol_target = None
                    self.idle_tick = 15
                    target = None
        if self.fail_count >= FAIL_LIMIT:
            self.fail_count = 0
            self.path = []
            self.patrol_target = None
            self.last_astar_frame = -9999
            if self.state == CIRCLE:
                # 这一段走不通（墙/砖/弹簧）：跳过它，顺延到下一个环点
                self._circle_advance()
                target = self._circle_target(player, walls)
                if target is None:
                    self.state = PATROL
                    self.idle_tick = max(self.idle_tick, 12)
            else:
                self.idle_tick = max(self.idle_tick, 12)
                target = None
                self.state = PATROL
        self.target = target
        # 红绿灯优先级：追捕者 > 绕圈 > 巡逻
        self.light_priority = (0 if self.state == ENGAGE else
                               1 if self.state == CIRCLE else 2)
        if self.state != ENGAGE and target is not None:
            need = (not self.path or frame - self.last_astar_frame >= ASTAR_MIN_REFRESH)
            if need:
                self._replan(target, walls, blockers, frame)
        self.move_tick += 1
        moved = False
        if self.commit_tick > 0:
            self.commit_tick -= 1
        _mi = dev_interval(self.move_interval, "enemy_speed")
        if (self.gx, self.gy) in MUD_CELLS:
            _mi *= MUD_SLOW
        if self.move_tick >= _mi:
            self.move_tick = 0
            if want_move and target is not None:
                if self.state == ENGAGE:
                    if not self._band:
                        if not self.path or frame - self.last_astar_frame >= ASTAR_MIN_REFRESH:
                            self._replan(target, walls, blockers, frame)
                        if self.path:
                            moved = self._follow_path(walls, blockers, lights, frame)
                    if not moved:
                        dirs = self._pref_dirs(*target)
                        rep = self._repel_dir(others)
                        if rep is not None and rep in dirs:
                            dirs.remove(rep)
                            dirs.insert(0, rep)
                        if self.commit_tick > 0 and self.commit_dir in dirs:
                            dirs.remove(self.commit_dir)
                            dirs.insert(0, self.commit_dir)
                        # 最近被墙/砖挡住的方向，禁止立刻反着退回去（否则会在两格间来回抖），
                        # 逼它先走垂直方向绕开障碍
                        if self.blocked_dir is not None and frame < self.blocked_until:
                            opp = (-self.blocked_dir[0], -self.blocked_dir[1])
                            if opp in dirs:
                                dirs.remove(opp)
                        elif self.blocked_dir is not None:
                            self.blocked_dir = None
                        if self.stuck_tick >= 6:
                            random.shuffle(dirs)
                        # 近期被判定为“来回抖”的格子，尽量放到最后再试
                        dirs.sort(key=lambda d: 1 if (self.gx + d[0], self.gy + d[1]) in self.avoid
                                  and self.avoid[(self.gx + d[0], self.gy + d[1])] > frame else 0)
                        for d in dirs:
                            res = self._try_step(d, walls, blockers, lights, frame)
                            if res == "move":
                                moved = True
                                self.commit_dir = d
                                self.commit_tick = MOVE_COMMIT
                                if d == self.blocked_dir:
                                    self.blocked_dir = None
                                break
                            if res == "blocked":
                                self.blocked_dir = d
                                self.blocked_until = frame + 60
                else:
                    rep = self._repel_dir(others)
                    if rep is not None and \
                            self._try_step(rep, walls, blockers, lights, frame) == "move":
                        moved = True
                    else:
                        moved = self._follow_path(walls, blockers, lights, frame)
        now = (self.gx, self.gy)
        # 泥沼里等待移动冷却（move_tick>0）不算卡住：否则在泥里每等一次就误判成抖动
        if self.wait_light or self.blocked_tick > 0 or self.parked or self.move_tick > 0:
            self.stuck_tick = 0
        else:
            self.stuck_tick = 0 if (moved or now != self.last_pos) else self.stuck_tick + 1
        self.last_pos = now
        if not self.pos_hist or self.pos_hist[-1] != now:
            self.pos_hist.append(now)
            if len(self.pos_hist) > 20:
                del self.pos_hist[0]
        if len(self.pos_hist) >= 4 and self.pos_hist[-1] == self.pos_hist[-3] \
                and self.pos_hist[-2] != self.pos_hist[-1]:
            # 两步往返（A→B→A）：判定为原地抖动，立刻站定并放弃当前追击
            was_alert = self.state == ALERT
            self.alert_cd = 90 if was_alert else 20
            self._break_oscillation(frame)
        if len(self.pos_hist) >= 18:
            xs = [p[0] for p in self.pos_hist]
            ys = [p[1] for p in self.pos_hist]
            if max(xs) - min(xs) <= 1 and max(ys) - min(ys) <= 1:
                was_alert = self.state == ALERT
                self.alert_cd = 90 if was_alert else 20
                self._break_oscillation(frame)
        if self.state == ENGAGE:
            self.route_tick = 0 if (moved or self._band) else self.route_tick + 1
        else:
            self.route_tick = 0
        # 站在射击距离上却一直打不出去（例如炮口对着墙、转不过来）：别站桩，换个环形点
        if self.state == ENGAGE and self._band and self.parked and not self._can_shoot(player, walls):
            self.no_shoot_tick += 1
        else:
            self.no_shoot_tick = 0
        if self.no_shoot_tick >= 75:
            self.no_shoot_tick = 0
            self.ring_angle = None
            self.parked = False
            self.band_wait = 45
            self.path = []
        # 长时间停在同一个格子（又不是主动站桩）：放弃当前路线，重新找角度接近
        if now == self.stall_cell:
            self.stall_frames += 1
        else:
            self.stall_cell = now
            self.stall_frames = 0
        if self.stall_frames >= 240 and self.state in (ENGAGE, ALERT, CIRCLE) \
                and not self.parked and not self._band:
            self.stall_frames = 0
            self.path = []
            self.patrol_target = None
            self.idle_tick = 0
            self.ring_angle = None
            self.last_astar_frame = -9999
            self.pos_hist = []
            if self.state == CIRCLE:
                self._circle_advance()
        if self.stuck_tick >= STUCK_LIMIT:
            self.stuck_tick = 0
            self.path = []
            self.fail_count = 0
            moved_out = False
            away = self._back_off_dir(player)
            rest = [d for d in DIRS if d != away]
            random.shuffle(rest)
            order = ([away] if away is not None else []) + rest
            for d in order:
                if self._try_step(d, walls, blockers, lights, frame) == "move":
                    moved_out = True
                    break
            if self.state == PATROL:
                self.patrol_target = self._new_patrol(walls, blockers, others)
            elif self.state == ENGAGE:
                self.ring_angle = None
                if moved_out:
                    self.jam_tick = 0
                else:
                    self.jam_tick += 1
                    if self.jam_tick >= 2:
                        self.jam_tick = 0
                        intel.invalidate()
                        self.state = PATROL
                        self.patrol_target = self._new_patrol(walls, blockers, others)
        bullet = None
        if self._can_shoot(player, walls) and self.react_left <= 0:
            self.fire_cd -= DEV_MULT.get("enemy_fire", 1.0)
            if self.fire_cd <= 0:
                tx, ty = self.tip()
                bullet = Bullet(tx, ty, self.dir, False)
                self.fire_cd = random.randint(*ENEMY_FIRE_RANGE)
        return bullet

class Bullet:
    def __init__(self, x, y, d, is_player, aim=None, bounces=0, radius=6):
        self.x, self.y = x, y
        self.dir = d
        self.is_player = is_player
        self.alive = True
        self.bounces = bounces
        self.radius = radius
        self.homing = False
        self.target = None
        self.bounced = False
        self.portal_cd = 0
        spd = BULLET_SPEED if is_player else ENEMY_BULLET_SPEED
        self.vx, self.vy = d[0] * spd, d[1] * spd
        if aim is not None:
            n = math.hypot(aim[0], aim[1])
            if n > 0:
                self.vx = aim[0] / n * spd
                self.vy = aim[1] / n * spd
    @property
    def bouncy(self):
        return self.bounces > 0
    def update(self):
        if self.homing:
            # 追踪弹飞出后自己寻找离子弹最近的存活敌人（每帧重新选）
            cand = [e for e in HOMING_TARGETS if getattr(e, "hp", 0) > 0]
            if cand:
                self.target = min(cand, key=lambda e: (e.center()[0] - self.x) ** 2
                                  + (e.center()[1] - self.y) ** 2)
            if self.target is not None and getattr(self.target, "hp", 0) > 0:
                tc = self.target.center()
                dx, dy = tc[0] - self.x, tc[1] - self.y
                n = math.hypot(dx, dy)
                if n > 1e-3:
                    self.vx, self.vy = dx / n * BULLET_SPEED, dy / n * BULLET_SPEED
        _sp = 1.0 if self.is_player else ENEMY_BULLET_SLOW
        self.x += self.vx * _sp
        self.y += self.vy * _sp
        if self.bouncy:
            if self.x < 0 or self.x > GAME_W:
                self.vx = -self.vx
                self.x = max(0, min(GAME_W, self.x))
                self.bounces -= 1
            if self.y < 0 or self.y > GAME_H:
                self.vy = -self.vy
                self.y = max(0, min(GAME_H, self.y))
                self.bounces -= 1
            if self.bounces <= 0:
                self.alive = False
        else:
            if not (-POINT <= self.x <= GAME_W + POINT and
                    -POINT <= self.y <= GAME_H + POINT):
                self.alive = False
    def rect(self):
        r = self.radius
        return (self.x - r, self.y - r, r * 2, r * 2)
    def draw(self, surface):
        c = COLOR_PLAYER_BULLET if self.is_player else COLOR_ENEMY_BULLET
        x, y = round(self.x), round(self.y)
        if self.homing:
            pygame.draw.circle(surface, (255, 150, 70), (x, y), 6)
            pygame.draw.circle(surface, (255, 236, 200), (x, y), 3)
            return
        if self.bouncy:
            pygame.draw.circle(surface, shade(c, 0.55), (x, y), self.radius + 3)
            pygame.draw.circle(surface, c, (x, y), self.radius)
            pygame.draw.circle(surface, (255, 255, 255), (x - 1, y - 1), 2)
            if FONT_SMALL is not None:
                label = FONT_SMALL.render(str(self.bounces), True, (20, 20, 20))
                surface.blit(label, label.get_rect(center=(x, y)))
        else:
            pygame.draw.circle(surface, shade(c, 0.55), (x, y), 5)
            pygame.draw.circle(surface, c, (x, y), 3)
            pygame.draw.circle(surface, (255, 255, 255), (x - 1, y - 1), 1)

PU_KINDS = ("heal", "shield", "rapid", "double")
PU_COLOR = {"heal": COLOR_PU_HEAL, "shield": COLOR_PU_SHIELD,
            "rapid": COLOR_PU_RAPID, "double": COLOR_PU_DOUBLE}
PU_WEIGHTS = (2, 3, 5, 3)
class Powerup:
    def __init__(self, gx, gy, kind):
        self.gx, self.gy = gx, gy
        self.kind = kind
        self.alive = True
    def rect(self):
        return (self.gx * POINT + 3, self.gy * POINT + 3, POINT - 6, POINT - 6)
    def center(self):
        return (self.gx * POINT + POINT // 2, self.gy * POINT + POINT // 2)
    def draw(self, surface):
        x, y, w, h = self.rect()
        col = PU_COLOR[self.kind]
        pygame.draw.rect(surface, shade(col, 0.5), (x - 1, y - 1, w + 2, h + 2), border_radius=6)
        pygame.draw.rect(surface, col, (x, y, w, h), border_radius=5)
        pygame.draw.rect(surface, (74, 78, 108), (x + 2, y + 2, w - 4, h - 4), border_radius=4)
        cx, cy = self.center()
        if self.kind == "heal":
            pygame.draw.line(surface, (255, 255, 255), (cx - 4, cy), (cx + 4, cy), 2)
            pygame.draw.line(surface, (255, 255, 255), (cx, cy - 4), (cx, cy + 4), 2)
        elif self.kind == "shield":
            pygame.draw.polygon(surface, (255, 255, 255),
                                [(cx, cy - 5), (cx + 5, cy), (cx, cy + 5), (cx - 5, cy)])
        elif self.kind == "rapid":
            pygame.draw.line(surface, (255, 255, 255), (cx - 4, cy - 3), (cx, cy), 2)
            pygame.draw.line(surface, (255, 255, 255), (cx, cy), (cx + 4, cy - 3), 2)
        else:
            if FONT_SMALL is not None:
                label = FONT_SMALL.render("×2", True, (255, 255, 255))
                surface.blit(label, label.get_rect(center=(cx, cy)))

def cell_free(gx, gy, walls, units):
    if not (0 <= gx < GRID_W and 0 <= gy < GRID_H) or (gx, gy) in walls:
        return False
    # 道具不落在任何特殊地形上（草丛/泥沼/水面/尖刺/地雷/炸药桶/弹簧板）
    if ((gx, gy) in WATER_CELLS or (gx, gy) in MUD_CELLS or (gx, gy) in GRASS_CELLS
            or (gx, gy) in SPIKE_CELLS or (gx, gy) in MINE_CELLS
            or (gx, gy) in BARREL_CELLS or (gx, gy) in SPRING_PAD_OF):
        return False
    if any((gx, gy) in p.cells() for p in PORTAL_LIST):
        return False
    for u in units:
        if (gx, gy) in u.occupied_cells():
            return False
    return True

def tank_bounds(unit):
    rs = unit.rect_list()
    x = min(r[0] for r in rs)
    y = min(r[1] for r in rs)
    x2 = max(r[0] + r[2] for r in rs)
    y2 = max(r[1] + r[3] for r in rs)
    return pygame.Rect(x, y, x2 - x, y2 - y)

def build_spawn_anchors():
    return [
        (6, 6),
        (GRID_W - 7, 6),
        (6, GRID_H - 7),
        (GRID_W - 7, GRID_H - 7),
    ]

def anchor_free(raw, walls, used, blockers):
    best, best_score = None, -1
    for r in range(0, 9):
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                pt = (raw[0] + dx, raw[1] + dy)
                if not (0 <= pt[0] < GRID_W and 0 <= pt[1] < GRID_H):
                    continue
                if pt in walls or pt in used:
                    continue
                t = Enemy(pt[0], pt[1])
                if not t.can_place(pt[0], pt[1], UP, walls, blockers):
                    continue
                free_nbr = sum((pt[0] + d[0], pt[1] + d[1]) not in walls for d in DIRS)
                if free_nbr > best_score:
                    best_score, best = free_nbr, pt
    return best

# 传送门 3×3 共9格
class Portal:
    SIZE = 3
    def __init__(self, gx, gy, pair, color):
        self.gx, self.gy = gx, gy
        self.pair = pair
        self.color = color
        self.cd = 0
    def cells(self):
        return {(self.gx + dx, self.gy + dy)
                for dx in range(self.SIZE) for dy in range(self.SIZE)}
    def rect(self):
        return pygame.Rect(self.gx * POINT, self.gy * POINT,
                            self.SIZE * POINT, self.SIZE * POINT)
    def center(self):
        return self.rect().center
    def center_cell(self):
        return (self.gx + self.SIZE // 2, self.gy + self.SIZE // 2)
    def draw(self, surface, frame=0):
        r = self.rect()
        pygame.draw.rect(surface, self.color, r, 3, border_radius=8)
        inner = r.inflate(-12, -12)
        pygame.draw.rect(surface, (18, 20, 30), inner, border_radius=6)
        cx, cy = self.center()
        ang = frame / 12
        for k in range(3):
            a = ang + k * 2 * math.pi / 3
            px = cx + math.cos(a) * 7
            py = cy + math.sin(a) * 7
            pygame.draw.circle(surface, self.color, (round(px), round(py)), 2)
        pygame.draw.circle(surface, (255, 255, 255), (cx, cy), 2)

def _portal_block_free(gx, gy, walls, blocked):
    for dx in range(Portal.SIZE):
        for dy in range(Portal.SIZE):
            c = (gx + dx, gy + dy)
            if not (0 <= c[0] < GRID_W and 0 <= c[1] < GRID_H):
                return False
            if c in walls or c in blocked:
                return False
    return True

def place_portals(walls, blocked):
    blocks = [(x, y) for x in range(GRID_W - 2) for y in range(GRID_H - 2)
              if _portal_block_free(x, y, walls, blocked)]
    random.shuffle(blocks)
    picked = []
    for b in blocks:
        if len(picked) >= PORTAL_PAIRS * 2:
            break
        far = all(abs(b[0] - q[0]) >= 10 and abs(b[1] - q[1]) >= 10 for q in picked)
        no_overlap = not any(abs(b[0] - q[0]) < 3 and abs(b[1] - q[1]) < 3 for q in picked)
        if far and no_overlap:
            picked.append(b)
    portals = []
    for i in range(PORTAL_PAIRS):
        if 2 * i + 1 >= len(picked):
            break
        col = PORTAL_COLORS[i % len(PORTAL_COLORS)]
        portals.append(Portal(*picked[2 * i], i, col))
        portals.append(Portal(*picked[2 * i + 1], i, col))
    return portals

def place_springs(walls, blocked, count=None, avoid=None):
    """在空地上放 3x3 的地面弹簧板：一块板一个固定朝向，板与板之间留出间隔。
    放置限定：
      1) 整块板与地图边缘至少隔 2 格；
      2) 不压墙、特殊地形/传送门/出生点（blocked），且不进入出生点周围 ±3 格（avoid）；
      3) 所选朝向的落点带（板 9 个入口各飞 8 格后的 3x3 落点）必须全部可站，
         且不与别的弹簧板或其落点带重叠；中间是否隔墙不管（允许隔墙飞）。"""
    if count is None:
        count = random.randint(3, 5)
    size = 3
    margin = 2
    avoid = avoid or set()

    def band_cells(cell, d):
        if d == RIGHT:
            return [(cell[0] + SPRING_RANGE + k, cell[1] + j)
                    for j in range(size) for k in range(size)]
        if d == LEFT:
            return [(cell[0] + 2 - SPRING_RANGE - k, cell[1] + j)
                    for j in range(size) for k in range(size)]
        if d == DOWN:
            return [(cell[0] + i, cell[1] + SPRING_RANGE + k)
                    for i in range(size) for k in range(size)]
        return [(cell[0] + i, cell[1] + 2 - SPRING_RANGE - k)
                for i in range(size) for k in range(size)]

    def landing_ok(cell, d, used_bands):
        """落点带：整块板 9 个入口各自飞 8 格后的落点 (共 3x3) 必须全部可站，中间是否隔墙不管。"""
        band = band_cells(cell, d)
        if any(c in used_bands for c in band):
            return False
        pad_cells = [(cell[0] + i, cell[1] + j) for i in range(size) for j in range(size)]
        if any(c in used_bands for c in pad_cells):
            return False
        for c in band:
            if not (0 <= c[0] < GRID_W and 0 <= c[1] < GRID_H):
                return False
            if not center_fits(c[0], c[1], walls):
                return False
            if c in SPRING_PAD_OF:
                return False
        return True

    free = [(x, y) for x in range(margin, GRID_W - size - margin + 1)
            for y in range(margin, GRID_H - size - margin + 1)
            if all((x + dx, y + dy) not in walls and (x + dx, y + dy) not in blocked
                   and (x + dx, y + dy) not in avoid
                   for dx in range(size) for dy in range(size))]
    random.shuffle(free)
    dirs = (UP, DOWN, LEFT, RIGHT)
    pads = []
    used_bands = set()
    for cell in free:
        if len(pads) >= count:
            break
        if any(abs(cell[0] - q[0]) <= size and abs(cell[1] - q[1]) <= size for q in pads):
            continue
        if any((cell[0] + dx, cell[1] + dy) in SPRING_PAD_OF
               for dx in range(size) for dy in range(size)):
            continue
        good = [d for d in dirs if landing_ok(cell, d, used_bands)]
        if not good:
            continue
        pads.append(cell)
        d = random.choice(good)
        used_bands |= set(band_cells(cell, d))
        SPRING_PADS[cell] = d
        for dx in range(size):
            for dy in range(size):
                c = (cell[0] + dx, cell[1] + dy)
                SPRING_DIRS[c] = d
                SPRING_PAD_OF[c] = cell
    cells = set()
    for q in pads:
        for dx in range(size):
            for dy in range(size):
                cells.add((q[0] + dx, q[1] + dy))
    return cells


def spring_launch(actor, walls, blockers, frame):
    """踩到地面弹簧：沿弹簧固定朝向飞 8 格（可越过中间的墙/障碍），只判断落地点是否可站；落地砸到单位扣 1 血。"""
    cell = (actor.gx, actor.gy)
    d = SPRING_DIRS.get(cell)
    if d is None:
        return False
    pad = SPRING_PAD_OF.get(cell, cell)
    if frame < SPRING_READY.get(pad, 0):
        return False
    landing = (cell[0] + d[0] * SPRING_RANGE, cell[1] + d[1] * SPRING_RANGE)
    if not (0 <= landing[0] < GRID_W and 0 <= landing[1] < GRID_H):
        return False
    if not center_fits(landing[0], landing[1], walls) or landing in SPRING_CELLS:
        return False
    SPRING_READY[pad] = frame + SPRING_COOL
    sfx_play("spring", 0.8)
    start = (actor.gx, actor.gy)
    actor.jump = {"fx": (start[0] + 0.5) * POINT, "fy": (start[1] + 0.5) * POINT,
                  "tx": (landing[0] + 0.5) * POINT, "ty": (landing[1] + 0.5) * POINT,
                  "t": 0, "dur": 12}
    actor.gx, actor.gy = landing
    actor.dir = d
    for other in blockers:
        if other is actor:
            continue
        if landing in other.occupied_cells():
            if hasattr(other, "take_hit"):
                other.take_hit(False)
            else:
                other.hp -= 1
    return True



# ===================== 新地图元素 =====================

def place_elements(walls, blocked, player, enemies, stage, pcells):
    """生成 草丛 / 泥沼 / 水面 / 尖刺 / 地雷 / 炸药桶。
    除砖墙外的新元素都以矩形片成片出现；同一元素的不同片互不相邻；避开出生点与传送门。"""
    GRASS_CELLS.clear(); MUD_CELLS.clear(); WATER_CELLS.clear()
    SPIKE_CELLS.clear(); MINE_CELLS.clear(); BARREL_CELLS.clear(); BARREL_FUSE.clear(); BARREL_HITS.clear()
    BARREL_PADS.clear(); BARREL_PAD_OF.clear(); EXPLOSIONS.clear()
    if stage >= 4:
        picks = set(random.sample(SPECIAL_KINDS, 3))
        STAGE_PICKS[stage] = [k for k in SPECIAL_KINDS if k in picks]
    else:
        picks = set(SPECIAL_KINDS)
    safe = set()
    for u in [player] + list(enemies):
        for dx in range(-3, 4):
            for dy in range(-3, 4):
                if abs(dx) + abs(dy) <= 4:
                    safe.add((u.gx + dx, u.gy + dy))
    for p in PORTAL_LIST:
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                safe.add((p.gx + dx, p.gy + dy))
    used = set(SPRING_CELLS) | set(blocked) | set(pcells) | safe

    def free(c):
        return (0 <= c[0] < GRID_W and 0 <= c[1] < GRID_H
                and c not in walls and c not in used)

    def fits_now():
        return {(x, y) for x in range(GRID_W) for y in range(GRID_H)
                if center_fits(x, y, walls)}

    def place_rect(w, h, same_set, avoid_adj=True, max_tries=300):
        """放一个 w×h 的矩形片；要求片内全空、不贴同类已放片。返回格列表或 None。"""
        for _ in range(max_tries):
            x = random.randint(1, max(1, GRID_W - w - 1))
            y = random.randint(1, max(1, GRID_H - h - 1))
            cells = [(x + i, y + j) for i in range(w) for j in range(h)]
            if not all(free(c) for c in cells):
                continue
            if avoid_adj and any((c[0] + dx, c[1] + dy) in same_set
                                 for c in cells for dx, dy in DIRS):
                continue
            return cells
        return None

    def connected_after(water):
        prev = set(WATER_CELLS)
        WATER_CELLS.update(water)
        f = fits_now()
        start = (player.gx, player.gy)
        ok = start in f
        if ok:
            seen = {start}
            stack = [start]
            while stack:
                cx0, cy0 = stack.pop()
                for dx, dy in DIRS:
                    n = (cx0 + dx, cy0 + dy)
                    if n in f and n not in seen:
                        seen.add(n); stack.append(n)
            ok = all((e.gx, e.gy) in seen for e in enemies)
        WATER_CELLS.clear(); WATER_CELLS.update(prev)
        return ok

    def add_patch(cells, target_set, value=None):
        for c in cells:
            if isinstance(target_set, dict):
                target_set[c] = value
            else:
                target_set.add(c)
            used.add(c)

    rect_sizes = {
        "grass": [(3, 3), (4, 2), (2, 4), (4, 3), (3, 4)],
        "mud": [(2, 2), (3, 2), (2, 3), (3, 3), (4, 2)],
        "water": [(2, 2), (3, 2), (2, 3), (3, 3), (4, 2)],
        "spike": [(3, 1), (4, 1), (5, 1), (1, 3), (1, 4), (1, 5)],
        "mine": [(2, 2), (3, 1), (1, 3), (3, 2)],
        "barrel": [(2, 1), (3, 1), (1, 2), (1, 3), (2, 2)],
    }

    # 水面：矩形片，保证连通
    for _ in range(random.randint(2, 3) if "water" in picks else 0):
        for _try in range(40):
            w, h = random.choice(rect_sizes["water"])
            cells = place_rect(w, h, WATER_CELLS)
            if cells is None or not connected_after(cells):
                continue
            add_patch(cells, WATER_CELLS)
            break

    # 草丛：矩形片 6~12 格
    for _ in range(random.randint(3, 5) if "grass" in picks else 0):
        for _try in range(40):
            w, h = random.choice(rect_sizes["grass"])
            cells = place_rect(w, h, GRASS_CELLS)
            if cells is None:
                continue
            add_patch(cells, GRASS_CELLS)
            break

    # 泥沼：矩形片 4~9 格
    for _ in range(random.randint(2, 4) if "mud" in picks else 0):
        for _try in range(40):
            w, h = random.choice(rect_sizes["mud"])
            cells = place_rect(w, h, MUD_CELLS)
            if cells is None:
                continue
            add_patch(cells, MUD_CELLS)
            break

    # 尖刺：长条矩形 3~5 格
    for _ in range(random.randint(1, 3) if "spike" in picks else 0):
        for _try in range(40):
            w, h = random.choice(rect_sizes["spike"])
            cells = place_rect(w, h, SPIKE_CELLS)
            if cells is None:
                continue
            phase = random.choice((0, 60))
            add_patch(cells, SPIKE_CELLS, value=phase)
            break

    # 地雷：矩形片 3~6 格
    for _ in range(random.randint(1, 2) if "mine" in picks else 0):
        for _try in range(40):
            w, h = random.choice(rect_sizes["mine"])
            cells = place_rect(w, h, MINE_CELLS)
            if cells is None:
                continue
            add_patch(cells, MINE_CELLS)
            break

    # 炸药桶：矩形片 2~4 格
    for _ in range(random.randint(1, 2) if "barrel" in picks else 0):
        for _try in range(40):
            w, h = random.choice(rect_sizes["barrel"])
            cells = place_rect(w, h, BARREL_CELLS)
            if cells is None:
                continue
            add_patch(cells, BARREL_CELLS)
            break


def spike_extended(c, frame):
    return ((frame + SPIKE_CELLS.get(c, 0)) // 120) % 2 == 0


def trigger_traps(actor, frame, walls, enemies, player, is_player):
    """车身任意一格压到尖刺/地雷就触发（尖刺按定时伸缩，伸出时才伤人）。"""
    # 只要车身外框（含四个边角）碰到尖刺/地雷就算
    hcells = {(actor.gx + dx, actor.gy + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    if getattr(actor, "spike_cd", 0) <= 0:
        for c in hcells:
            if c in SPIKE_CELLS and spike_extended(c, frame):
                actor.spike_cd = 45
                if is_player:
                    if not actor.take_hit(False):
                        break
                else:
                    if actor.hp > 0:
                        actor.hp -= 1
                actor.stun = 18
                sfx_play("spike", 0.85)
                break
    for c in hcells:
        if c in MINE_CELLS and MINE_CELLS[c] is None:
            MINE_CELLS[c] = frame + 60
            sfx_play("click", 0.7)


def barrel_drop_free(cx, cy, walls, player, enemies, powerups):
    """空投位置（3×3 火药桶左上角）：中央区域、整块 3×3 无地形/道具/坦克。"""
    if not (8 <= cx <= 49 and 4 <= cy <= 36):
        return False
    cells = {(cx + dx, cy + dy) for dx in range(3) for dy in range(3)}
    for c in cells:
        if (c in walls or c in WATER_CELLS or c in GRASS_CELLS or c in MUD_CELLS
                or c in SPIKE_CELLS or c in MINE_CELLS or c in BARREL_CELLS
                or c in SPRING_PAD_OF):
            return False
        for p in PORTAL_LIST:
            if c in p.cells():
                return False
        for pu in powerups:
            if c == (pu.gx, pu.gy):
                return False
    for t in ([player] if player is not None else []) + list(enemies):
        if t is None or getattr(t, "hp", 1) <= 0:
            continue
        if abs(t.gx - (cx + 1)) <= 4 and abs(t.gy - (cy + 1)) <= 4:
            return False
    return True


def pick_barrel_drop_cell(walls, player, enemies, powerups):
    cands = [(x, y) for x in range(8, 50) for y in range(4, 37)]
    random.shuffle(cands)
    for c in cands:
        if barrel_drop_free(c[0], c[1], walls, player, enemies, powerups):
            return c
    return None


def invuln_ram_kills(player, enemies):
    """无敌帧生效时，与玩家车身重叠的敌人列表（用于撞伤/撞死）。"""
    if not player.skill_active("invuln"):
        return []
    pcells = player.occupied_cells()
    return [e for e in enemies if e.hp > 0 and (pcells & e.occupied_cells())]


def fire_laser(player, frame, walls, enemies):
    """贯穿激光：沿玩家朝向射出，打碎砖块、引爆路径上的炸药桶、命中路径上的敌人。返回被命中的敌人列表。"""
    dx, dy = player.dir
    cx, cy = player.center()
    gx, gy = int(cx // POINT), int(cy // POINT)
    cells = []
    x, y = gx + dx, gy + dy
    while 0 <= x < GRID_W and 0 <= y < GRID_H:
        cells.append((x, y))
        if (x, y) in STEEL_CELLS or (x, y) in BARREL_CELLS:
            break
        x += dx
        y += dy
    if not cells:
        return []
    ex = cells[-1][0] * POINT + POINT // 2
    ey = cells[-1][1] * POINT + POINT // 2
    BEAMS.append([cx, cy, ex, ey, 12, frame])
    cset = set(cells)
    bricks = [c for c in cells if c in BRICK_CELLS]
    if bricks:
        break_bricks(bricks, walls, BRICK_CELLS)
    for c in cells:
        if c in BARREL_CELLS:
            hit_barrel_cell(c, frame)
    hit = []
    for e in enemies:
        if e.hp > 0 and (cset & e.occupied_cells()):
            hit.append(e)
    return hit


def explode_cell(cx, cy, frame, walls, enemies, player, _seen=None, cross_radius=None):
    """爆炸：地雷 3×3；炸药桶十字（四方向各延伸 5 格）。伤敌我、炸砖、连锁。"""
    if _seen is None:
        _seen = set()
    if (cx, cy) in _seen:
        return
    _seen.add((cx, cy))
    if cross_radius:
        # 宽度 3 的十字：横向 3 行、纵向 3 列，四方向各延伸 cross_radius 格
        cells = {(cx + dx, cy + dy) for dx in range(-cross_radius, cross_radius + 1)
                 for dy in (-1, 0, 1)}
        cells |= {(cx + dx, cy + dy) for dy in range(-cross_radius, cross_radius + 1)
                  for dx in (-1, 0, 1)}
    else:
        cells = {(cx + dx, cy + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    EXPLOSIONS.append([cx, cy, frame, cells])
    sfx_play("boom", 0.9)
    bks = [c for c in cells if c in BRICK_CELLS]
    if bks:
        break_bricks(bks, walls, BRICK_CELLS)
    for t, is_p in [(player, True)] + [(e, False) for e in enemies]:
        if t is None:
            continue
        if is_p:
            if t.hp > 0 and ((t.gx, t.gy) in cells or t.occupied_cells() & cells):
                t.take_hit(False)
        else:
            if t.hp > 0 and (t.occupied_cells() & cells):
                t.hp -= 1
    for c in list(MINE_CELLS):
        if c in cells and c != (cx, cy):
            MINE_CELLS.pop(c, None)
            explode_cell(c[0], c[1], frame, walls, enemies, player, _seen)
    _hit_pads = {BARREL_PAD_OF[c] for c in cells if c in BARREL_PAD_OF}
    for _bp in _hit_pads:
        if _bp is None:
            continue
        _remove_barrel_pad(_bp)
        _ctr = (_bp[0] + 1, _bp[1] + 1)
        if _ctr != (cx, cy):
            explode_cell(_ctr[0], _ctr[1], frame, walls, enemies, player, _seen,
                         cross_radius=BARREL_BLAST_RADIUS)


def hit_barrel_cell(cell, frame):
    """子弹打到炸药桶的某一格：累计命中，第 3 次点燃倒计时。"""
    pad = BARREL_PAD_OF.get(cell)
    if pad is None:
        return False
    if pad not in BARREL_FUSE:
        h = BARREL_HITS.get(pad, 0) + 1
        if h >= 3:
            BARREL_FUSE[pad] = frame + BARREL_FUSE_FRAMES
        else:
            BARREL_HITS[pad] = h
    return True


def tick_barrels(frame, walls, enemies, player):
    """引信到期的炸药桶爆炸（3×3 雷体整块移除）。"""
    for _bp, _bt in list(BARREL_FUSE.items()):
        if frame >= _bt:
            _remove_barrel_pad(_bp)
            explode_cell(_bp[0] + 1, _bp[1] + 1, frame, walls, enemies, player,
                         cross_radius=BARREL_BLAST_RADIUS)


def water_components(cells):
    rem = set(cells)
    out = []
    while rem:
        s = rem.pop()
        comp = {s}
        stack = [s]
        while stack:
            x, y = stack.pop()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = (x + dx, y + dy)
                if nb in rem:
                    rem.discard(nb)
                    comp.add(nb)
                    stack.append(nb)
        out.append(comp)
    return out


def draw_water_body(surface, cells, frame=0):
    """相邻水格合并成一个整片水体：岸线 + 亮带/暗带 + 波纹。"""
    if not cells:
        return
    P = POINT
    shore = (64, 150, 220)
    water = (110, 198, 250)
    hi = (176, 228, 255)
    lo = (84, 176, 240)
    foam = (220, 246, 255)
    for comp in water_components(cells):
        xs = [c[0] for c in comp]
        ys = [c[1] for c in comp]
        ox, oy = min(xs) * P, min(ys) * P
        w = (max(xs) - min(xs) + 1) * P
        h = (max(ys) - min(ys) + 1) * P
        body = pygame.Surface((w, h), pygame.SRCALPHA)
        for cx, cy in comp:
            x, y = cx * P - ox, cy * P - oy
            pygame.draw.rect(body, shore, (x, y, P, P), border_radius=6)
        for cx, cy in comp:
            x, y = cx * P - ox, cy * P - oy
            if (cx + 1, cy) in comp:
                pygame.draw.rect(body, shore, (x + P - 7, y, 14, P))
            if (cx, cy + 1) in comp:
                pygame.draw.rect(body, shore, (x, y + P - 7, P, 14))
        for cx, cy in comp:
            x, y = cx * P - ox, cy * P - oy
            pygame.draw.rect(body, water, (x + 2, y + 2, P - 4, P - 4), border_radius=5)
        for cx, cy in comp:
            x, y = cx * P - ox, cy * P - oy
            if (cx + 1, cy) in comp:
                pygame.draw.rect(body, water, (x + P - 6, y + 2, 12, P - 4))
            if (cx, cy + 1) in comp:
                pygame.draw.rect(body, water, (x + 2, y + P - 6, P - 4, 12))
        for cx, cy in comp:
            x, y = cx * P - ox, cy * P - oy
            if (cx, cy - 1) not in comp:
                pygame.draw.rect(body, hi, (x + 4, y + 3, P - 8, 5), border_radius=2)
            if (cx, cy + 1) not in comp:
                pygame.draw.rect(body, lo, (x + 4, y + P - 8, P - 8, 4), border_radius=2)
            if (cx + cy) % 2 == 0:
                pygame.draw.arc(body, foam, (x + 3, y + 9, 7, 5), 3.3, 5.9, 1)
                pygame.draw.arc(body, foam, (x + 9, y + 6, 5, 4), 3.3, 5.9, 1)
        surface.blit(body, (ox, oy))


def draw_water(surface, x, y):
    pygame.draw.rect(surface, (126, 196, 255), (x, y, POINT, POINT), border_radius=3)
    pygame.draw.rect(surface, (72, 142, 210), (x, y, POINT, POINT), 1, border_radius=3)
    for i in range(2):
        yy = y + 5 + i * 5
        pygame.draw.arc(surface, (210, 238, 255), (x + 2, yy, 6, 4), 3.14, 6.28, 1)
        pygame.draw.arc(surface, (210, 238, 255), (x + 8, yy, 6, 4), 3.14, 6.28, 1)


def draw_mud(surface, x, y):
    pygame.draw.rect(surface, (186, 140, 96), (x, y, POINT, POINT), border_radius=2)
    pygame.draw.rect(surface, (146, 100, 62), (x, y, POINT, POINT), 1, border_radius=2)
    pygame.draw.ellipse(surface, (150, 104, 66), (x + 3, y + 4, 5, 3))
    pygame.draw.ellipse(surface, (150, 104, 66), (x + 9, y + 9, 4, 3))


def draw_spike(surface, x, y, armed):
    pygame.draw.rect(surface, (236, 228, 214), (x, y, POINT, POINT), border_radius=2)
    pygame.draw.rect(surface, (196, 186, 168), (x, y, POINT, POINT), 1, border_radius=2)
    if armed:
        for i in range(3):
            px = x + 2 + i * 5
            pygame.draw.polygon(surface, (226, 76, 70), [(px, y + 13), (px + 2, y + 3), (px + 4, y + 13)])
    else:
        for i in range(3):
            pygame.draw.rect(surface, (150, 144, 132), (x + 2 + i * 5, y + 11, 4, 2))


_COUNT_FONTS = []
_GRASS_TOP_CACHE = []


def draw_mine(surface, x, y, arm_frame, frame):
    pygame.draw.rect(surface, (246, 240, 228), (x, y, POINT, POINT), border_radius=2)
    cx, cy = x + 8, y + 8
    armed = arm_frame is not None
    blink = armed and (frame // 4) % 2 == 0
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0), (1, 1), (-1, 1), (1, -1), (-1, -1)):
        pygame.draw.line(surface, (52, 56, 82), (cx + dx * 4, cy + dy * 4),
                         (cx + dx * 7, cy + dy * 7), 2)
    body = (236, 78, 64) if blink else (74, 80, 106)
    pygame.draw.circle(surface, body, (cx, cy), 5)
    pygame.draw.circle(surface, (36, 40, 62), (cx, cy), 5, 1)
    pygame.draw.circle(surface, (154, 164, 194), (cx - 2, cy - 2), 2)
    pygame.draw.circle(surface, (255, 214, 96) if not blink else (255, 255, 255),
                       (cx, cy), 2)


def draw_barrel(surface, x, y, fuse, frame, hits=0):
    """3×3 火药木桶：木桶 + 铁箍 + 黄色警示 + 引信；点燃后倒计时数字。"""
    size = 3 * POINT
    fusing = bool(fuse) and not isinstance(fuse, bool)
    if fusing:
        rem = max(0, fuse - frame)
        secs = max(1, (rem + 59) // 60)
    wood = (178, 104, 62)
    wood_d = (116, 62, 36)
    wood_l = (216, 150, 92)
    if fusing and (frame // 4) % 2 == 0:
        wood = (214, 92, 62)
    # 阴影
    pygame.draw.ellipse(surface, (212, 200, 184), (x + 3, y + size - 8, size - 6, 5))
    # 桶身
    body = pygame.Rect(x + 5, y + 6, size - 10, size - 13)
    pygame.draw.rect(surface, wood, body, border_radius=9)
    pygame.draw.rect(surface, (58, 66, 104), body, 2, border_radius=9)
    # 木板竖纹
    for i in range(3):
        lx = x + 12 + i * 12
        pygame.draw.line(surface, wood_d, (lx, y + 11), (lx, y + size - 11), 1)
    # 高光
    pygame.draw.rect(surface, wood_l, (x + 10, y + 12, 3, size - 26), border_radius=2)
    # 上下铁箍
    for yy in (y + 10, y + size - 16):
        pygame.draw.rect(surface, (66, 72, 100), (x + 5, yy, size - 10, 5), border_radius=2)
        pygame.draw.rect(surface, (150, 160, 190), (x + 7, yy + 1, size - 14, 1))
    # 桶口
    pygame.draw.ellipse(surface, (84, 46, 28), (x + 9, y + 3, size - 18, 8))
    pygame.draw.ellipse(surface, (58, 66, 104), (x + 9, y + 3, size - 18, 8), 1)
    # 引信
    fx = x + size - 16
    pygame.draw.line(surface, (70, 52, 40), (fx, y + 6), (fx + 4, y + 1), 2)
    if fusing:
        pygame.draw.circle(surface, (255, 220, 90) if (frame // 3) % 2 == 0 else (255, 140, 60),
                           (fx + 5, y), 3)
    cx, cy = x + size // 2, y + size // 2 + 2
    if fusing:
        if not _COUNT_FONTS:
            _COUNT_FONTS.append(load_font(20))
        ft = _COUNT_FONTS[0]
        txt = ft.render(str(secs), True, (255, 255, 255))
        w, h = txt.get_size()
        sc = 20.0 / max(w, h)
        txt = pygame.transform.smoothscale(txt, (max(1, int(w * sc)), max(1, int(h * sc))))
        pygame.draw.circle(surface, (58, 36, 36), (cx, cy), 11)
        pygame.draw.circle(surface, (255, 160, 80), (cx, cy), 11, 2)
        surface.blit(txt, (cx - txt.get_width() // 2, cy - txt.get_height() // 2))
    else:
        # 中央黄色警示三角
        tri = [(cx, cy - 9), (cx + 9, cy + 7), (cx - 9, cy + 7)]
        pygame.draw.polygon(surface, (255, 214, 96), tri)
        pygame.draw.polygon(surface, (58, 66, 104), tri, 2)
        pygame.draw.rect(surface, (58, 66, 104), (cx - 1, cy - 3, 2, 5))
        pygame.draw.circle(surface, (58, 66, 104), (cx, cy + 4), 1)
        # 底部 3 个命中灯
        for i in range(3):
            c = (255, 224, 130) if i >= hits else (96, 56, 46)
            pygame.draw.circle(surface, c, (x + size // 2 - 8 + i * 8, y + size - 9), 2)
    # 被打中过的裂痕/烟
    if hits > 0 and not fusing:
        pygame.draw.line(surface, (50, 36, 30), (x + 14, y + 14), (x + 20, y + 22), 2)
        if hits > 1:
            pygame.draw.line(surface, (50, 36, 30), (x + 30, y + 16), (x + 24, y + 25), 2)


def draw_grass(surface, x, y):
    pygame.draw.rect(surface, (58, 122, 72), (x + 1, y + 1, 14, 14), border_radius=4)
    pygame.draw.rect(surface, (42, 96, 58), (x + 1, y + 1, 14, 14), 1, border_radius=4)
    for cx, cy, r in ((4, 5, 3), (10, 4, 3), (7, 8, 4), (12, 11, 3), (4, 12, 3)):
        pygame.draw.circle(surface, (96, 172, 104), (x + cx, y + cy), r)
    for cx, cy in ((4, 4), (10, 3), (6, 7), (11, 10)):
        pygame.draw.circle(surface, (150, 214, 150), (x + cx, y + cy), 1)


def draw_grass_top(surface, x, y):
    if not _GRASS_TOP_CACHE:
        tile = pygame.Surface((POINT, POINT), pygame.SRCALPHA)
        tile.fill((0, 0, 0, 0))
        for cx, cy, r, c in ((4, 5, 4, (60, 128, 76, 238)), (11, 4, 4, (60, 128, 76, 238)),
                             (7, 9, 5, (72, 144, 86, 238)), (12, 12, 4, (60, 128, 76, 238)),
                             (4, 12, 4, (60, 128, 76, 238))):
            pygame.draw.circle(tile, c, (cx, cy), r)
        for cx, cy in ((4, 4), (11, 3), (6, 8), (12, 11), (3, 11)):
            pygame.draw.circle(tile, (150, 220, 152, 235), (cx, cy), 1)
        for cx, cy in ((8, 10), (13, 13), (2, 14)):
            pygame.draw.circle(tile, (44, 104, 62, 238), (cx, cy), 1)
        _GRASS_TOP_CACHE.append(tile)
    surface.blit(_GRASS_TOP_CACHE[0], (x, y))


# ===================== 规整模板地图（第 4 关起） =====================

def _t_rect(x0, y0, w, h):
    return {(x0 + i, y0 + j) for i in range(w) for j in range(h)}


def _t_l(cx, cy, dx, dy, arm=7, thick=1):
    cells = set()
    for i in range(arm):
        for t in range(thick):
            cells.add((cx + dx * i, cy + dy * t))
            cells.add((cx + dx * t, cy + dy * i))
    return cells


def _l_grass(cx, cy, dx, dy, arm):
    cells = set()
    for i in range(1, arm):
        for t in (1, 2, 3):
            cells.add((cx + dx * i, cy + dy * t))
            cells.add((cx + dx * t, cy + dy * i))
    return cells


def _tmpl_a():
    d = {k: set() for k in ("brick", "steel", "grass", "water", "mud", "spikes", "mines", "barrels")}
    for cx, cy, dx, dy in ((11, 11, 1, 1), (48, 11, -1, 1), (11, 34, 1, -1), (48, 34, -1, -1)):
        d["brick"] |= _t_l(cx, cy, dx, dy, 6)
        d["grass"] |= _l_grass(cx, cy, dx, dy, 6)
    for px, py in ((24, 18), (32, 18), (24, 25), (32, 25)):
        d["steel"] |= _t_rect(px, py, 2, 2)
    d["brick"] |= _t_rect(27, 5, 7, 1) | _t_rect(27, 39, 7, 1) | _t_rect(4, 19, 1, 7) | _t_rect(55, 19, 1, 7)
    d["water"] |= _t_rect(13, 19, 4, 4) | _t_rect(43, 19, 4, 4)
    d["mud"] |= _t_rect(27, 10, 6, 6) | _t_rect(27, 27, 6, 6)
    d["spikes"] |= _t_rect(17, 8, 26, 1) | _t_rect(17, 35, 26, 1)
    d["mines"] |= _t_rect(21, 21, 2, 2)
    d["barrels"] |= _t_rect(39, 20, 3, 3)
    return d


def _tmpl_b():
    d = {k: set() for k in ("brick", "steel", "grass", "water", "mud", "spikes", "mines", "barrels")}
    for x in range(20, 41):
        if 28 <= x <= 31:
            continue
        d["brick"].add((x, 14)); d["brick"].add((x, 31))
    for y in range(14, 32):
        if 21 <= y <= 24:
            continue
        d["brick"].add((20, y)); d["brick"].add((40, y))
    for cx, cy, dx, dy in ((11, 11, 1, 1), (48, 11, -1, 1), (11, 33, 1, -1), (48, 33, -1, -1)):
        d["brick"] |= _t_l(cx, cy, dx, dy, 5)
        d["grass"] |= _l_grass(cx, cy, dx, dy, 5)
    for x in range(20, 41):
        if not (28 <= x <= 31):
            for yy in (11, 12, 13, 32, 33, 34):
                d["grass"].add((x, yy))
    for y in range(15, 31):
        if not (21 <= y <= 24):
            for xx in (17, 18, 19, 41, 42, 43):
                d["grass"].add((xx, y))
    d["water"] |= _t_rect(27, 4, 5, 3) | _t_rect(27, 37, 5, 3)
    for mx in range(21, 40):
        for my in range(15, 31):
            if 29 <= mx <= 31 and 21 <= my <= 23:
                continue
            d["mud"].add((mx, my))
    d["spikes"] |= _t_rect(4, 9, 1, 28) | _t_rect(55, 9, 1, 28)
    d["mines"] |= _t_rect(10, 21, 2, 2)
    d["barrels"] |= _t_rect(48, 18, 3, 3)
    return d


def _tmpl_c():
    d = {k: set() for k in ("brick", "steel", "grass", "water", "mud", "spikes", "mines", "barrels")}
    d["grass"] |= _t_rect(5, 5, 12, 12)
    for x in (40, 45, 50):
        for y in (10, 15, 20):
            d["brick"] |= _t_rect(x, y, 2, 2)
    d["brick"] |= _t_rect(22, 8, 6, 1) | _t_rect(22, 36, 6, 1) | _t_rect(27, 18, 6, 1)
    d["steel"] |= _t_rect(25, 20, 2, 2) | _t_rect(35, 20, 2, 2)
    d["water"] |= _t_rect(8, 32, 4, 3)
    d["mud"] |= _t_rect(27, 24, 6, 6)
    d["spikes"] |= _t_rect(16, 17, 1, 17) | _t_rect(42, 17, 1, 17)
    d["mines"] |= _t_rect(40, 30, 2, 2)
    d["barrels"] |= _t_rect(49, 27, 3, 3)
    for y in range(24, 32):
        for xx in (13, 14, 15, 43, 44, 45):
            d["grass"].add((xx, y))
    return d


def _tmpl_d():
    d = {k: set() for k in ("brick", "steel", "grass", "water", "mud", "spikes", "mines", "barrels")}
    for cx, cy, dx, dy in ((13, 9, 1, 1), (46, 9, -1, 1), (13, 36, 1, -1), (46, 36, -1, -1)):
        d["brick"] |= _t_l(cx, cy, dx, dy, 8)
        d["grass"] |= _l_grass(cx, cy, dx, dy, 8)
    d["steel"] |= _t_rect(24, 15, 2, 2) | _t_rect(34, 15, 2, 2)
    d["steel"] |= _t_rect(24, 28, 2, 2) | _t_rect(34, 28, 2, 2)
    d["water"] |= _t_rect(6, 20, 4, 4) | _t_rect(50, 20, 4, 4)
    d["mud"] |= _t_rect(27, 5, 6, 6) | _t_rect(27, 35, 6, 6)
    d["spikes"] |= _t_rect(5, 8, 1, 28) | _t_rect(54, 8, 1, 28)
    d["mines"] |= _t_rect(26, 18, 2, 2)
    d["barrels"] |= _t_rect(34, 24, 3, 3)
    return d


def _tmpl_e():
    d = {k: set() for k in ("brick", "steel", "grass", "water", "mud", "spikes", "mines", "barrels")}
    for x in (18, 41):
        for y, h in ((8, 8), (22, 6), (34, 8)):
            d["brick"] |= _t_rect(x, y, 1, h)
        for y, h in ((8, 8), (22, 6), (34, 8)):
            gx = 15 if x == 18 else 42
            d["grass"] |= _t_rect(gx, y, 3, h)
    d["steel"] |= _t_rect(24, 13, 2, 2) | _t_rect(34, 13, 2, 2)
    d["steel"] |= _t_rect(24, 29, 2, 2) | _t_rect(34, 29, 2, 2)
    d["water"] |= _t_rect(26, 4, 8, 4) | _t_rect(26, 38, 8, 4)
    d["mud"] |= _t_rect(27, 25, 6, 6)
    d["spikes"] |= _t_rect(5, 8, 1, 28) | _t_rect(54, 8, 1, 28)
    d["mines"] |= _t_rect(8, 10, 2, 2) | _t_rect(50, 34, 2, 2)
    d["barrels"] |= _t_rect(48, 8, 3, 3) | _t_rect(7, 32, 3, 3)
    return d


def _tmpl_f():
    d = {k: set() for k in ("brick", "steel", "grass", "water", "mud", "spikes", "mines", "barrels")}
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        cx = 10 if sx == 1 else 49
        cy = 9 if sy == 1 else 36
        for w, off in ((5, 0), (7, 4), (9, 8)):
            x0 = cx if sx == 1 else cx - w + 1
            y0 = cy + sy * off
            d["brick"] |= _t_rect(x0, y0, w, 1)
            gy0 = y0 + 1 if sy > 0 else y0 - 3
            d["grass"] |= _t_rect(x0, gy0, w, 3)
    d["water"] |= _t_rect(27, 4, 6, 3) | _t_rect(27, 39, 6, 3)
    d["mud"] |= _t_rect(27, 25, 6, 6)
    d["steel"] |= _t_rect(24, 12, 2, 2) | _t_rect(34, 12, 2, 2)
    d["steel"] |= _t_rect(24, 30, 2, 2) | _t_rect(34, 30, 2, 2)
    d["spikes"] |= _t_rect(16, 8, 28, 1) | _t_rect(15, 37, 30, 1)
    d["mines"] |= _t_rect(38, 20, 2, 2)
    d["barrels"] |= _t_rect(22, 19, 3, 3)
    return d


def _t_ring(x0, y0, x1, y1, gap_h=(), gap_v=()):
    c = set()
    for x in range(x0, x1 + 1):
        if x not in gap_h:
            c.add((x, y0)); c.add((x, y1))
    for y in range(y0 + 1, y1):
        if y not in gap_v:
            c.add((x0, y)); c.add((x1, y))
    return c


def _t_rot180(cells):
    return {(GRID_W - 1 - x, GRID_H - 1 - y) for x, y in cells}


def _tmpl_g():
    d = {k: set() for k in ("brick", "steel", "grass", "water", "mud", "spikes", "mines", "barrels")}
    d["brick"] |= _t_ring(9, 7, 50, 38, gap_h=range(28, 32), gap_v=range(21, 25))
    d["brick"] |= _t_ring(18, 14, 41, 31, gap_h=range(28, 32), gap_v=range(21, 25))
    for x in (16, 17, 42, 43):
        for y in range(15, 31):
            if not (21 <= y <= 24):
                d["grass"].add((x, y))
    d["water"] |= _t_rect(11, 10, 3, 3) | _t_rect(46, 10, 3, 3)
    d["water"] |= _t_rect(11, 33, 3, 3) | _t_rect(46, 33, 3, 3)
    d["mud"] |= _t_rect(27, 25, 6, 6)
    d["steel"] |= _t_rect(20, 16, 2, 2) | _t_rect(38, 16, 2, 2)
    d["steel"] |= _t_rect(20, 28, 2, 2) | _t_rect(38, 28, 2, 2)
    d["spikes"] |= _t_rect(12, 13, 1, 12) | _t_rect(47, 13, 1, 12)
    d["mines"] |= _t_rect(12, 26, 2, 2) | _t_rect(46, 26, 2, 2)
    d["barrels"] |= _t_rect(22, 10, 3, 3) | _t_rect(36, 10, 3, 3)
    return d


def _tmpl_h():
    d = {k: set() for k in ("brick", "steel", "grass", "water", "mud", "spikes", "mines", "barrels")}
    outer = {(x, y) for x in range(22, 39) for y in range(15, 31)}
    inner = {(x, y) for x in range(24, 37) for y in range(17, 29)}
    water = outer - inner
    water = {c for c in water if not (c[0] in (29, 30) or c[1] in (22, 23))}
    d["water"] |= water
    for x0, y0 in ((18, 12), (38, 12), (18, 31), (38, 31)):
        d["grass"] |= _t_rect(x0, y0, 4, 3)
    d["steel"] |= _t_rect(26, 19, 2, 2) | _t_rect(32, 19, 2, 2)
    d["steel"] |= _t_rect(26, 26, 2, 2) | _t_rect(32, 26, 2, 2)
    d["mud"] |= _t_rect(11, 20, 6, 6) | _t_rect(43, 20, 6, 6)
    d["spikes"] |= _t_rect(5, 8, 1, 28) | _t_rect(54, 8, 1, 28)
    d["mines"] |= _t_rect(12, 10, 2, 2) | _t_rect(46, 34, 2, 2)
    d["barrels"] |= _t_rect(10, 32, 3, 3) | _t_rect(48, 8, 3, 3)
    return d


def _tmpl_i():
    d = {k: set() for k in ("brick", "steel", "grass", "water", "mud", "spikes", "mines", "barrels")}
    half = {k: set() for k in ("brick", "grass")}
    for k in range(0, 7):
        x0, y0 = 8 + 3 * k, 7 + 3 * k
        half["brick"] |= _t_rect(x0, y0, 3, 2)
        half["grass"] |= _t_rect(x0, y0 + 2, 3, 2)
    for key in ("brick", "grass"):
        d[key] |= half[key] | _t_rot180(half[key])
    d["steel"] |= _t_rect(26, 20, 2, 2) | _t_rect(32, 20, 2, 2)
    d["water"] |= _t_rect(27, 7, 6, 4) | _t_rect(27, 35, 6, 4)
    d["mud"] |= _t_rect(12, 24, 6, 6) | _t_rect(42, 16, 6, 6)
    d["spikes"] |= _t_rect(5, 8, 1, 29) | _t_rect(54, 8, 1, 29)
    d["mines"] |= _t_rect(40, 21, 2, 2)
    d["barrels"] |= _t_rect(14, 20, 3, 3)
    return d


def _mirror(d, fx, fy):
    if not fx and not fy:
        return d
    out = {}
    for k, cells in d.items():
        out[k] = {((GRID_W - 1 - x) if fx else x, (GRID_H - 1 - y) if fy else y) for x, y in cells}
    return out


def clean_template(stage):
    """第 4 关起：A~I 九张模板随机抽一张 + 随机左右/上下镜像。"""
    d = random.choice((_tmpl_a, _tmpl_b, _tmpl_c, _tmpl_d, _tmpl_e, _tmpl_f,
                       _tmpl_g, _tmpl_h, _tmpl_i))()
    return _mirror(d, random.random() < 0.5, random.random() < 0.5)


def _barrel_pads_from_cells(cells):
    rem = set(cells)
    pads = []
    while rem:
        s = rem.pop()
        comp = {s}
        st = [s]
        while st:
            x, y = st.pop()
            for nb in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if nb in rem:
                    rem.remove(nb)
                    comp.add(nb)
                    st.append(nb)
        x0 = min(x for x, _ in comp); y0 = min(y for _, y in comp)
        x1 = max(x for x, _ in comp); y1 = max(y for _, y in comp)
        if x1 - x0 == 2 and y1 - y0 == 2 and len(comp) == 9:
            pads.append((x0, y0))
    return pads


def _add_barrel_pad(px, py):
    pad = (px, py)
    if pad in BARREL_PADS:
        return
    BARREL_PADS.append(pad)
    for dx in range(3):
        for dy in range(3):
            c = (px + dx, py + dy)
            BARREL_CELLS.add(c)
            BARREL_PAD_OF[c] = pad
    BARREL_FUSE.pop(pad, None)
    BARREL_HITS.pop(pad, None)


def _remove_barrel_pad(pad):
    for dx in range(3):
        for dy in range(3):
            c = (pad[0] + dx, pad[1] + dy)
            BARREL_CELLS.discard(c)
            BARREL_PAD_OF.pop(c, None)
    if pad in BARREL_PADS:
        BARREL_PADS.remove(pad)
    BARREL_FUSE.pop(pad, None)
    BARREL_HITS.pop(pad, None)


def _apply_template_elements(d, stage):
    GRASS_CELLS.clear(); MUD_CELLS.clear(); WATER_CELLS.clear()
    SPIKE_CELLS.clear(); MINE_CELLS.clear()
    BARREL_CELLS.clear(); BARREL_FUSE.clear(); BARREL_HITS.clear()
    BARREL_PADS.clear(); BARREL_PAD_OF.clear(); EXPLOSIONS.clear()
    kinds = [k for k, key in (("grass", "grass"), ("water", "water"), ("mud", "mud"),
                              ("spike", "spikes"), ("mine", "mines"), ("barrel", "barrels"))
             if d[key]]
    tunes = stage_tuning(stage)
    want = min(tunes["picks"], len(kinds))
    hazards = ("spike", "mine", "barrel")
    kept = None
    for _try in range(200):
        cand = set(random.sample(kinds, want))
        if len(cand & set(hazards)) <= tunes["max_hazard"]:
            kept = cand
            break
    if kept is None:
        kept = set(random.sample(kinds, want))
    if "mud" in kinds and len(d["mud"]) >= 150 and "mud" not in kept:
        kept.discard(random.choice(tuple(kept)))
        kept.add("mud")
    if "grass" in kept:
        GRASS_CELLS.update(d["grass"])
    if "water" in kept:
        WATER_CELLS.update(d["water"])
    if "mud" in kept:
        MUD_CELLS.update(d["mud"])
    if "spike" in kept:
        for c in d["spikes"]:
            SPIKE_CELLS[c] = random.choice((0, 60))
    if "mine" in kept:
        for c in d["mines"]:
            MINE_CELLS[c] = None
    if "barrel" in kept:
        for _bp in _barrel_pads_from_cells(d["barrels"]):
            _add_barrel_pad(_bp[0], _bp[1])
    STAGE_PICKS[stage] = [k for k in ("grass", "water", "mud", "spike", "mine", "barrel") if k in kept]


def build_world(stage=1):
    global ENEMY_MOVE_CUR
    ENEMY_MOVE_CUR = 3 if stage >= ENEMY_FAST_MOVE_STAGE else ASTAR_MOVE_INTERVAL
    special = stage >= 4
    cx, cy = GRID_W // 2, GRID_H // 2
    template = clean_template(stage) if special else None
    if template is not None:
        walls = set(template["brick"]) | set(template["steel"])
        brick = set(template["brick"])
        steel = set(template["steel"])
        spring = set()
        center = nearest_free(cx, cy, walls)
        walls = seal_islands(walls, center)
        center = nearest_free(center[0], center[1], walls)
    else:
        groups = WALL_GROUPS_BY_STAGE.get(stage, 15)
        walls, brick, steel, spring = gen_random_walls(cx, cy, special, groups, stage >= 2)
        center = nearest_free(cx, cy, walls)
        walls = seal_islands(walls, center)
        for c in walls:
            if c not in steel and c not in spring:
                brick.add(c)
        center = nearest_free(center[0], center[1], walls)
    global FITS, ENEMY_FIRE_RANGE
    ENEMY_FIRE_RANGE = stage_tuning(stage)["fire"]
    FITS = {(x, y) for x in range(GRID_W) for y in range(GRID_H)
            if center_fits(x, y, walls)}
    player = Player(center[0], center[1])
    intel = Intel()
    anchors = build_spawn_anchors()
    enemies = []
    used = set()
    enemy_min = enemy_max = stage_tuning(stage)["start"]
    need = enemy_max
    for raw in anchors:
        if len(enemies) >= need:
            break
        pt = anchor_free(raw, walls, used, [player] + enemies)
        if pt is None:
            continue
        ex, ey = pt[0] * POINT, pt[1] * POINT
        if math.hypot(ex - player.center()[0], ey - player.center()[1]) < SAFE_SPAWN_DIST:
            continue
        enemies.append(Enemy(pt[0], pt[1]))
        used.add(pt)
    for raw in anchors:
        if len(enemies) >= enemy_min:
            break
        pt = anchor_free(raw, walls, used, [player] + enemies)
        if pt is None:
            continue
        enemies.append(Enemy(pt[0], pt[1]))
        used.add(pt)
    lights = TrafficManager()
    points = [(player.gx, player.gy)] + [(e.gx, e.gy) for e in enemies]
    usage = {}
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            path = astar(points[i][0], points[i][1],
                         points[j][0], points[j][1], walls, set())
            if path:
                for c in path:
                    usage[c] = usage.get(c, 0) + 1
    for cell, n in usage.items():
        if n >= 2 and is_narrow(cell, walls):
            lights.add_static(cell)
    # 绕圈会走很多原本没人经过的窄道：把所有窄道都登记成红绿灯，避免两头对头顶死
    for cell in FITS:
        if cell not in lights.lights and is_narrow(cell, walls):
            lights.add_static(cell)
    blocked = player.occupied_cells()
    for e in enemies:
        blocked |= e.occupied_cells()
    if template is not None:
        blocked |= (template["grass"] | template["water"] | template["mud"]
                     | template["spikes"] | template["mines"] | template["barrels"])
    keep_clear = set()
    for ax, ay in build_spawn_anchors() + [(player.gx, player.gy)]:
        for dx in range(-3, 4):
            for dy in range(-3, 4):
                keep_clear.add((ax + dx, ay + dy))
    portals = place_portals(walls, blocked) if special else []
    pcells = set()
    if portals:
        for p in portals:
            pcells |= p.cells()
        FITS -= pcells
    SPRING_DIRS.clear()
    SPRING_READY.clear()
    SPRING_PADS.clear()
    SPRING_PAD_OF.clear()
    if template is not None:
        _apply_template_elements(template, stage)
        spring = place_springs(walls, blocked | pcells, avoid=keep_clear) if stage >= 3 else set()
    else:
        spring = place_springs(walls, blocked | pcells, avoid=keep_clear) if stage >= 3 else set()
        if stage >= 4:
            place_elements(walls, blocked | pcells, player, enemies, stage, pcells)
        else:
            # 第 1~3 关不出现特殊地形
            GRASS_CELLS.clear(); MUD_CELLS.clear(); WATER_CELLS.clear()
            SPIKE_CELLS.clear(); MINE_CELLS.clear()
            BARREL_CELLS.clear(); BARREL_FUSE.clear(); BARREL_HITS.clear()
    BARREL_PADS.clear(); BARREL_PAD_OF.clear(); EXPLOSIONS.clear()
    FITS = {(x, y) for x in range(GRID_W) for y in range(GRID_H)
            if center_fits(x, y, walls)}
    FITS -= pcells
    return walls, brick, steel, spring, portals, player, enemies, intel, lights

def draw_steel(surface, x, y):
    """钢块：深蓝灰钢板 + 四角铆钉 + 顶部高光。"""
    r = pygame.Rect(x, y, POINT, POINT)
    pygame.draw.rect(surface, COLOR_STEEL, r, border_radius=2)
    pygame.draw.rect(surface, COLOR_STEEL_HI, (x + 1, y + 1, POINT - 2, 4), border_radius=1)
    pygame.draw.rect(surface, COLOR_STEEL_EDGE,
                     (x + 1, y + POINT - 4, POINT - 2, 3), border_radius=1)
    pygame.draw.rect(surface, COLOR_STEEL_EDGE, r, 1, border_radius=2)
    for dx, dy in ((3, 3), (POINT - 3, 3), (3, POINT - 3), (POINT - 3, POINT - 3)):
        pygame.draw.circle(surface, (226, 232, 246), (x + dx, y + dy), 2)
        pygame.draw.circle(surface, COLOR_STEEL_EDGE, (x + dx, y + dy), 2, 1)


_SPRING_TILES = {}


def _spring_tile(angle):
    """部落冲突风弹簧陷阱：3x3 大木板 + 四角螺丝 + 蓝色方向箭头（绘制一次后缓存）。"""
    if angle in _SPRING_TILES:
        return _SPRING_TILES[angle]
    size = 3 * POINT
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    out = (40, 44, 80)
    wood = (198, 128, 78)
    wood_d = (152, 92, 52)
    wood_l = (224, 158, 104)
    screw = (150, 180, 228)
    screw_hi = (216, 232, 255)
    arrow = (86, 118, 222)
    arrow_hi = (136, 168, 246)
    pygame.draw.rect(surf, out, (0, 6, 48, 42), border_radius=6)
    pygame.draw.rect(surf, wood_d, (0, 33, 48, 15), border_radius=6)
    pygame.draw.rect(surf, wood, (0, 0, 48, 39), border_radius=6)
    for cy in (12, 21, 30):
        pygame.draw.rect(surf, wood_d, (2, cy, 44, 2))
    pygame.draw.rect(surf, wood_l, (2, 2, 44, 3))
    for sx, sy in ((8, 9), (40, 9), (8, 33), (40, 33)):
        pygame.draw.circle(surf, screw, (sx, sy), 3)
        pygame.draw.circle(surf, screw_hi, (sx, sy - 2), 2)
    pygame.draw.rect(surf, out, (0, 0, 48, 39), 2, border_radius=6)
    pygame.draw.polygon(surf, arrow, [(24, 9), (36, 25), (12, 25)])
    pygame.draw.rect(surf, arrow, (19, 25, 10, 9), border_radius=2)
    pygame.draw.polygon(surf, arrow_hi, [(24, 13), (32, 22), (16, 22)])
    if angle:
        surf = pygame.transform.rotate(surf, angle)
    _SPRING_TILES[angle] = surf
    return surf


def draw_spring(surface, x, y, d, pressed, cells=3):
    """d 为弹射方向；pressed=True 时压平变灰；cells 为板边长（格）。"""
    angle = {UP: 0, LEFT: 90, DOWN: 180, RIGHT: 270}.get(d, 0)
    tile = _spring_tile(angle)
    if pressed:
        tile = tile.copy()
        tile.fill((150, 150, 160, 120), special_flags=pygame.BLEND_RGBA_MULT)
        surface.blit(tile, (x, y))
    else:
        surface.blit(tile, (x, y))


def load_font(size):
    pygame.font.init()
    font_paths = [
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "C:/Windows/Fonts/simsun.ttc",
    ]
    for path in font_paths:
        if os.path.exists(path):
            try:
                return pygame.font.Font(path, size)
            except Exception:
                pass
    return pygame.font.Font(None, size)

def glow_text(font, text, fg, glow, glow_width=2):
    """浅色主题下是“柔投影”而非发光环：深色影子往右下偏移。"""
    base = font.render(text, True, fg)
    pad = 8
    surf = pygame.Surface((base.get_width() + pad * 2,
                            base.get_height() + pad * 2), pygame.SRCALPHA)
    shadow = font.render(text, True, glow)
    surf.blit(shadow, (pad + 3, pad + 4))
    surf.blit(base, (pad, pad))
    return surf

def draw_panel(surface, rect, accent=PANEL_ACCENT):
    shadow = pygame.Surface((rect.width + 12, rect.height + 12), pygame.SRCALPHA)
    pygame.draw.rect(shadow, (30, 36, 62, 38), shadow.get_rect(), border_radius=16)
    surface.blit(shadow, (rect.x - 4, rect.y + 5))
    pygame.draw.rect(surface, PANEL_BG, rect, border_radius=14)
    pygame.draw.rect(surface, PANEL_EDGE, rect, 2, border_radius=14)
    pygame.draw.rect(surface, (255, 255, 255), rect.inflate(-6, -6), 1,
                     border_radius=11)
    pygame.draw.rect(surface, accent,
                     (rect.x + 22, rect.y + 10, rect.width - 44, 3),
                     border_radius=2)

# 修复：支持传入鼠标坐标，适配子画布
def draw_button(surface, rect, text, font, mouse_pos=None):
    if mouse_pos is None:
        mouse_pos = pygame.mouse.get_pos()
    hover = rect.collidepoint(mouse_pos)
    base = PANEL_ACCENT if hover else (52, 110, 200)
    pygame.draw.rect(surface, shade(base, 0.72), rect.inflate(7, 7), border_radius=13)
    pygame.draw.rect(surface, shade(base, 0.86), rect.inflate(3, 3), border_radius=12)
    pygame.draw.rect(surface, base, rect, border_radius=10)
    pygame.draw.rect(surface, shade(base, 1.4),
                     (rect.x + 3, rect.y + 3, rect.width - 6, rect.height // 2 - 2),
                     border_radius=8)
    pygame.draw.rect(surface, shade(base, 0.9),
                     (rect.x + 3, rect.y + rect.height // 2, rect.width - 6, rect.height // 2 - 3),
                     border_radius=8)
    pygame.draw.rect(surface, shade(base, 1.5), rect, 1, border_radius=10)
    label = font.render(text, True, (255, 255, 255))
    surface.blit(label, label.get_rect(center=rect.center))

def draw_candy_btn(surface, rect, text, font, primary=True, mouse_pos=None):
    """统一按钮：主按钮蓝底白字，次按钮奶油底深蓝字，同一套圆角/阴影。"""
    if mouse_pos is None:
        mouse_pos = pygame.mouse.get_pos()
    hover = rect.collidepoint(mouse_pos)
    if primary:
        fill = shade(CANDY_BLUE, 1.08) if hover else CANDY_BLUE
        fg = (255, 255, 255)
        edge = shade(CANDY_BLUE, 0.55)
        gloss = shade(CANDY_BLUE, 1.45)
    else:
        fill = (255, 255, 255) if hover else CANDY_BG
        fg = CANDY_INK
        edge = CANDY_BLUE if hover else CANDY_EDGE
        gloss = (255, 255, 255)
    pygame.draw.rect(surface, (214, 210, 214), (rect.x + 2, rect.y + 4, rect.width, rect.height),
                     border_radius=13)
    pygame.draw.rect(surface, fill, rect, border_radius=13)
    pygame.draw.rect(surface, gloss, (rect.x + 5, rect.y + 4, rect.width - 10, 7),
                     border_radius=4)
    pygame.draw.rect(surface, edge, rect, 2, border_radius=13)
    label = font.render(text, True, fg)
    surface.blit(label, label.get_rect(center=(rect.centerx, rect.centery + 1)))


def candy_card(surface, rect, fill=CANDY_BG, edge=CANDY_EDGE, radius=10):
    """奶油白圆角卡片 + 深蓝描边 + 柔和投影 + 顶部高光。"""
    shadow = pygame.Surface((rect.width + 8, rect.height + 8), pygame.SRCALPHA)
    pygame.draw.rect(shadow, (30, 36, 62, 55), shadow.get_rect(),
                     border_radius=radius + 2)
    surface.blit(shadow, (rect.x - 2, rect.y + 3))
    pygame.draw.rect(surface, fill, rect, border_radius=radius)
    hl = pygame.Rect(rect.x + 4, rect.y + 3, rect.width - 8,
                     max(3, rect.height // 6))
    pygame.draw.rect(surface, (255, 255, 255), hl, border_radius=radius - 2)
    pygame.draw.rect(surface, edge, rect, 2, border_radius=radius)


def candy_bar(surface, rect, ratio, color):
    """圆角进度条：底槽 + 填充 + 高光。"""
    ratio = max(0.0, min(1.0, ratio))
    pygame.draw.rect(surface, CANDY_TRACK, rect, border_radius=rect.height // 2)
    if ratio > 0.02:
        inner = pygame.Rect(rect.x + 2, rect.y + 2,
                            max(4, int((rect.width - 4) * ratio)),
                            rect.height - 4)
        pygame.draw.rect(surface, color, inner, border_radius=inner.height // 2)
        pygame.draw.rect(surface, shade(color, 1.25),
                         pygame.Rect(inner.x + 2, inner.y + 1,
                                     max(2, inner.width - 4), 3),
                         border_radius=2)
    pygame.draw.rect(surface, CANDY_EDGE, rect, 2,
                     border_radius=rect.height // 2)


def candy_pill(surface, rect, text, font, fill, fg=(255, 255, 255)):
    """胶囊标签：高饱和底色 + 白字 + 深色描边。"""
    pygame.draw.rect(surface, fill, rect, border_radius=rect.height // 2)
    if rect.height > 14:
        pygame.draw.rect(surface, shade(fill, 1.22),
                         (rect.x + 4, rect.y + 2, rect.width - 8,
                          max(2, rect.height // 3)),
                         border_radius=max(2, rect.height // 3))
    pygame.draw.rect(surface, shade(fill, 0.55), rect, 2,
                     border_radius=rect.height // 2)
    label = font.render(text, True, fg)
    shadow = font.render(text, True, shade(fill, 0.5))
    surface.blit(shadow, shadow.get_rect(center=(rect.centerx, rect.centery + 2)))
    surface.blit(label, label.get_rect(center=rect.center))


def draw_small_btn(surface, rect, text, font, active=False):
    hover = rect.collidepoint(pygame.mouse.get_pos())
    if active:
        bg = COLOR_HP
        fg = (16, 40, 24)
    elif hover:
        bg = shade(DEV_BTN_BG, 1.2)
        fg = TEXT_MAIN
    else:
        bg = DEV_BTN_BG
        fg = TEXT_SUB
    pygame.draw.rect(surface, bg, rect, border_radius=5)
    pygame.draw.rect(surface, DEV_BTN_EDGE, rect, 1, border_radius=5)
    label = font.render(text, True, fg)
    surface.blit(label, label.get_rect(center=rect.center))




# ===================== 主菜单绘制 =====================
def _menu_tile_brick(surface, x, y):
    pygame.draw.rect(surface, COLOR_WALL, (x, y, POINT, POINT), border_radius=2)
    pygame.draw.rect(surface, COLOR_WALL_EDGE, (x, y, POINT, POINT), 1, border_radius=2)
    pygame.draw.rect(surface, COLOR_WALL_HI, (x + 2, y + 2, POINT - 4, 3))


class _MenuTank:
    rect_list = Tank.rect_list

    def __init__(self, gx, gy, d):
        self.gx, self.gy, self.dir = gx, gy, d
        self.jump = None


def draw_menu_bg(surface, frame=0):
    """整屏主题底色 + 同主题小图案散落（与关卡棋盘同一套配色）。"""
    import random
    t = BOARD_THEMES[0]
    surface.fill(t["base"])
    tmp = pygame.Surface((GAME_W, GAME_H))
    tmp.fill(t["base"])
    _bg_pattern(tmp, t, 1)
    surface.blit(tmp, (GAME_OFFSET_X, 20))
    rnd = random.Random(11)
    light = _shade_col(t["base"], 1.13)
    dark = _shade_col(t["base"], 0.855)
    for _ in range(30):
        x = rnd.randint(8, GAME_OFFSET_X - 10)
        y = rnd.randint(8, SCREEN_H - 8)
        pygame.draw.circle(surface, light if rnd.random() < 0.5 else dark,
                           (x, y), rnd.randint(3, 5))
    for _ in range(20):
        x = rnd.randint(8, SCREEN_W - 8)
        y = rnd.choice((rnd.randint(4, 16), rnd.randint(SCREEN_H - 16, SCREEN_H - 4)))
        pygame.draw.circle(surface, light if rnd.random() < 0.5 else dark,
                           (x, y), rnd.randint(3, 5))
    pygame.draw.rect(surface, t["rim_l"], (0, 0, SCREEN_W, 5))
    pygame.draw.rect(surface, t["rim_d"], (0, SCREEN_H - 5, SCREEN_W, 5))


def draw_menu_ground(surface, frame=0):
    """底部草丛带：给画面底部一点重量，避免整体重心偏上。"""
    import math
    top = 700
    band_h = SCREEN_H - top
    pygame.draw.rect(surface, (198, 226, 192), (0, top, SCREEN_W, band_h))
    pygame.draw.rect(surface, (226, 244, 220), (0, top, SCREEN_W, 5))
    pygame.draw.rect(surface, (168, 204, 162), (0, top + 5, SCREEN_W, 3))
    for x in range(14, SCREEN_W, 34):
        draw_grass_top(surface, x, top - 10)
    for x in range(1040, 1160, 32):
        draw_grass_top(surface, x, top - 8)


def draw_menu_scene(surface, rect, frame=0):
    """起始页迷你战场：蓝方坦克绕场一圈，随后开火命中红方，循环播放。"""
    candy_card(surface, rect, fill=(255, 252, 246), edge=CANDY_EDGE, radius=14)
    inner = rect.inflate(-20, -16)
    scene = pygame.Surface((inner.width, inner.height))
    scene.fill((255, 252, 246))
    P = POINT
    ox = max(0, (inner.width - 34 * P) // 2)
    oy = max(0, (inner.height - 5 * P) // 2)

    # 场景元素放在右侧，避开左侧跑道和中间的弹道
    for gx in (14, 15, 16, 17):
        for gy in (0, 1):
            _menu_tile_brick(scene, ox + gx * P, oy + gy * P)
    for gx in (19, 20):
        draw_steel(scene, ox + gx * P, oy + 2 * P)
    for gx in (29, 30, 31):
        for gy in (3, 4):
            draw_grass(scene, ox + gx * P, oy + gy * P)
            draw_grass_top(scene, ox + gx * P, oy + gy * P)
    draw_spring(scene, ox + 29 * P, oy + 0 * P, UP, False, 3)

    t = frame % 420
    # 蓝车：从 (11,3) 出发 上 → 左 → 下 → 右 绕一圈回到 (11,3) 面朝右
    if t < 30:
        bx, by, d = 11.0, 3.0 - 2.0 * (t / 30.0), UP
    elif t < 150:
        bx, by, d = 11.0 - 8.0 * ((t - 30) / 120.0), 1.0, LEFT
    elif t < 180:
        bx, by, d = 3.0, 1.0 + 2.0 * ((t - 150) / 30.0), DOWN
    elif t < 300:
        bx, by, d = 3.0 + 8.0 * ((t - 180) / 120.0), 3.0, RIGHT
    else:
        bx, by, d = 11.0, 3.0, RIGHT

    oxg, oyg = ox / float(P), oy / float(P)
    blue = _MenuTank(bx + oxg, by + oyg, d)
    Tank.draw(blue, scene, COLOR_PLAYER, False)

    cy = oy + 3.5 * P
    red_alive = t < 340
    if red_alive:
        red_col = (255, 255, 255) if t >= 334 else COLOR_ENEMY
        red = _MenuTank(26 + oxg, 3 + oyg, LEFT)
        Tank.draw(red, scene, red_col, False)

    # 枪口闪光
    if 300 <= t < 310:
        r = 5 + 3 * abs(((t - 300) / 5.0) - 1.0)
        fx = ox + 13.5 * P
        pygame.draw.circle(scene, (255, 230, 120), (fx, cy), r)
        pygame.draw.circle(scene, (255, 250, 210), (fx, cy), max(2, r - 3))
    # 炮弹飞行：从蓝车炮口到红车左侧
    if 310 <= t < 340:
        k = (t - 310) / 30.0
        bullet_x = ox + (14.0 + 10.5 * k) * P
        pygame.draw.circle(scene, (48, 56, 92), (int(bullet_x), int(cy)), 6)
        pygame.draw.circle(scene, (255, 220, 96), (int(bullet_x), int(cy)), 4)
        pygame.draw.circle(scene, (255, 248, 200), (int(bullet_x) - 1, int(cy) - 1), 2)
    # 命中爆炸（红车 340 帧起消失）
    if 340 <= t < 400:
        k = (t - 340) / 60.0
        ecx, ecy = ox + 26.5 * P, cy
        radius = 10 + 28 * k
        for i, col in enumerate(((255, 150, 60), (255, 210, 90), (255, 245, 210))):
            pygame.draw.circle(scene, col, (int(ecx), int(ecy)), max(2, int(radius - i * 6)), 3 - i)
        for ang_i in range(8):
            ang = ang_i * (3.14159265 / 4.0) + k * 1.5
            px = int(ecx + math.cos(ang) * (radius + 6))
            py = int(ecy + math.sin(ang) * (radius + 6))
            pygame.draw.circle(scene, (255, 190, 80), (px, py), max(1, int(5 * (1 - k)) + 1))

    surface.blit(scene, inner.topleft)


# ===================== 主函数 =====================
def main():
    global FONT_SMALL, ENEMY_BULLET_SLOW, HOMING_TARGETS
    pygame.init()
    _build_sfx()
    pygame.key.stop_text_input()
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
    pygame.display.set_caption("坦克大战")
    game_surf = pygame.Surface((GAME_W, GAME_H))
    clock = pygame.time.Clock()
    font = load_font(30)
    big_font = load_font(56)
    small_font = load_font(16)
    FONT_SMALL = small_font
    score_font = load_font(36)
    score_font_mid = load_font(26)
    score_font_small = load_font(20)
    mini_font = load_font(11)
    menu_title_font = load_font(92)
    menu_sub_font = load_font(20)
    menu_chip_font = load_font(15)

    debug_panel = DebugPanel(10, 300, 214, small_font)

    def draw_sidebar(surf, player, stage, score, frame, enemy_alive=0, enemy_cap=0):
        """左侧固定侧边栏：糖果风状态卡，不遮挡游戏视野"""
        side_w = GAME_OFFSET_X - 12
        top_c, bot_c = (255, 252, 246), (250, 238, 222)
        for i in range(24):
            t = i / 23
            col = tuple(round(top_c[k] + (bot_c[k] - top_c[k]) * t) for k in range(3))
            pygame.draw.rect(surf, col, (0, SCREEN_H * i // 24, side_w,
                                         SCREEN_H // 24 + 1))
        pygame.draw.rect(surf, CANDY_EDGE, (side_w, 0, 3, SCREEN_H))

        # 阶段胶囊
        candy_pill(surf, pygame.Rect(14, 12, 96, 30), f"阶段 {stage}",
                   small_font, CANDY_ORANGE)

        # 分数卡：白底，左粉色大分数，右两个彩色胶囊（敌人 / 距下一关）
        card = pygame.Rect(14, 50, 204, 80)
        candy_card(surf, card)
        surf.blit(small_font.render("分数", True, CANDY_INK_SUB),
                  (card.x + 12, card.y + 6))
        txt = str(score)
        fnt = (score_font if len(txt) <= 2
               else (score_font_mid if len(txt) == 3 else score_font_small))
        surf.blit(fnt.render(txt, True, CANDY_PINK), (card.x + 12, card.y + 22))

        need = stage_clear_threshold(stage)
        tip = f"距下一关 {max(0, need - score)}分"
        tip_col = CANDY_BLUE
        rows = ((CANDY_ORANGE, f"敌人 {enemy_alive}/{enemy_cap}"),
                (tip_col, tip))
        for i, (col, text) in enumerate(rows):
            pill = pygame.Rect(card.x + 96, card.y + 9 + i * 32, 98, 26)
            candy_pill(surf, pill, text, mini_font, col)

        # 生命卡
        card = pygame.Rect(14, 138, 204, 54)
        candy_card(surf, card)
        surf.blit(small_font.render("生命", True, CANDY_INK_SUB), (26, 143))
        for i in range(MAX_HP):
            heart = pygame.Rect(26 + i * 30, 162, 24, 24)
            alive = i < player.hp
            pygame.draw.rect(surf, CANDY_GREEN if alive else (216, 220, 232),
                             heart, border_radius=8)
            pygame.draw.rect(surf, CANDY_EDGE, heart, 2, border_radius=8)
            if alive:
                pygame.draw.rect(surf, (178, 244, 200),
                                 (heart.x + 5, heart.y + 4, 9, 6), border_radius=3)
        if player.temp_hp > 0:
            tmp = pygame.Rect(26 + MAX_HP * 30, 162, 24, 24)
            pygame.draw.rect(surf, CANDY_BLUE, tmp, 2, border_radius=8)

        # 冲刺 / 大招卡
        card = pygame.Rect(14, 200, 204, 86)
        candy_card(surf, card)
        if player.boost_state == "active":
            b_ratio, b_col = 1.0, CANDY_ORANGE
        elif player.boost_state == "cooldown":
            b_ratio, b_col = max(0.0, 1 - player.cd_left / BOOST_CD), CANDY_YELLOW
        else:
            b_ratio, b_col = 1.0, CANDY_GREEN
        surf.blit(small_font.render("冲刺", True, CANDY_INK), (24, 206))
        candy_bar(surf, pygame.Rect(84, 208, 120, 14), b_ratio, b_col)

        if stage >= 3 and player.skill_kind is not None:
            meta = SKILLS[player.skill_kind]
            if player.skill_state == "active":
                s_ratio, s_col = player.skill_left / max(1, meta["time"]), CANDY_PURPLE
            elif player.skill_state == "cooldown":
                s_ratio, s_col = max(0.0, 1 - player.skill_cd / meta["cd"]), CANDY_YELLOW
            else:
                s_ratio, s_col = 1.0, CANDY_GREEN
            surf.blit(small_font.render(meta["name"], True, CANDY_INK), (24, 226))
            candy_bar(surf, pygame.Rect(84, 228, 120, 14), s_ratio, s_col)
            chip_y = 262
        else:
            hint = small_font.render("第 3 阶段解锁大招", True, CANDY_INK_SUB)
            surf.blit(hint, (24, 232))
            chip_y = 262

        # 状态小胶囊：护盾 / 速射 / 双倍
        chip_x = 24
        for active, label, color in (
            (player.shield > 0, "护盾", CANDY_BLUE),
            (player.rapid_left > 0, "速射", CANDY_YELLOW),
            (player.double_left > 0, "双倍", CANDY_PINK),
        ):
            if not active:
                continue
            candy_pill(surf, pygame.Rect(chip_x, chip_y, 62, 20), label,
                       small_font, color,
                       fg=CANDY_INK if color == CANDY_YELLOW else (255, 255, 255))
            chip_x += 68

        # 底部操作提示（开发者面板打开时不显示，避免遮挡）
        if not dev_mode:
            tips = ("方向键 / WASD  移动",
                    "空格 / 鼠标  开火",
                    "小键盘 1  冲刺",
                    "数字键 4  暂停",
                    "M  声音开/关")
            ty = SCREEN_H - 144
            for line in tips:
                surf.blit(small_font.render(line, True, CANDY_INK_SUB), (16, ty))
                ty += 24

    def draw_board(surf, x, y, w=390, h=560, highlight=None):
        panel = pygame.Rect(x, y, w, h)
        draw_panel(surf, panel)
        head = small_font.render("排行榜 TOP10", True, CANDY_BLUE)
        surf.blit(head, (x + 22, y + 22))
        pygame.draw.rect(surf, CANDY_BLUE, (x + 22, y + 48, w - 44, 3), border_radius=2)
        if not leaderboard:
            empty = small_font.render("暂无记录", True, TEXT_SUB)
            surf.blit(empty, empty.get_rect(center=panel.center))
            return
        row_h = 42
        for i, e in enumerate(leaderboard[:LB_TOP]):
            ry = y + 70 + i * row_h
            if e is highlight:
                hl = pygame.Rect(x + 12, ry - 7, w - 24, row_h - 4)
                pygame.draw.rect(surf, (208, 230, 255), hl, border_radius=8)
                pygame.draw.rect(surf, CANDY_BLUE, hl, 2, border_radius=8)
            elif i % 2 == 0:
                pygame.draw.rect(surf, (246, 242, 234),
                                 (x + 16, ry - 5, w - 32, row_h - 8), border_radius=6)
            badge = pygame.Rect(x + 22, ry - 1, 28, 28)
            if i == 0:
                pygame.draw.rect(surf, COLOR_HP, badge, border_radius=6)
                rank_txt = small_font.render("1", True, (16, 40, 24))
            else:
                pygame.draw.rect(surf, (233, 229, 220), badge, border_radius=6)
                rank_txt = small_font.render(f"{i + 1}", True, TEXT_SUB)
            surf.blit(rank_txt, rank_txt.get_rect(center=badge.center))
            score_col = COLOR_HP if i == 0 else TEXT_MAIN
            score_txt = small_font.render(f"{e.get('score', 0)} 分", True, score_col)
            surf.blit(score_txt, (x + 66, ry))
            surf.blit(small_font.render(str(e.get("time", "")), True, TEXT_SUB),
                        (x + 180, ry))

    state = "menu"
    intro_timer = 0
    resume_timer = 0
    grace_left = 0
    walls = brick = steel = spring = portals = None
    player = enemies = intel = lights = None
    skill_choice = None
    bullets = []
    stage_brick_total = 0
    powerups = []
    powerup_timer = POWERUP_SPAWN_CD
    barrel_drop_timer = BARREL_DROP_INTERVAL
    respawn_timer = 0
    frame = 0
    score = 0
    player_track = []            # [(frame, gx, gy)] 玩家最近移动记录
    tracked_player = None
    last_player_move_frame = 0
    chase_ids = None
    stage = 1
    spawn_history = []
    leaderboard = load_leaderboard()
    recorded = False
    running = True
    mouse_fire = False
    dev_mode = False
    next_dev_stage = None

    # 所有按钮统一使用 pygame.Rect
    start_rect = pygame.Rect(SCREEN_W//2 - 130, 524, 260, 64)
    again_rect = pygame.Rect(245, 424, 200, 44)
    dev_btn_rect = pygame.Rect(SCREEN_W//2 - 50, 654, 100, 30)
    pause_rect = pygame.Rect(126, 12, 92, 30)   # 侧边栏内，与阶段胶囊同高、右边界对齐
    # 暂停菜单（屏幕绝对坐标，覆盖在遮罩上）
    pause_btn_continue = pygame.Rect(GAME_OFFSET_X + GAME_W//2 - 110,
                                     SCREEN_H//2 + 4, 220, 54)
    pause_btn_menu = pygame.Rect(GAME_OFFSET_X + GAME_W//2 - 110,
                                 SCREEN_H//2 + 74, 220, 54)
    pause_sel = 0  # 0=继续游戏 1=返回主菜单
    pending_next_stage = None
    clear_sel = 0
    
    game_cx = GAME_OFFSET_X + GAME_W // 2
    # 过关结算界面按钮
    clear_next_rect = pygame.Rect(game_cx - 110, SCREEN_H // 2 + 20, 220, 54)
    clear_exit_rect = pygame.Rect(game_cx - 110, SCREEN_H // 2 + 88, 220, 54)
    # 暂停退出询问：是否记录本次得分
    exit_record_rect = pygame.Rect(game_cx - 110, SCREEN_H // 2 + 20, 220, 54)
    exit_no_record_rect = pygame.Rect(game_cx - 110, SCREEN_H // 2 + 88, 220, 54)
    exit_cancel_rect = pygame.Rect(game_cx - 110, SCREEN_H // 2 + 152, 220, 44)
    skill_rects = {
        "shotgun": pygame.Rect(game_cx - 330, 220, 200, 150),
        "ball": pygame.Rect(game_cx - 100, 220, 200, 150),
        "invuln": pygame.Rect(game_cx + 130, 220, 200, 150),
        "laser": pygame.Rect(game_cx - 330, 390, 200, 150),
        "slow": pygame.Rect(game_cx - 100, 390, 200, 150),
        "homing": pygame.Rect(game_cx + 130, 390, 200, 150),
    }
    dev_popup_rect = pygame.Rect(SCREEN_W // 2 - 180, SCREEN_H // 2 - 180, 360, 360)
    dev_pop_btns = {
        1: pygame.Rect(SCREEN_W // 2 - 120, SCREEN_H // 2 - 110, 240, 44),
        2: pygame.Rect(SCREEN_W // 2 - 120, SCREEN_H // 2 - 50, 240, 44),
        3: pygame.Rect(SCREEN_W // 2 - 120, SCREEN_H // 2 + 10, 240, 44),
        4: pygame.Rect(SCREEN_W // 2 - 120, SCREEN_H // 2 + 70, 240, 44),
    }
    dev_cancel_rect = pygame.Rect(SCREEN_W // 2 - 120, SCREEN_H // 2 + 130, 240, 36)

    # ===== 排行榜：主菜单默认收起，点按钮弹出固定悬浮窗 =====
    lb_btn_rect = pygame.Rect(SCREEN_W - 186, 24, 150, 38)     # 主菜单右上角“排行榜”
    lb_float_rect = pygame.Rect(SCREEN_W // 2 - 214, 92, 428, 590)  # 悬浮窗（固定位置）
    lb_close_rect = pygame.Rect(lb_float_rect.right - 46, lb_float_rect.y + 14, 32, 32)
    lb_clear_rect = pygame.Rect(lb_float_rect.centerx - 78, lb_float_rect.bottom - 56, 156, 36)
    lb_clear_over_rect = pygame.Rect(SCREEN_W // 2 + 95, 658, 200, 34)  # 结束界面的清除按钮
    # 清除确认框
    confirm_rect = pygame.Rect(SCREEN_W // 2 - 236, SCREEN_H // 2 - 112, 472, 224)
    confirm_yes = pygame.Rect(confirm_rect.centerx - 178, confirm_rect.bottom - 76, 156, 46)
    confirm_no = pygame.Rect(confirm_rect.centerx + 22, confirm_rect.bottom - 76, 156, 46)
    # 结束界面按钮
    over_menu_rect = pygame.Rect(245, 486, 200, 44)
    over_quit_rect = pygame.Rect(245, 542, 200, 44)
    lb_open = False          # 主菜单悬浮窗是否展开
    confirm_clear = False    # 清除记录确认框是否打开
    recent_entry = None      # 本局刚写入排行榜的那条，用于高亮

    # ===== 设置面板：音乐/音效音量（滑块 0~150% + 右侧开关） =====
    set_btn_rect = pygame.Rect(SCREEN_W - 348, 24, 150, 38)
    settings_open = False
    settings_drag = None
    settings_panel_rect = pygame.Rect(SCREEN_W // 2 - 250, SCREEN_H // 2 - 170, 500, 340)
    settings_close_rect = pygame.Rect(settings_panel_rect.right - 46, settings_panel_rect.y + 14, 32, 32)
    settings_sliders = {
        "bgm": {"label": "音乐音量",
                "track": pygame.Rect(settings_panel_rect.x + 30, settings_panel_rect.y + 116, 300, 8),
                "toggle": pygame.Rect(settings_panel_rect.x + 356, settings_panel_rect.y + 104, 100, 32)},
        "sfx": {"label": "音效音量",
                "track": pygame.Rect(settings_panel_rect.x + 30, settings_panel_rect.y + 216, 300, 8),
                "toggle": pygame.Rect(settings_panel_rect.x + 356, settings_panel_rect.y + 204, 100, 32)},
    }

    def settings_set_volume(key, mx):
        tr = settings_sliders[key]["track"]
        ratio = max(0.0, min(1.0, (mx - tr.x) / max(1, tr.width)))
        v = round(ratio * 1.5, 2)
        if key == "bgm":
            bgm_set_volume(v)
        else:
            _SFX_VOL[0] = v

    def draw_settings_panel():
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        overlay.fill((255, 255, 255, 172))
        screen.blit(overlay, (0, 0))
        draw_panel(screen, settings_panel_rect)
        ttl = font.render("设置", True, TEXT_MAIN)
        screen.blit(ttl, ttl.get_rect(center=(settings_panel_rect.centerx, settings_panel_rect.y + 46)))
        pygame.draw.rect(screen, (238, 233, 225), settings_close_rect, border_radius=6)
        pygame.draw.rect(screen, DEV_BTN_EDGE, settings_close_rect, 1, border_radius=6)
        xc = small_font.render("×", True, TEXT_MAIN)
        screen.blit(xc, xc.get_rect(center=settings_close_rect.center))
        for key in ("bgm", "sfx"):
            sl = settings_sliders[key]
            val = _BGM_VOL[0] if key == "bgm" else _SFX_VOL[0]
            tr = sl["track"]
            lab = small_font.render(sl["label"], True, TEXT_MAIN)
            screen.blit(lab, (tr.x, tr.y - 36))
            pct = small_font.render(f"{int(round(val * 100))}%", True, COLOR_PLAYER_BULLET)
            screen.blit(pct, (tr.right - pct.get_width(), tr.y - 36))
            cy = tr.centery
            pygame.draw.line(screen, (222, 226, 236), (tr.x, cy), (tr.right, cy), 4)
            hx = int(tr.x + tr.width * min(1.0, val / 1.5))
            pygame.draw.line(screen, shade(PANEL_ACCENT, 0.75), (tr.x, cy), (hx, cy), 3)
            for frac in (0.0, 1 / 3, 2 / 3, 1.0):
                tx = int(tr.x + tr.width * frac)
                big = abs(frac - 2 / 3) < 1e-6
                col = PANEL_ACCENT if big else (172, 176, 192)
                h = 6 if big else 4
                pygame.draw.line(screen, col, (tx, cy - h), (tx, cy + h), 1)
            pygame.draw.line(screen, CANDY_EDGE, (hx, cy - 8), (hx, cy + 8), 2)
            pygame.draw.circle(screen, PANEL_ACCENT, (hx, cy), 3)
            for txt, fx in (("0%", 0.0), ("50%", 1 / 3), ("100%", 2 / 3), ("150%", 1.0)):
                lb2 = mini_font.render(txt, True, TEXT_SUB)
                tx = int(tr.x + tr.width * fx)
                if fx == 0.0:
                    screen.blit(lb2, (tx, tr.bottom + 8))
                elif fx == 1.0:
                    screen.blit(lb2, (tx - lb2.get_width(), tr.bottom + 8))
                else:
                    screen.blit(lb2, (tx - lb2.get_width() // 2, tr.bottom + 8))
            tg = sl["toggle"]
            on = (not _BGM["muted"]) if key == "bgm" else (not _SFX_MUTED[0])
            base = CANDY_GREEN if on else (190, 194, 204)
            pygame.draw.rect(screen, base, tg, border_radius=tg.height // 2)
            pygame.draw.rect(screen, shade(base, 0.55), tg, 2, border_radius=tg.height // 2)
            kx = tg.right - tg.height // 2 if on else tg.x + tg.height // 2
            pygame.draw.circle(screen, (255, 255, 255), (kx, tg.centery), tg.height // 2 - 5)
            pygame.draw.circle(screen, CANDY_EDGE, (kx, tg.centery), tg.height // 2 - 5, 2)
            sw = small_font.render("开" if on else "关", True, (255, 255, 255) if on else (96, 100, 116))
            pos = (tg.x + 18, tg.centery) if on else (tg.right - 18, tg.centery)
            screen.blit(sw, sw.get_rect(center=pos))
        tip = mini_font.render("拖动滑块调节音量（0%～150%），右侧开关可单独静音", True, TEXT_SUB)
        screen.blit(tip, tip.get_rect(center=(settings_panel_rect.centerx, settings_panel_rect.y + 304)))

    def reset_world(choice=None, world_stage=1, reset_state=True):
        global BRICK_CELLS, STEEL_CELLS, SPRING_CELLS, PORTAL_LIST
        nonlocal walls, brick, steel, spring, portals, player, enemies
        nonlocal intel, lights, bullets, powerups, powerup_timer, respawn_timer, barrel_drop_timer
        nonlocal frame, score, recorded, skill_choice, stage, intro_timer, grace_left, stage_brick_total
        old = None
        if not reset_state and player is not None:
            old = {
                "hp": player.hp, "shield": player.shield,
                "rapid_left": player.rapid_left, "double_left": player.double_left,
                "temp_hp": player.temp_hp, "temp_hp_left": player.temp_hp_left,
                "boost_state": player.boost_state, "boost_left": player.boost_left,
                "cd_left": player.cd_left, "skill_kind": player.skill_kind,
                "skill_state": player.skill_state, "skill_left": player.skill_left,
                "skill_cd": player.skill_cd,
            }
        skill_choice = choice
        stage = world_stage
        walls, brick, steel, spring, portals, player, enemies, intel, lights = build_world(stage)
        BRICK_CELLS, STEEL_CELLS, SPRING_CELLS, PORTAL_LIST = brick, steel, spring, portals
        stage_brick_total = len(brick)
        bullets.clear()
        BEAMS.clear()
        powerups.clear()
        powerup_timer = POWERUP_SPAWN_CD
        barrel_drop_timer = stage_tuning(stage)["barrel_drop"]
        BARREL_DROPS.clear()
        respawn_timer = stage_tuning(stage)["first_delay"]
        recorded = False
        if debug_panel is not None:
            debug_panel.reset_sliders()
        spawn_history.clear()
        grace_left = 0
        intro_timer = 0
        if old is not None:
            player.hp = old["hp"]
            player.shield = old["shield"]
            player.rapid_left = old["rapid_left"]
            player.double_left = old["double_left"]
            player.temp_hp = old["temp_hp"]
            player.temp_hp_left = old["temp_hp_left"]
            player.boost_state = old["boost_state"]
            player.boost_left = old["boost_left"]
            player.cd_left = old["cd_left"]
            player.skill_kind = old["skill_kind"]
            player.skill_state = old["skill_state"]
            player.skill_left = old["skill_left"]
            player.skill_cd = old["skill_cd"]
        else:
            player.skill_kind = choice
        debug_panel.enemy_target = stage_enemy_cap(stage)
        if stage == 1:
            frame = 0
            score = 0

    def advance_stage(new_stage):
        nonlocal state, intro_timer
        bgm_enter_stage(1500)
        if new_stage == 2:
            reset_world(skill_choice, 2, reset_state=True)
            intro_timer = COUNTDOWN_FRAMES + hint_frames_for(stage)
            state = "countdown"
        elif skill_reselect_stage(new_stage):
            # 第 3、6、9…关：重新选一次大招（保留血量/护盾等状态）
            reset_world(skill_choice, new_stage, reset_state=False)
            state = "select_skill"
        elif new_stage >= 4:
            reset_world(skill_choice, new_stage, reset_state=True)
            intro_timer = COUNTDOWN_FRAMES + hint_frames_for(stage)
            state = "countdown"

    def dev_full_heal():
        if player is None:
            return
        player.hp = MAX_HP
        player.shield = 0
        player.rapid_left = 0
        player.double_left = 0
        player.temp_hp = 0
        player.temp_hp_left = 0
        player.boost_state = "ready"
        player.boost_left = 0
        player.cd_left = 0
        if player.skill_kind is not None:
            player.skill_state = "ready"
            player.skill_left = 0
            player.skill_cd = 0

    def dev_fill_enemies(target):
        target = min(target, MAX_ENEMY_LIMIT)
        while len(enemies) < target:
            try_spawn(target)

    def dev_refresh_powerups():
        powerups.clear()
        while len(powerups) < MAX_POWERUPS:
            spawn_powerup()

    def try_spawn(quota):
        quota = min(quota, MAX_ENEMY_LIMIT)
        anchors = build_spawn_anchors()
        recent = set(spawn_history[-2:])
        order = sorted(range(len(anchors)), key=lambda i: i in recent)
        used = {(e.gx, e.gy) for e in enemies}
        for idx in order:
            if len(enemies) >= quota:
                break
            pt = anchor_free(anchors[idx], walls, used, [player] + enemies)
            if pt is None:
                continue
            enemies.append(Enemy(pt[0], pt[1]))
            used.add(pt)
            spawn_history.append(idx)

    def spawn_powerup(gx=None, gy=None, exclude=None):
        if stage < 2:
            return
        if len(powerups) >= MAX_POWERUPS:
            return
        units = ([player] if player is not None else []) + [u for u in enemies if u is not exclude]
        kind = random.choices(PU_KINDS, weights=PU_WEIGHTS)[0]
        if gx is not None and gy is not None:
            if cell_free(gx, gy, walls, units):
                powerups.append(Powerup(gx, gy, kind))
            return
        cells = [(x, y) for x in range(GRID_W) for y in range(GRID_H)]
        random.shuffle(cells)
        for rx, ry in cells:
            if cell_free(rx, ry, walls, units):
                powerups.append(Powerup(rx, ry, kind))
                return

    def record_score_now():
        """把当前累计得分写入排行榜（开发者模式 / 已记录过则跳过）。"""
        nonlocal recorded, leaderboard, recent_entry
        if recorded or dev_mode:
            return
        recorded = True
        leaderboard, recent_entry = add_score(leaderboard, score, frame / FPS)
        if recent_entry not in leaderboard:
            recent_entry = None
        save_leaderboard(leaderboard)

    def leave_to_menu():
        nonlocal dev_mode, state, pending_next_stage, lb_open
        bgm_stop()
        dev_mode = False
        debug_panel.player_invincible = False
        debug_panel.skill_no_cd = False
        pending_next_stage = None
        lb_open = False
        state = "menu"

    while running:
        mouse_fire = False
        if dev_mode and debug_panel is not None:
            DEV_MULT.update(debug_panel.values())
            player.dev_invincible = bool(debug_panel.player_invincible)
        else:
            for _k in DEV_MULT:
                DEV_MULT[_k] = 1.0
            if player is not None:
                player.dev_invincible = False
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_m:
                _SFX_MUTED[0] = not _SFX_MUTED[0]
                bgm_set_muted(_SFX_MUTED[0])
            if ev.type == pygame.MOUSEMOTION and settings_drag is not None:
                settings_set_volume(settings_drag, ev.pos[0])
            elif ev.type == pygame.MOUSEMOTION and dev_mode and debug_panel is not None:
                debug_panel.mouse_move(ev.pos)
            if ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
                settings_drag = None
                if debug_panel is not None:
                    debug_panel.mouse_up()
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE and settings_open:
                settings_open = False
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                # 清除确认框优先级最高：确认/取消后吞掉其余点击
                if confirm_clear:
                    if confirm_yes.collidepoint(ev.pos):
                        leaderboard.clear()
                        recent_entry = None
                        save_leaderboard(leaderboard)
                        confirm_clear = False
                    elif confirm_no.collidepoint(ev.pos) or not confirm_rect.collidepoint(ev.pos):
                        confirm_clear = False
                    continue
                # 设置面板（模态）：优先于菜单点击
                if settings_open:
                    if settings_close_rect.collidepoint(ev.pos) or not settings_panel_rect.collidepoint(ev.pos):
                        settings_open = False
                        continue
                    for key, sl in settings_sliders.items():
                        if sl["toggle"].collidepoint(ev.pos):
                            if key == "bgm":
                                bgm_set_muted(not _BGM["muted"])
                            else:
                                _SFX_MUTED[0] = not _SFX_MUTED[0]
                            sfx_play("click", 0.8)
                            break
                        if sl["track"].inflate(18, 26).collidepoint(ev.pos):
                            settings_drag = key
                            settings_set_volume(key, ev.pos[0])
                            break
                    continue
                # 调试面板点击（全屏坐标）
                if dev_mode and debug_panel is not None:
                    if debug_panel.stage_focus and not debug_panel.stage_box.collidepoint(ev.pos):
                        debug_panel.stage_focus = False
                        debug_panel.stage_text = ""
                    if debug_panel.mouse_down(ev.pos):
                        continue
                    action, val = debug_panel.handle_click(ev.pos)
                    if action == "goto_stage":
                        s = val
                        score = stage_passed_score(s)
                        if s <= 2:
                            reset_world(None, s, reset_state=True)
                            intro_timer = COUNTDOWN_FRAMES + hint_frames_for(stage)
                            state = "countdown"
                        else:
                            next_dev_stage = s
                            reset_world(None, s, reset_state=True)
                            state = "select_skill"
                        bgm_enter_stage(1500)
                        continue
                    elif action == "full_heal":
                        dev_full_heal()
                        continue
                    elif action == "fill_enemy":
                        dev_fill_enemies(debug_panel.enemy_target)
                        continue
                    elif action == "refresh_powerups":
                        dev_refresh_powerups()
                        continue

                # ===== 主菜单：排行榜按钮与悬浮窗 =====
                if state == "menu":
                    if lb_open:
                        if lb_close_rect.collidepoint(ev.pos) or lb_btn_rect.collidepoint(ev.pos):
                            lb_open = False
                            continue
                        if lb_clear_rect.collidepoint(ev.pos):
                            confirm_clear = True
                            continue
                        if lb_float_rect.collidepoint(ev.pos):
                            continue
                        lb_open = False        # 点空白处收起，同时继续处理这次点击
                    if set_btn_rect.collidepoint(ev.pos):
                        lb_open = False
                        settings_open = True
                        continue
                    if lb_btn_rect.collidepoint(ev.pos):
                        lb_open = True
                        continue

                # 暂停按钮点击（侧边栏，屏幕坐标）
                if state == "playing" and pause_rect.collidepoint(ev.pos):
                    state = "paused"
                    pause_sel = 0
                elif state == "paused":
                    if pause_btn_continue.collidepoint(ev.pos) or pause_rect.collidepoint(ev.pos):
                        resume_timer = COUNTDOWN_FRAMES
                        state = "resume"
                    elif pause_btn_menu.collidepoint(ev.pos):
                        if dev_mode:
                            leave_to_menu()
                        else:
                            state = "exit_ask"
                elif state == "menu" and dev_btn_rect.collidepoint(ev.pos):
                    state = "dev_select"
                elif state == "dev_select":
                    picked = None
                    for s, rect in dev_pop_btns.items():
                        if rect.collidepoint(ev.pos):
                            picked = s
                            break
                    if picked is not None:
                        dev_mode = True
                        debug_panel.player_invincible = False
                        debug_panel.skill_no_cd = False
                        next_dev_stage = picked
                        score = stage_passed_score(picked)
                        if picked <= 2:
                            reset_world(None, picked, reset_state=True)
                            intro_timer = COUNTDOWN_FRAMES + hint_frames_for(stage)
                            state = "countdown"
                        else:
                            reset_world(None, picked, reset_state=True)
                            state = "select_skill"
                        bgm_enter_stage(1500)
                    elif dev_cancel_rect.collidepoint(ev.pos):
                        state = "menu"
                elif state == "menu" and start_rect.collidepoint(ev.pos):
                    dev_mode = False
                    debug_panel.player_invincible = False
                    debug_panel.skill_no_cd = False
                    recent_entry = None
                    lb_open = False
                    reset_world(None, 1, reset_state=True)
                    intro_timer = COUNTDOWN_FRAMES + hint_frames_for(stage)
                    state = "countdown"
                    bgm_start_battle()
                elif state == "select_skill":
                    for kind, rect in skill_rects.items():
                        if rect.collidepoint(ev.pos):
                            player.skill_kind = kind
                            skill_choice = kind
                            if dev_mode and next_dev_stage is not None:
                                target = next_dev_stage
                                next_dev_stage = None
                                reset_world(kind, target, reset_state=True)
                            intro_timer = COUNTDOWN_FRAMES + hint_frames_for(stage)
                            state = "countdown"
                            break
                elif state == "exit_ask":
                    if exit_record_rect.collidepoint(ev.pos):
                        record_score_now()
                        leave_to_menu()
                    elif exit_no_record_rect.collidepoint(ev.pos):
                        leave_to_menu()
                    elif exit_cancel_rect.collidepoint(ev.pos):
                        state = "paused"
                elif state == "stage_clear":
                    if clear_next_rect.collidepoint(ev.pos):
                        target = pending_next_stage
                        pending_next_stage = None
                        advance_stage(target)
                    elif clear_exit_rect.collidepoint(ev.pos):
                        record_score_now()
                        leave_to_menu()
                elif state == "over" and over_menu_rect.collidepoint(ev.pos):
                    dev_mode = False
                    debug_panel.player_invincible = False
                    debug_panel.skill_no_cd = False
                    recent_entry = None
                    state = "menu"
                    lb_open = False
                elif state == "over" and over_quit_rect.collidepoint(ev.pos):
                    running = False
                elif state == "over" and lb_clear_over_rect.collidepoint(ev.pos):
                    confirm_clear = True
                elif state == "over" and again_rect.collidepoint(ev.pos):
                    recent_entry = None
                    if dev_mode:
                        state = "dev_select"
                    else:
                        reset_world(None, 1, reset_state=True)
                        intro_timer = COUNTDOWN_FRAMES + hint_frames_for(stage)
                        state = "countdown"
                        bgm_start_battle()
                elif state == "playing":
                    # 只有点击在游戏区内才触发开火
                    if (GAME_OFFSET_X <= ev.pos[0] <= GAME_OFFSET_X + GAME_W and
                            GAME_OFFSET_Y <= ev.pos[1] <= GAME_OFFSET_Y + GAME_H):
                        mouse_fire = True

            if ev.type == pygame.KEYDOWN and state == "playing" and ev.key == pygame.K_KP2 and stage >= 3:
                player.activate_skill()
            if ev.type == pygame.KEYDOWN and dev_mode and debug_panel.stage_focus:
                if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    txt = debug_panel.stage_text.strip()
                    debug_panel.stage_focus = False
                    debug_panel.stage_text = ""
                    s_num = int(txt) if txt.isdigit() else 0
                    if s_num >= 1:
                        score = stage_passed_score(s_num)
                        if s_num <= 2:
                            reset_world(None, s_num, reset_state=True)
                            intro_timer = COUNTDOWN_FRAMES + hint_frames_for(stage)
                            state = "countdown"
                        else:
                            next_dev_stage = s_num
                            reset_world(None, s_num, reset_state=True)
                            state = "select_skill"
                    continue
                elif ev.key in (pygame.K_BACKSPACE, pygame.K_DELETE):
                    debug_panel.stage_text = debug_panel.stage_text[:-1]
                    continue
                elif ev.key == pygame.K_ESCAPE:
                    debug_panel.stage_focus = False
                    debug_panel.stage_text = ""
                    continue
                else:
                    ch = getattr(ev, "unicode", "")
                    if ch.isdigit() and len(debug_panel.stage_text) < 3:
                        debug_panel.stage_text += ch
                    continue
            if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_KP4, pygame.K_4):
                if state == "playing":
                    state = "paused"
                    pause_sel = 0
                elif state == "paused":
                    resume_timer = COUNTDOWN_FRAMES
                    state = "resume"
            if ev.type == pygame.KEYDOWN and state == "paused":
                # 暂停菜单：↑↓ 选择、回车确认、Esc 直接返回主菜单
                if ev.key in (pygame.K_UP, pygame.K_w):
                    pause_sel = 0
                elif ev.key in (pygame.K_DOWN, pygame.K_s):
                    pause_sel = 1
                elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    if pause_sel == 0:
                        resume_timer = COUNTDOWN_FRAMES
                        state = "resume"
                    elif dev_mode:
                        leave_to_menu()
                    else:
                        state = "exit_ask"
                elif ev.key == pygame.K_ESCAPE:
                    if dev_mode:
                        leave_to_menu()
                    else:
                        state = "exit_ask"
                continue
            if ev.type == pygame.KEYDOWN and state == "exit_ask":
                if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_y):
                    record_score_now()
                    leave_to_menu()
                elif ev.key in (pygame.K_n, pygame.K_BACKSPACE, pygame.K_DELETE):
                    leave_to_menu()
                elif ev.key == pygame.K_ESCAPE:
                    state = "paused"
                continue
            if ev.type == pygame.KEYDOWN and state == "stage_clear":
                if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    target = pending_next_stage
                    pending_next_stage = None
                    advance_stage(target)
                elif ev.key == pygame.K_ESCAPE:
                    record_score_now()
                    leave_to_menu()
                continue
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                if confirm_clear:
                    confirm_clear = False
                elif state == "menu" and lb_open:
                    lb_open = False
                elif state == "over":
                    recent_entry = None
                    state = "menu"
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_r and state == "over":
                recent_entry = None
                if dev_mode:
                    state = "dev_select"
                else:
                    reset_world(None, 1, reset_state=True)
                    intro_timer = COUNTDOWN_FRAMES + hint_frames_for(stage)
                    state = "countdown"
            if ev.type == pygame.KEYDOWN and dev_mode and state == "playing":
                if ev.key == pygame.K_j and stage < 4:
                    advance_stage(stage + 1)
                elif ev.key == pygame.K_k:
                    dev_full_heal()
                elif ev.key == pygame.K_l:
                    debug_panel.player_invincible = not debug_panel.player_invincible
                elif ev.key == pygame.K_p:
                    dev_fill_enemies(debug_panel.enemy_target)
                    dev_refresh_powerups()

        if state == "countdown":
            intro_timer -= 1
            if intro_timer <= 0:
                state = "playing"
                grace_left = GRACE_FRAMES
        if state == "resume":
            resume_timer -= 1
            if resume_timer <= 0:
                state = "playing"

        if state == "playing":
            frame += 1
            grace_left = max(0, grace_left - 1)
            if player.hp > 0:
                keys = pygame.key.get_pressed()
                boost_key = keys[pygame.K_KP1]
                player.update_boost(boost_key, debug_panel.skill_no_cd)
                player.tick_buff()
                if stage >= 3:
                    player.tick_skill(debug_panel.skill_no_cd)

                move_dir = None
                if keys[pygame.K_UP] or keys[pygame.K_w]:
                    move_dir = UP
                elif keys[pygame.K_DOWN] or keys[pygame.K_s]:
                    move_dir = DOWN
                elif keys[pygame.K_LEFT] or keys[pygame.K_a]:
                    move_dir = LEFT
                elif keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                    move_dir = RIGHT

                if getattr(player, "stun", 0) > 0:
                    player.stun -= 1
                player.step_tick += 1
                _p_interval = player.step_interval()
                if (player.gx, player.gy) in MUD_CELLS:
                    _p_interval *= MUD_SLOW
                if (move_dir is not None and getattr(player, "stun", 0) <= 0
                        and player.step_tick >= _p_interval):
                    player.step_tick = 0
                    side = keys[pygame.K_q] or keys[pygame.K_LSHIFT]
                    _blockers = [] if player.skill_active("invuln") else enemies
                    if side:
                        moved = player.slide(move_dir, walls, _blockers)
                    else:
                        moved = player.move(move_dir, walls, _blockers)
                    spring_launch(player, walls, enemies, frame)
                    trigger_traps(player, frame, walls, enemies, player, True)

                if player.portal_cd > 0:
                    player.portal_cd -= 1
                else:
                    for p in PORTAL_LIST:
                        if any(overlap(p.rect(), r) for r in player.rect_list()):
                            partner = next((q for q in PORTAL_LIST
                                            if q is not p and q.pair == p.pair), None)
                            if partner:
                                cc = partner.center_cell()
                                if player.can_place(cc[0], cc[1], player.dir, walls, enemies):
                                    player.gx, player.gy = cc
                                    player.portal_cd = PORTAL_CD
                            break

                if player is not tracked_player:
                    tracked_player = player
                    player_track = []
                    chase_ids = None
                    last_player_move_frame = frame
                if not player_track or player_track[-1][1:] != (player.gx, player.gy):
                    player_track.append((frame, player.gx, player.gy))
                    last_player_move_frame = frame
                    if len(player_track) > 8:
                        del player_track[0]
                if len(player_track) >= 2 and frame - last_player_move_frame <= 15:
                    f0, x0, y0 = player_track[0]
                    df = max(1, frame - f0)
                    vx = (player.gx - x0) / df
                    vy = (player.gy - y0) / df
                    if abs(vx) < 0.02 and abs(vy) < 0.02:
                        vx = vy = 0.0
                else:
                    vx = vy = 0.0
                player.vel = (vx, vy)

                player.fire_cd = max(0, player.fire_cd - 1)
                fire_pressed = keys[pygame.K_SPACE] or keys[pygame.K_KP0] or mouse_fire
                if fire_pressed and getattr(player, "stun", 0) <= 0 and player.fire_cd == 0:
                    tx, ty = player.tip()
                    base = player.dir
                    if player.skill_active("laser"):
                        _killed = fire_laser(player, frame, walls, enemies)
                        for e in _killed:
                            e.hp = 0
                            sfx_play("edie", 0.85)
                            score += 2 if player.double_left > 0 else KILL_SCORE
                            if stage >= 2 and random.random() < DROP_CHANCE:
                                spawn_powerup(e.gx, e.gy, exclude=e)
                    elif player.skill_active("homing"):
                        _best, _bd = None, 1e9
                        for _e in enemies:
                            if _e.hp > 0:
                                _d = math.hypot(_e.gx - player.gx, _e.gy - player.gy)
                                if _d < _bd:
                                    _bd, _best = _d, _e
                        for _ang in (-10, 10):
                            _b = Bullet(tx, ty, base, True, aim=rotate_vec(base, _ang))
                            _b.homing = True
                            _b.target = _best
                            bullets.append(_b)
                    elif player.skill_active("shotgun"):
                        for ang in (-2 * SPREAD_DEG, -SPREAD_DEG, 0, SPREAD_DEG, 2 * SPREAD_DEG):
                            bullets.append(Bullet(tx, ty, base, True,
                                                  aim=rotate_vec(base, ang)))
                    elif player.skill_active("ball"):
                        bullets.append(Bullet(tx, ty, base, True,
                                              aim=rotate_vec(base, 0),
                                              bounces=BALL_BOUNCE, radius=BALL_RADIUS))
                    else:
                        bullets.append(Bullet(tx, ty, base, True))
                    player.fire_cd = player.fire_cd_target()
                    if player.skill_active("laser"):
                        sfx_play("laser", 0.8)
                    else:
                        sfx_play("shoot", 0.8)

                if stage >= 2:
                    for pu in powerups:
                        if pu.alive and any(overlap(pu.rect(), r) for r in player.rect_list()):
                            player.apply_powerup(pu.kind)
                            pu.alive = False
                    powerups[:] = [p for p in powerups if p.alive]

            # B 雷达：玩家长时间静止不动，附近无遮挡的敌人会陆续听到动静
            if frame - last_player_move_frame > AUDIO_DELAY and frame % AUDIO_INTERVAL == 0:
                px, py = player.center()
                for e in enemies:
                    ex, ey = e.center()
                    if (math.hypot(px - ex, py - ey) <= AUDIO_R and
                            line_of_sight(ex, ey, px, py, walls)):
                        intel.see((player.gx, player.gy), frame, player.vel)
                        break
            # A 拦截：名额每帧刷新 —— 只在“炮口正前方真能看见玩家”的敌人里
            # 按距离取最近的 N 个；N 随玩家四周可走方向数收缩（墙角最多 2 个）。
            # 名额不能粘死，否则远处占着坑、近处的反而只能绕圈。
            visible = []
            for e in enemies:
                if e._see_player(player, walls):
                    visible.append((math.hypot(e.gx - player.gx,
                                               e.gy - player.gy), e))
            ENEMY_BULLET_SLOW = 0.5 if player.skill_active("slow") else 1.0
            HOMING_TARGETS = enemies
            if visible:
                open_dirs = sum(1 for d in DIRS
                                if 0 <= player.gx + d[0] < GRID_W
                                and 0 <= player.gy + d[1] < GRID_H
                                and (player.gx + d[0],
                                     player.gy + d[1]) not in walls)
                cap = max(1, min(MAX_CHASERS, open_dirs))
                old = chase_ids or set()

                def _rank(item):
                    d, e = item
                    return (d - (CHASER_MARGIN if id(e) in old else 0.0)
                              - (CHASER_MARGIN if e.chase_hold > 0 else 0.0))

                visible.sort(key=_rank)
                chase_ids = {id(e) for _, e in visible[:cap]}
            else:
                chase_ids = set()
            for e in enemies:
                now = id(e) in chase_ids
                if now and not e.chase:
                    e.chase_hold = CHASER_PROTECT   # 刚拿到名额，先保 0.3 秒
                if e.chase_hold > 0:
                    e.chase_hold -= 1
                e.chase = now
                if player.skill_active("slow") and (frame % 2):
                    nb = None
                else:
                    nb = e.behave(player, walls, enemies, intel, lights, frame,
                                  chase=now)
                if e.hp > 0:
                    trigger_traps(e, frame, walls, enemies, player, False)
                if nb and grace_left <= 0:
                    bullets.append(nb)
                    sfx_play("eshot", 0.65)
            if lights is not None:
                lights.cleanup(frame)

            for e in invuln_ram_kills(player, enemies):
                e.hp = 0
                sfx_play("edie", 0.85)
                score += 2 if player.double_left > 0 else KILL_SCORE
                if stage >= 2 and random.random() < DROP_CHANCE:
                    spawn_powerup(e.gx, e.gy, exclude=e)

            for b in bullets:
                b.update()

            # 子弹相消
            p_bullets = [b for b in bullets if b.is_player and b.alive]
            e_bullets = [b for b in bullets if not b.is_player and b.alive]
            for pb in p_bullets:
                if not pb.alive:
                    continue
                pbr = pb.rect()
                for eb in e_bullets:
                    if not eb.alive:
                        continue
                    if overlap(pbr, eb.rect()):
                        if pb.bouncy:
                            pb.bounces -= 1
                            if pb.bounces <= 0:
                                pb.alive = False
                        else:
                            pb.alive = False
                        if eb.bouncy:
                            eb.bounces -= 1
                            if eb.bounces <= 0:
                                eb.alive = False
                        else:
                            eb.alive = False
                        break

            for b in bullets:
                if not b.alive:
                    continue
                br = b.rect()
                if b.is_player:
                    for e in enemies:
                        if any(overlap(br, r) for r in e.rect_list()):
                            e.hp = 0
                            sfx_play("edie", 0.85)
                            score += 2 if player.double_left > 0 else KILL_SCORE
                            if stage >= 2 and random.random() < DROP_CHANCE:
                                spawn_powerup(e.gx, e.gy, exclude=e)
                            if b.bouncy:
                                b.bounces -= 1
                                if b.bounces <= 0:
                                    b.alive = False
                            else:
                                b.alive = False
                            break
                else:
                    if player.hp > 0 and any(overlap(br, r) for r in player.rect_list()):
                        player.take_hit(debug_panel.player_invincible)
                        b.alive = False

                if b.alive:
                    if b.portal_cd > 0:
                        b.portal_cd -= 1
                    else:
                        br = b.rect()
                        for p in PORTAL_LIST:
                            if overlap(p.rect(), br):
                                partner = next((q for q in PORTAL_LIST
                                                if q is not p and q.pair == p.pair), None)
                                if partner:
                                    b.x, b.y = partner.center()
                                    b.portal_cd = PORTAL_CD
                                break
                if b.alive:
                    hcells = rect_cells(br)
                    _bhit = [c for c in hcells if (c in BARREL_CELLS or c in BARREL_FUSE)]
                    _mhit = [c for c in hcells if c in MINE_CELLS]
                    if _bhit:
                        hit_barrel_cell(_bhit[0], frame)
                        b.alive = False
                    elif _mhit:
                        pass   # 地雷不会被子弹引爆，子弹直接飞过
                    else:
                        # 中心格优先：跨缝（盒子同时压住砖和弹簧）时以子弹心所在格为准
                        contact = wall_contact((int(b.x // POINT), int(b.y // POINT)),
                                               hcells, set(), BRICK_CELLS, STEEL_CELLS)
                        if contact == "spring":
                            if abs(b.vx) >= abs(b.vy):
                                b.vx = -b.vx
                            else:
                                b.vy = -b.vy
                            if b.bouncy:
                                b.bounces -= 1
                                if b.bounces <= 0:
                                    b.alive = False
                            elif not b.bounced:
                                b.bounced = True
                            else:
                                b.alive = False
                        elif contact == "brick":
                            break_bricks([c for c in hcells if c in BRICK_CELLS],
                                         walls, BRICK_CELLS)
                            b.alive = False
                        elif contact == "steel":
                            b.alive = False

            for _mc, _mt in list(MINE_CELLS.items()):
                if _mt is not None and frame >= _mt:
                    MINE_CELLS.pop(_mc, None)
                    explode_cell(_mc[0], _mc[1], frame, walls, enemies, player)
            tick_barrels(frame, walls, enemies, player)
            bullets[:] = [b for b in bullets if b.alive]
            enemies[:] = [e for e in enemies if e.hp > 0]
            for b in bullets:
                if getattr(b, "homing", False) and (b.target is None or b.target not in enemies):
                    _best, _bd = None, 1e9
                    for _e in enemies:
                        _d = math.hypot(_e.gx - b.x / POINT, _e.gy - b.y / POINT)
                        if _d < _bd:
                            _bd, _best = _d, _e
                    b.target = _best
            BEAMS[:] = [bm for bm in BEAMS if frame - bm[5] <= bm[4]]

            if stage >= 4:
                barrel_drop_timer -= 1
                if barrel_drop_timer <= 0:
                    barrel_drop_timer = stage_tuning(stage)["barrel_drop"]
                    if len(BARREL_PADS) + len(BARREL_DROPS) < BARREL_DROP_MAX:
                        bc = pick_barrel_drop_cell(walls, player, enemies, powerups)
                        if bc is not None:
                            BARREL_DROPS.append([bc[0], bc[1], frame + BARREL_TELEGRAPH])
                for d in list(BARREL_DROPS):
                    if frame >= d[2]:
                        BARREL_DROPS.remove(d)
                        if barrel_drop_free(d[0], d[1], walls, player, enemies, powerups):
                            _add_barrel_pad(d[0], d[1])

            if stage >= 2:
                powerup_timer -= 1
                if powerup_timer <= 0:
                    spawn_powerup()
                    powerup_timer = POWERUP_SPAWN_CD

            # 敌人生成
            if dev_mode:
                target = debug_panel.enemy_target
                if len(enemies) < target:
                    respawn_timer -= 1
                    if respawn_timer <= 0:
                        try_spawn(target)
                        respawn_timer = RESPAWN_COOLDOWN
            else:
                tunes = stage_tuning(stage)
                emax = tunes["enemies"]
                if len(enemies) < emax:
                    if respawn_timer <= 0:
                        respawn_timer = tunes["respawn"]
                    respawn_timer -= 1
                    if respawn_timer <= 0:
                        try_spawn(emax)
                        respawn_timer = tunes["respawn"]

            next_stage = None
            wall_empty = len(walls) == 0 or (stage_brick_total > 0 and len(BRICK_CELLS) == 0)
            if stage == 1 and (score >= STAGE1_THRESHOLD or wall_empty):
                next_stage = 2
            elif stage == 2 and (score >= STAGE2_THRESHOLD or wall_empty):
                next_stage = 3
            elif stage == 3 and (score >= STAGE3_THRESHOLD or wall_empty):
                next_stage = 4
            elif stage >= 4 and (score >= stage_clear_threshold(stage) or wall_empty):
                next_stage = stage + 1
            if next_stage is not None:
                pending_next_stage = next_stage
                clear_sel = 0
                state = "stage_clear"
                sfx_play("clear", 0.9)
                bgm_fadeout(700)

            if player.hp <= 0:
                state = "over"
                record_score_now()
                sfx_play("over", 0.9)
                bgm_fadeout(900)

        # ===== 绘制 =====
        screen.fill(BG)

        if state in ("playing", "countdown", "paused", "resume", "select_skill",
                      "stage_clear", "exit_ask") and walls is not None:
            # 游戏元素全部画在子画布上
            draw_board_bg(game_surf, stage)

            for wx, wy in walls:
                x, y = wx * POINT, wy * POINT
                if (wx, wy) in STEEL_CELLS:
                    draw_steel(game_surf, x, y)
                else:
                    pygame.draw.rect(game_surf, COLOR_WALL, (x, y, POINT, POINT), border_radius=2)
                    pygame.draw.rect(game_surf, COLOR_WALL_EDGE, (x, y, POINT, POINT), 1, border_radius=2)
                    pygame.draw.rect(game_surf, COLOR_WALL_HI, (x + 2, y + 2, POINT - 4, 3))

            for (sx, sy), sdir in SPRING_PADS.items():
                draw_spring(game_surf, sx * POINT, sy * POINT, sdir,
                            frame < SPRING_READY.get((sx, sy), 0))
            draw_water_body(game_surf, WATER_CELLS, frame)
            for c in MUD_CELLS:
                draw_mud(game_surf, c[0] * POINT, c[1] * POINT)
            for c in SPIKE_CELLS:
                draw_spike(game_surf, c[0] * POINT, c[1] * POINT,
                           ((frame + SPIKE_CELLS[c]) // 120) % 2 == 0)
            for c in MINE_CELLS:
                if MINE_CELLS[c] is not None:
                    # 地雷隐身：只有被踩到进入引信后才会闪红显示
                    draw_mine(game_surf, c[0] * POINT, c[1] * POINT,
                              MINE_CELLS[c], frame)
            for bp in BARREL_PADS:
                draw_barrel(game_surf, bp[0] * POINT, bp[1] * POINT,
                             BARREL_FUSE.get(bp), frame, BARREL_HITS.get(bp, 0))
            for d in BARREL_DROPS:
                _tx, _ty, _due = d[0], d[1], d[2]
                _rem = max(0, _due - frame)
                _prog = 1.0 - _rem / max(1, BARREL_TELEGRAPH)
                _cx, _cy = (_tx + 1) * POINT + POINT // 2, (_ty + 1) * POINT + POINT // 2
                if (frame // 3) % 2 == 0:
                    pygame.draw.rect(game_surf, (232, 84, 62),
                                     (_tx * POINT + 1, _ty * POINT + 1, 3 * POINT - 2, 3 * POINT - 2),
                                     2, border_radius=6)
                _tmp = pygame.Surface((3 * POINT, 3 * POINT), pygame.SRCALPHA)
                draw_barrel(_tmp, 0, 0, False, frame)
                _sz = max(18, int(3 * POINT * (0.55 + 0.45 * _prog)))
                _small = pygame.transform.scale(_tmp, (_sz, _sz))
                game_surf.blit(_small, (_cx - _sz // 2,
                                        _cy - _sz // 2 - int((1.0 - _prog) * POINT * 3)))
            for c in GRASS_CELLS:
                draw_grass(game_surf, c[0] * POINT, c[1] * POINT)
            for pt in PORTAL_LIST:
                pt.draw(game_surf, frame)
            for pu in powerups:
                pu.draw(game_surf)
            for e in enemies:
                e.draw(game_surf, COLOR_ENEMY, state != "paused")

            if player is not None and player.hp > 0:
                player.draw(game_surf, COLOR_PLAYER, state != "paused")
                bounds = tank_bounds(player)
                pulse = round(2 * math.sin(frame / 6))
                if player.shield > 0:
                    pygame.draw.rect(game_surf, COLOR_PU_SHIELD, bounds.inflate(5 + pulse, 5 + pulse), 2, border_radius=3)
                if player.rapid_left > 0:
                    pygame.draw.rect(game_surf, COLOR_PU_RAPID, bounds.inflate(10 + pulse, 10 + pulse), 2, border_radius=3)
                if player.double_left > 0:
                    pygame.draw.rect(game_surf, COLOR_PU_DOUBLE, bounds.inflate(14 + pulse, 14 + pulse), 2, border_radius=3)
                if player.skill_active("invuln"):
                    pygame.draw.rect(game_surf, COLOR_HP, bounds.inflate(8 + pulse, 8 + pulse), 3, border_radius=3)
                if dev_mode and debug_panel.player_invincible:
                    pygame.draw.rect(game_surf, COLOR_ENEMY, bounds.inflate(12 + pulse, 12 + pulse), 2, border_radius=3)

            for b in bullets:
                b.draw(game_surf)
            for _bm in BEAMS:
                _age = frame - _bm[5]
                if _age > _bm[4]:
                    continue
                _bw = 10 if _age < 3 else 7
                pygame.draw.line(game_surf, (255, 110, 200), (_bm[0], _bm[1]), (_bm[2], _bm[3]), _bw)
                pygame.draw.line(game_surf, (255, 236, 250), (_bm[0], _bm[1]), (_bm[2], _bm[3]),
                                 max(2, _bw // 3))
            # 草丛盖在坦克和子弹上：里面藏着什么都看不清
            for c in GRASS_CELLS:
                draw_grass_top(game_surf, c[0] * POINT, c[1] * POINT)
            for _ex in list(EXPLOSIONS):
                if frame - _ex[2] >= 12:
                    EXPLOSIONS.remove(_ex)
                else:
                    _t = frame - _ex[2]
                    _a = max(40, 220 - _t * 16)
                    _tmp = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
                    for _c in _ex[3]:
                        _tmp.fill((255, 170, 80, _a),
                                  (_c[0] * POINT + 1, _c[1] * POINT + 1, POINT - 2, POINT - 2))
                    game_surf.blit(_tmp, (0, 0))

            # 把游戏画面贴到主屏幕指定位置
            screen.blit(game_surf, (GAME_OFFSET_X, GAME_OFFSET_Y))
            # 游戏区边框
            pygame.draw.rect(screen, PANEL_EDGE,
                             (GAME_OFFSET_X - 2, GAME_OFFSET_Y - 2, GAME_W + 4, GAME_H + 4), 2)

            # 左侧侧边栏
            if player is not None:
                hud_cap = (debug_panel.enemy_target if (dev_mode and debug_panel is not None)
                           else stage_enemy_cap(stage))
                draw_sidebar(screen, player, stage, score, frame,
                             len(enemies) if enemies is not None else 0, hud_cap)

            # 调试面板
            if dev_mode:
                debug_panel.draw(screen, stage, len(enemies))

            # 暂停按钮：放在侧边栏，不遮挡游戏画面
            if state == "playing":
                hov = pause_rect.collidepoint(pygame.mouse.get_pos())
                candy_pill(screen, pause_rect, "暂停", small_font,
                           CANDY_BLUE if hov else (96, 172, 255))

        # 全局遮罩与界面
        if state == "countdown":
            pygame.draw.rect(screen, (255, 255, 255),
                             (GAME_OFFSET_X - 2, GAME_OFFSET_Y - 2, GAME_W + 4, GAME_H + 4))
            if intro_timer > COUNTDOWN_FRAMES:
                rem = intro_timer - COUNTDOWN_FRAMES
                alpha = 255 if rem > HINT_FADE else int(255 * rem / HINT_FADE)
                draw_stage_intro(screen, stage, small_font, COLOR_PLAYER_BULLET,
                                 GAME_OFFSET_X + GAME_W // 2, SCREEN_H // 2, alpha,
                                 hint_frames_for(stage) - rem)
            else:
                if intro_timer <= FPS:
                    label = big_font.render("GO!", True, COLOR_HP)
                else:
                    secs = max(1, math.ceil(intro_timer / FPS))
                    label = big_font.render(str(secs), True, TEXT_MAIN)
                screen.blit(label, label.get_rect(center=(GAME_OFFSET_X + GAME_W // 2, SCREEN_H // 2)))
                sub = small_font.render("准备战斗", True, TEXT_SUB)
                screen.blit(sub, sub.get_rect(center=(GAME_OFFSET_X + GAME_W // 2, SCREEN_H // 2 + 52)))

        if state == "resume":
            overlay = pygame.Surface((GAME_W + 4, GAME_H + 4), pygame.SRCALPHA)
            overlay.fill((255, 255, 255, 150))
            screen.blit(overlay, (GAME_OFFSET_X - 2, GAME_OFFSET_Y - 2))
            if resume_timer <= FPS:
                label = big_font.render("GO!", True, COLOR_HP)
            else:
                secs = max(1, math.ceil(resume_timer / FPS))
                label = big_font.render(str(secs), True, TEXT_MAIN)
            screen.blit(label, label.get_rect(center=(GAME_OFFSET_X + GAME_W // 2, SCREEN_H // 2)))
            sub = small_font.render("继续战斗", True, TEXT_SUB)
            screen.blit(sub, sub.get_rect(center=(GAME_OFFSET_X + GAME_W // 2, SCREEN_H // 2 + 52)))

        if state == "paused":
            overlay = pygame.Surface((GAME_W + 4, GAME_H + 4), pygame.SRCALPHA)
            overlay.fill((255, 255, 255, 168))
            screen.blit(overlay, (GAME_OFFSET_X - 2, GAME_OFFSET_Y - 2))
            label = glow_text(big_font, "已暂停", TEXT_MAIN, shade(TEXT_MAIN, 0.4), 3)
            screen.blit(label, label.get_rect(center=(GAME_OFFSET_X + GAME_W // 2, SCREEN_H // 2 - 96)))
            mouse_pos = pygame.mouse.get_pos()
            # 鼠标悬停跟随高亮，键盘选择也保留
            if pause_btn_continue.collidepoint(mouse_pos):
                pause_sel = 0
            elif pause_btn_menu.collidepoint(mouse_pos):
                pause_sel = 1
            for idx, (rect, text) in enumerate(((pause_btn_continue, "继续游戏"),
                                                (pause_btn_menu, "返回主菜单"))):
                draw_button(screen, rect, text, font, mouse_pos)
                if idx == pause_sel:
                    pygame.draw.rect(screen, TEXT_MAIN, rect.inflate(8, 8), 2, border_radius=13)
            sub = small_font.render("点击按钮，或用 ↑ ↓ 选择、回车确认，Esc 退出本局", True, TEXT_SUB)
            screen.blit(sub, sub.get_rect(center=(GAME_OFFSET_X + GAME_W // 2, SCREEN_H // 2 + 158)))

        if state == "exit_ask":
            overlay = pygame.Surface((GAME_W + 4, GAME_H + 4), pygame.SRCALPHA)
            overlay.fill((255, 255, 255, 178))
            screen.blit(overlay, (GAME_OFFSET_X - 2, GAME_OFFSET_Y - 2))
            label = glow_text(big_font, "退出本局？", TEXT_MAIN, shade(TEXT_MAIN, 0.4), 3)
            screen.blit(label, label.get_rect(center=(game_cx, SCREEN_H // 2 - 120)))
            msg = font.render(f"当前得分 {score} 分，是否记录本次得分？", True, TEXT_SUB)
            screen.blit(msg, msg.get_rect(center=(game_cx, SCREEN_H // 2 - 46)))
            draw_button(screen, exit_record_rect, "记录并退出", font)
            draw_button(screen, exit_no_record_rect, "不记录直接退出", font)
            draw_small_btn(screen, exit_cancel_rect, "取消（继续暂停）", small_font)
            sub = small_font.render("回车 / Y 记录并退出；N 不记录退出；Esc 取消", True, TEXT_SUB)
            screen.blit(sub, sub.get_rect(center=(game_cx, SCREEN_H // 2 + 210)))

        if state == "stage_clear":
            overlay = pygame.Surface((GAME_W + 4, GAME_H + 4), pygame.SRCALPHA)
            overlay.fill((255, 255, 255, 168))
            screen.blit(overlay, (GAME_OFFSET_X - 2, GAME_OFFSET_Y - 2))
            label = glow_text(big_font, f"第{stage}关完成", TEXT_MAIN, shade(TEXT_MAIN, 0.4), 3)
            screen.blit(label, label.get_rect(center=(game_cx, SCREEN_H // 2 - 130)))
            msg = font.render(f"当前得分 {score} 分", True, TEXT_SUB)
            screen.blit(msg, msg.get_rect(center=(game_cx, SCREEN_H // 2 - 58)))
            draw_button(screen, clear_next_rect, "下一关", font)
            draw_button(screen, clear_exit_rect, "退出并记录得分", font)
            sub = small_font.render("回车 / 点击：进入下一关    Esc：退出并记录当前得分", True, TEXT_SUB)
            screen.blit(sub, sub.get_rect(center=(game_cx, SCREEN_H // 2 + 160)))

        if state == "select_skill":
            veil = pygame.Surface((GAME_W + 4, GAME_H + 4), pygame.SRCALPHA)
            veil.fill((255, 252, 246, 208))
            screen.blit(veil, (GAME_OFFSET_X - 2, GAME_OFFSET_Y - 2))
            title = glow_text(big_font, "选择大招", COLOR_PLAYER, shade(COLOR_PLAYER, 0.45), 3)
            screen.blit(title, title.get_rect(center=(game_cx, 110)))
            sub = small_font.render("冲刺为自带技能；所选技能按小键盘 2 释放", True, TEXT_SUB)
            screen.blit(sub, sub.get_rect(center=(game_cx, 160)))
            meta_colors = {"shotgun": (255, 140, 60), "ball": COLOR_PLAYER_BULLET, "invuln": COLOR_HP,
                           "laser": (219, 92, 171), "slow": (72, 170, 200), "homing": (255, 110, 90)}
            for kind, rect in skill_rects.items():
                meta = SKILLS[kind]
                mc = meta_colors[kind]
                hover = rect.collidepoint(pygame.mouse.get_pos())
                if hover:
                    pygame.draw.rect(screen, shade(mc, 0.5), rect.inflate(6, 6), border_radius=13)
                pygame.draw.rect(screen, shade(PANEL_BG, 1.18) if hover else PANEL_BG, rect, border_radius=12)
                pygame.draw.rect(screen, mc, rect, 2, border_radius=12)
                pygame.draw.rect(screen, shade(mc, 0.35), rect.inflate(-10, -10), border_radius=8)
                nm = glow_text(font, meta["name"], mc, shade(mc, 0.5), 1)
                screen.blit(nm, nm.get_rect(center=(rect.centerx, rect.y + 42)))
                ds = small_font.render(meta["desc"], True, TEXT_SUB)
                screen.blit(ds, ds.get_rect(center=(rect.centerx, rect.y + 84)))
                cd = small_font.render(f"冷却 {meta['cd'] // FPS}s", True, TEXT_SUB)
                screen.blit(cd, cd.get_rect(center=(rect.centerx, rect.y + 120)))

        if state == "dev_select":
            overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            overlay.fill((255, 255, 255, 150))
            screen.blit(overlay, (0, 0))
            draw_panel(screen, dev_popup_rect)
            title = font.render("选择起始阶段", True, TEXT_MAIN)
            screen.blit(title, title.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2 - 150)))
            for s, rect in dev_pop_btns.items():
                draw_button(screen, rect, f"阶段 {s}", small_font)
            draw_small_btn(screen, dev_cancel_rect, "取消", small_font)

        if state == "menu":
            frame += 1
            draw_menu_bg(screen, frame)
            draw_menu_ground(screen, frame)
            title = glow_text(menu_title_font, "坦克大战", CANDY_BLUE, shade(CANDY_BLUE, 0.45), 4)
            screen.blit(title, title.get_rect(center=(SCREEN_W // 2, 180)))
            scene_rect = pygame.Rect(SCREEN_W // 2 - 320, 246, 640, 176)
            draw_menu_scene(screen, scene_rect, frame)

            pulse = int(round(3 + 3 * abs(((frame % 80) / 40.0) - 1.0)))
            halo = start_rect.inflate(pulse * 2, pulse * 2)
            pygame.draw.rect(screen, shade(CANDY_BLUE, 1.6), halo, border_radius=18)
            draw_candy_btn(screen, start_rect, "开始游戏", font, True)

            hint_pairs = [("移动：方向键 / WASD", SCREEN_W // 2 - 122, 446),
                          ("开火：空格 / 鼠标", SCREEN_W // 2 + 122, 446),
                          ("冲刺：小键盘 1", SCREEN_W // 2 - 122, 472),
                          ("大招：小键盘 2", SCREEN_W // 2 + 122, 472),
                          ("暂停 / 继续：数字键 4", SCREEN_W // 2, 498)]
            for text, cx, cy in hint_pairs:
                hint = small_font.render(text, True, TEXT_SUB)
                screen.blit(hint, hint.get_rect(center=(cx, cy)))

            draw_candy_btn(screen, dev_btn_rect, "开发者模式", menu_chip_font, False)
            draw_candy_btn(screen, set_btn_rect, "设置", small_font, False)
            draw_candy_btn(screen, lb_btn_rect, "排行榜", small_font, False)

            # 点开后：固定位置的悬浮窗 + 半透明遮罩
            if lb_open:
                overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
                overlay.fill((255, 255, 255, 150))
                screen.blit(overlay, (0, 0))
                shadow = lb_float_rect.inflate(26, 26)
                sh = pygame.Surface(shadow.size, pygame.SRCALPHA)
                pygame.draw.rect(sh, (30, 36, 62, 60), sh.get_rect(), border_radius=20)
                screen.blit(sh, shadow)
                draw_board(screen, lb_float_rect.x, lb_float_rect.y,
                           lb_float_rect.width, lb_float_rect.height)
                # 右上角关闭 ×
                pygame.draw.rect(screen, (238, 233, 225), lb_close_rect, border_radius=6)
                pygame.draw.rect(screen, DEV_BTN_EDGE, lb_close_rect, 1, border_radius=6)
                xc = small_font.render("×", True, TEXT_MAIN)
                screen.blit(xc, xc.get_rect(center=lb_close_rect.center))
                # 底部清除按钮
                draw_candy_btn(screen, lb_clear_rect, "清除记录", small_font, False)

        elif state == "over":
            panel_x = 150
            board_x = 680
            panel = pygame.Rect(panel_x, 80, 390, 560)
            draw_panel(screen, panel)
            title = glow_text(big_font, "游戏结束", COLOR_ENEMY, shade(COLOR_ENEMY, 0.45), 3)
            screen.blit(title, title.get_rect(center=(panel_x + 195, 150)))
            
            result = font.render(f"本局分数 {score}", True, COLOR_PLAYER_BULLET)
            screen.blit(result, result.get_rect(center=(panel_x + 195, 255)))
            mins, secs = divmod(int(frame // FPS), 60)
            time_txt = small_font.render(f"存活 {mins:02d}:{secs:02d}", True, TEXT_SUB)
            screen.blit(time_txt, time_txt.get_rect(center=(panel_x + 195, 310)))
            best = max((e.get("score", 0) for e in leaderboard), default=0)
            best_txt = small_font.render(f"历史最佳 {best} 分", True, TEXT_SUB)
            screen.blit(best_txt, best_txt.get_rect(center=(panel_x + 195, 340)))
            # 本局名次（实时榜单里的位置）
            if recent_entry is not None and recent_entry in leaderboard:
                rank = leaderboard.index(recent_entry) + 1
                rank_col = COLOR_HP if rank == 1 else COLOR_PLAYER_BULLET
                rank_txt = small_font.render(f"本局排名 第 {rank} 名", True, rank_col)
            else:
                rank_txt = small_font.render("本局未进前十", True, TEXT_SUB)
            screen.blit(rank_txt, rank_txt.get_rect(center=(panel_x + 195, 378)))

            draw_candy_btn(screen, again_rect, "再来一次", font, True)
            draw_candy_btn(screen, over_menu_rect, "返回主菜单", small_font, False)
            draw_candy_btn(screen, over_quit_rect, "退出游戏", small_font, False)
            draw_board(screen, board_x, 80, highlight=recent_entry)
            draw_candy_btn(screen, lb_clear_over_rect, "清除记录", small_font, False)

        # 清除记录的确认框（覆盖在最上层）
        if confirm_clear:
            overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            overlay.fill((255, 255, 255, 158))
            screen.blit(overlay, (0, 0))
            draw_panel(screen, confirm_rect)
            q1 = font.render("确认清除排行榜记录？", True, TEXT_MAIN)
            screen.blit(q1, q1.get_rect(center=(confirm_rect.centerx, confirm_rect.y + 62)))
            q2 = small_font.render("清除后无法恢复，历史成绩将全部删除", True, TEXT_SUB)
            screen.blit(q2, q2.get_rect(center=(confirm_rect.centerx, confirm_rect.y + 108)))
            draw_button(screen, confirm_yes, "确认清除", font)
            draw_small_btn(screen, confirm_no, "取消", small_font)

        if settings_open:
            draw_settings_panel()
        bgm_update()
        pygame.display.flip()
        clock.tick(FPS)
    pygame.quit()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        _tb = traceback.format_exc()
        _dir = os.path.dirname(os.path.abspath(__file__))
        try:
            with open(os.path.join(_dir, "tank_error.log"), "w", encoding="utf-8") as _f:
                _f.write(_tb)
        except Exception:
            pass
        try:
            from tkinter import messagebox
            messagebox.showerror("坦克大战：启动/运行出错", _tb[-1800:])
        except Exception:
            pass
        raise
