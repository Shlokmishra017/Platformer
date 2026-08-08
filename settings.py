WIDTH, HEIGHT = 960, 560
FPS = 60
TILE = 40
ROWS = HEIGHT // TILE

GRAVITY = 2400
MAX_FALL = 1200
PLAYER_ACCEL = 3000
PLAYER_FRICTION = 2600
MAX_SPEED = 330
JUMP_VEL = -780
COYOTE_TIME = 0.1
JUMP_BUFFER = 0.12

ENEMY_SPEED = 72
STOMP_BOUNCE = -430

FIREBALL_SPEED = 480
FIREBALL_COOLDOWN = 0.5
FIREBALL_LIFE = 1.8

DASH_SPEED = 700
DASH_TIME = 0.16
DASH_COOLDOWN = 0.8

START_DELAY = 2.0

LEVEL_TIME = 180.0

# moving / falling platforms
HPLAT_DIST = 160
HPLAT_SPEED = 100
VPLAT_DIST = 100
VPLAT_SPEED = 85
FALL_DELAY = 0.7
SHAKE_TIME = 0.35
FALL_RESPAWN = 3.0

AIR = 0
SOLID = 1
PLATFORM = 2

THEMES = {
    "grass": {
        "sky_top": (90, 200, 235),
        "sky_bot": (175, 238, 240),
        "hill": (85, 165, 95),
        "hill2": (65, 145, 85),
        "solid": (66, 140, 66),
        "solid_top": (125, 210, 110),
        "platform": (160, 120, 80),
        "spike": (185, 190, 195),
        "cloud": (255, 255, 255),
        "tree": (60, 140, 70),
        "trunk": (110, 78, 52),
    },
    "cave": {
        "sky_top": (38, 28, 52),
        "sky_bot": (95, 72, 112),
        "hill": (55, 48, 75),
        "hill2": (38, 32, 58),
        "solid": (98, 92, 118),
        "solid_top": (155, 150, 180),
        "platform": (125, 105, 85),
        "spike": (205, 205, 215),
        "cloud": (120, 118, 148),
        "tree": (72, 66, 98),
        "trunk": (96, 84, 118),
    },
    "lava": {
        "sky_top": (58, 22, 24),
        "sky_bot": (165, 72, 42),
        "hill": (85, 32, 32),
        "hill2": (62, 24, 26),
        "solid": (112, 56, 56),
        "solid_top": (215, 115, 85),
        "platform": (125, 82, 62),
        "spike": (255, 150, 70),
        "cloud": (70, 55, 52),
        "tree": (70, 45, 42),
        "trunk": (58, 38, 34),
    },
}
