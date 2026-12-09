from settings import (AIR, HPLAT_DIST, HPLAT_SPEED, PLATFORM, ROWS, SOLID, TILE,
                      VPLAT_DIST, VPLAT_SPEED)

import pygame

from sprites import FallingPlank, MovingPlatform

LEGEND = {"#": SOLID, "=": PLATFORM, "^": -1, "D": SOLID}


class Builder:
    def __init__(self, width):
        self.w = width
        self.g = [["." for _ in range(width)] for _ in range(ROWS)]

    def ground(self, x0, x1):
        for x in range(x0, x1 + 1):
            self.g[ROWS - 1][x] = "#"
            self.g[ROWS - 2][x] = "#"

    def block(self, x, y):
        self.g[y][x] = "#"

    def platform(self, x0, x1, y):
        for x in range(x0, x1 + 1):
            self.g[y][x] = "="

    def spike(self, x):
        self.g[ROWS - 1][x] = "^"

    def spike_row(self, x0, x1):
        for x in range(x0, x1 + 1):
            self.spike(x)

    def set(self, x, y, char):
        self.g[y][x] = char

    def door(self, x):
        for y in range(8, ROWS - 2):
            self.g[y][x] = "D"

    def rows(self):
        return ["".join(r) for r in self.g]

    def falling_plank(self, x0, x1, y):
        for x in range(x0, x1 + 1):
            self.g[y][x] = "-"

    def hplat(self, x0, x1, y):
        for x in range(x0, x1 + 1):
            self.g[y][x] = "~"

    def vplat(self, x0, x1, y):
        for x in range(x0, x1 + 1):
            self.g[y][x] = "|"


class Level:
    def __init__(self, rows, name, theme):
        self.name = name
        self.theme = theme
        w = max(len(r) for r in rows)
        self.width_px = w * TILE
        self.grid = []
        self.player_start = (0, 0)
        self.coins = []
        self.enemies = []
        self.spike_rects = []
        self.key = None
        self.door_tiles = []
        self.flag = None
        self.star = None
        self.platforms = []
        self.planks = []
        for y, row in enumerate(rows):
            self.grid.append(list(row.ljust(w)))
        self._scan()

    def _scan(self):
        # Single pass: scan for entities and dynamic platforms/planks
        for y, row in enumerate(self.grid):
            x = 0
            while x < len(row):
                c = row[x]
                cx = x * TILE + TILE // 2

                # Static entities
                if c == "P":
                    self.player_start = (cx, (y + 1) * TILE)
                    x += 1
                elif c == "C":
                    self.coins.append((cx, y * TILE + TILE // 2))
                    x += 1
                elif c == "E":
                    self.enemies.append(("walker", cx, (y + 1) * TILE))
                    x += 1
                elif c == "M":
                    self.enemies.append(("flyer", cx, y * TILE + TILE // 2))
                    x += 1
                elif c == "K":
                    self.key = (cx, y * TILE + TILE // 2)
                    x += 1
                elif c == "S":
                    self.star = (cx, y * TILE + TILE // 2)
                    x += 1
                elif c == "D":
                    self.door_tiles.append((x, y))
                    x += 1
                elif c == "F":
                    self.flag = (cx, y * TILE + TILE // 2)
                    x += 1
                elif c == "^":
                    self.spike_rects.append(pygame.Rect(x * TILE + 2, y * TILE, TILE - 4, TILE))
                    x += 1
                # Dynamic platforms (~ horizontal, | vertical)
                elif c in ("~", "|"):
                    x1 = x
                    while x1 + 1 < len(row) and row[x1 + 1] == c:
                        x1 += 1
                    w = (x1 - x + 1) * TILE
                    if c == "~":
                        self.platforms.append(MovingPlatform(
                            x * TILE, y * TILE, w, "x", HPLAT_DIST, HPLAT_SPEED))
                    else:
                        self.platforms.append(MovingPlatform(
                            x * TILE, y * TILE, w, "y", VPLAT_DIST, VPLAT_SPEED))
                    for i in range(x, x1 + 1):
                        row[i] = "."
                    x = x1 + 1
                # Falling planks
                elif c == "-":
                    x1 = x
                    while x1 + 1 < len(row) and row[x1 + 1] == "-":
                        x1 += 1
                    w = (x1 - x + 1) * TILE
                    self.planks.append(FallingPlank(x * TILE, y * TILE, w))
                    for i in range(x, x1 + 1):
                        row[i] = "."
                    x = x1 + 1
                else:
                    x += 1

    def tile(self, tx, ty):
        if tx < 0 or tx >= len(self.grid[0]) or ty < 0 or ty >= len(self.grid):
            return AIR
        return LEGEND.get(self.grid[ty][tx], AIR)

    def solid(self, tx, ty):
        # Inline the tile check to avoid function call overhead
        if tx < 0 or tx >= len(self.grid[0]) or ty < 0 or ty >= len(self.grid):
            return False
        c = self.grid[ty][tx]
        return LEGEND.get(c, AIR) == SOLID or c == "D"

    def clear_door(self):
        for tx, ty in self.door_tiles:
            self.grid[ty][tx] = "."
        self.door_tiles = []


def level1():
    b = Builder(180)
    b.ground(0, 13)
    b.ground(17, 37)
    b.ground(41, 59)
    b.ground(63, 89)
    b.ground(93, 120)
    b.ground(124, 152)
    b.ground(157, 179)
    b.set(2, 11, "P")
    b.spike_row(14, 16)
    b.set(14, 9, "C"); b.set(15, 9, "C"); b.set(16, 9, "C")
    b.set(6, 11, "E")
    b.platform(20, 23, 10)
    b.set(21, 9, "C"); b.set(22, 9, "C")
    b.set(26, 9, "C"); b.set(28, 9, "C"); b.set(30, 9, "C")
    b.set(22, 11, "E")
    b.block(30, 9); b.block(31, 9)
    b.set(31, 8, "C")
    b.platform(33, 35, 9)
    b.set(34, 8, "K")
    b.door(36)
    b.spike_row(38, 40)
    b.set(38, 9, "C"); b.set(39, 9, "C"); b.set(40, 9, "C")
    b.platform(38, 40, 7)
    b.set(42, 11, "E")
    b.block(45, 10); b.block(46, 10); b.block(47, 10)
    b.set(46, 9, "C")
    b.set(52, 9, "S")
    b.platform(61, 64, 10)
    b.set(62, 9, "C"); b.set(63, 9, "C")
    b.set(66, 11, "E")
    b.block(68, 10); b.block(69, 9); b.block(70, 8)
    b.block(70, 9); b.block(70, 10)
    b.set(70, 7, "C")
    b.platform(73, 76, 9)
    b.set(74, 8, "C"); b.set(75, 8, "C")
    b.set(79, 9, "M")
    b.block(82, 10); b.block(83, 10)
    b.set(82, 9, "C"); b.set(83, 9, "C")
    b.set(85, 11, "E")
    # --- NEW: falling planks across a spike pit ---
    b.spike_row(90, 92)
    b.falling_plank(90, 91, 10)
    b.falling_plank(92, 92, 10)
    b.set(91, 9, "C")
    b.set(96, 9, "C"); b.set(98, 9, "C"); b.set(100, 9, "C")
    b.set(102, 11, "E")
    b.block(106, 10); b.block(107, 10)
    b.set(107, 9, "C")
    b.platform(111, 114, 9)
    b.set(112, 8, "C"); b.set(113, 8, "C")
    b.set(118, 11, "E")
    # --- NEW: moving platform over a spike pit ---
    b.spike_row(121, 123)
    b.hplat(121, 123, 10)
    b.set(122, 9, "C")
    # --- NEW: vertical lift up to a high ledge ---
    b.vplat(126, 128, 10)
    b.set(127, 9, "C")
    b.platform(132, 134, 7)
    b.set(133, 6, "C")
    b.set(138, 9, "C"); b.set(140, 9, "C"); b.set(142, 9, "C")
    b.set(144, 11, "E")
    b.block(146, 10); b.block(147, 10)
    b.set(147, 9, "C")
    # --- NEW: final falling planks over spikes ---
    b.spike_row(153, 156)
    b.falling_plank(153, 154, 10)
    b.falling_plank(156, 156, 10)
    b.set(155, 9, "C")
    b.set(161, 11, "E")
    b.set(165, 9, "C"); b.set(167, 9, "C")
    b.set(172, 11, "F")
    return Level(b.rows(), "Green Hills", "grass")


def level2():
    b = Builder(200)
    b.ground(0, 8); b.ground(12, 20); b.ground(24, 30)
    b.ground(34, 46); b.ground(50, 69); b.ground(73, 99)
    b.ground(104, 130); b.ground(134, 162); b.ground(166, 199)
    b.set(2, 11, "P")
    b.set(6, 11, "E")
    b.spike_row(9, 11)
    b.set(9, 9, "C"); b.set(10, 9, "C"); b.set(11, 9, "C")
    b.set(16, 11, "E")
    b.set(18, 9, "M")
    b.platform(21, 23, 9)
    b.set(21, 8, "C"); b.set(22, 8, "C"); b.set(23, 8, "C")
    b.spike_row(31, 33)
    b.set(31, 9, "C"); b.set(33, 9, "C")
    b.platform(31, 33, 8)
    b.set(26, 11, "E")
    b.platform(26, 28, 9)
    b.set(27, 8, "C")
    b.set(36, 11, "E")
    b.platform(38, 40, 9)
    b.set(39, 8, "K")
    b.door(42)
    b.spike_row(47, 49)
    b.platform(47, 49, 8)
    b.set(47, 7, "C"); b.set(48, 7, "C"); b.set(49, 7, "C")
    b.set(52, 11, "E")
    b.platform(55, 57, 9)
    b.set(56, 8, "C")
    b.set(60, 9, "C"); b.set(62, 9, "C"); b.set(64, 9, "C")
    b.set(54, 9, "S")
    b.platform(71, 74, 9)
    b.set(72, 8, "C"); b.set(73, 8, "C")
    b.set(77, 11, "E")
    b.block(80, 10); b.block(81, 10); b.block(82, 10)
    b.set(81, 9, "C")
    b.platform(85, 88, 8)
    b.set(86, 7, "C"); b.set(87, 7, "C")
    b.set(91, 9, "M")
    b.set(94, 11, "E")
    b.platform(95, 97, 9)
    b.set(96, 8, "C")
    # --- NEW: falling planks across a spike pit ---
    b.spike_row(100, 103)
    b.falling_plank(100, 101, 9)
    b.falling_plank(103, 103, 9)
    b.set(101, 8, "C")
    b.set(106, 9, "C"); b.set(108, 9, "C"); b.set(110, 9, "C")
    b.set(112, 11, "E")
    b.block(116, 10); b.block(117, 10)
    b.set(117, 9, "C")
    b.platform(121, 124, 9)
    b.set(122, 8, "C"); b.set(123, 8, "C")
    b.set(128, 11, "E")
    # --- NEW: moving platform over a spike pit ---
    b.spike_row(131, 133)
    b.hplat(131, 133, 9)
    b.set(132, 8, "C")
    # --- NEW: vertical lift to a high passage ---
    b.vplat(137, 139, 9)
    b.set(138, 8, "C")
    b.platform(143, 145, 6)
    b.set(144, 5, "C")
    b.set(148, 9, "C"); b.set(150, 9, "C"); b.set(152, 9, "C")
    b.set(149, 11, "E")
    b.block(156, 10); b.block(157, 10); b.block(158, 10)
    b.set(157, 9, "C")
    # --- NEW: final falling planks over spikes ---
    b.spike_row(163, 165)
    b.falling_plank(163, 164, 9)
    b.falling_plank(165, 165, 9)
    b.set(164, 8, "C")
    b.set(170, 11, "E")
    b.platform(175, 177, 9)
    b.set(176, 8, "C")
    b.set(182, 9, "M")
    b.platform(188, 190, 8)
    b.set(189, 7, "C")
    b.set(194, 11, "E")
    b.set(197, 11, "F")
    return Level(b.rows(), "Cavern", "cave")


def level3():
    b = Builder(220)
    for x0, x1 in ((0, 4), (8, 12), (16, 20), (24, 28), (32, 36),
                   (40, 44), (48, 52), (56, 60), (64, 68), (72, 79),
                   (80, 84), (88, 92), (96, 100), (104, 109)):
        b.ground(x0, x1)
    b.set(2, 11, "P")
    pits = ((5, 7), (13, 15), (21, 23), (29, 31), (37, 39),
            (45, 47), (53, 55), (61, 63), (69, 71), (85, 87),
            (93, 95), (101, 103))
    rows = (10, 9, 10, 9, 10, 9, 10, 9, 9, 10, 9, 9)
    for (x0, x1), r in zip(pits, rows):
        b.spike_row(x0, x1)
        b.platform(x0, x1, r)
        b.set(x0 + 1, r - 1, "C")
    b.set(1, 11, "E")
    for x in (10, 18, 26, 34, 42, 50, 58, 66, 74, 82, 90, 98):
        b.set(x, 11, "E")
    b.set(12, 8, "M"); b.set(30, 8, "M"); b.set(46, 8, "M"); b.set(62, 8, "M")
    b.set(78, 8, "M"); b.set(94, 8, "M")
    b.platform(64, 66, 9)
    b.set(65, 8, "K")
    b.door(68)
    for x in (72, 74, 76, 78):
        b.set(x, 9, "C")
    b.set(51, 9, "S")
    # --- NEW ---
    for x0, x1 in ((110, 116), (120, 124), (128, 132), (136, 140),
                   (144, 148), (152, 159), (164, 172), (176, 180),
                   (184, 188), (192, 196), (200, 207), (208, 219)):
        b.ground(x0, x1)
    b.set(113, 9, "C")
    b.set(114, 11, "E")
    b.spike_row(117, 119)
    b.falling_plank(117, 118, 9)
    b.falling_plank(119, 119, 9)
    b.set(118, 8, "C")
    b.set(121, 9, "C"); b.set(123, 9, "C")
    b.spike_row(125, 127)
    b.hplat(125, 127, 9)
    b.set(126, 8, "C")
    b.vplat(129, 131, 9)
    b.set(130, 8, "C")
    b.spike_row(133, 135)
    b.platform(133, 135, 9)
    b.set(134, 8, "C")
    b.platform(137, 139, 6)
    b.set(138, 5, "C")
    b.spike_row(141, 143)
    b.platform(141, 143, 9)
    b.set(142, 8, "C")
    b.set(145, 11, "E")
    b.set(146, 9, "C")
    b.spike_row(149, 151)
    b.platform(149, 151, 9)
    b.set(150, 8, "C")
    b.block(154, 10); b.block(155, 10)
    b.set(155, 9, "C")
    b.set(157, 11, "E")
    # --- NEW: falling planks over spikes ---
    b.spike_row(160, 163)
    b.falling_plank(160, 161, 9)
    b.falling_plank(163, 163, 9)
    b.set(161, 8, "C")
    b.set(166, 11, "E")
    b.set(169, 9, "C")
    # --- NEW: moving platform over spikes ---
    b.spike_row(173, 175)
    b.hplat(173, 175, 9)
    b.set(174, 8, "C")
    b.set(177, 9, "M")
    b.set(178, 9, "C")
    b.spike_row(181, 183)
    b.platform(181, 183, 9)
    b.set(182, 8, "C")
    b.set(185, 11, "E")
    b.set(186, 9, "C")
    b.spike_row(189, 191)
    b.platform(189, 191, 9)
    b.set(190, 8, "C")
    b.set(193, 11, "E")
    b.spike_row(197, 199)
    b.platform(197, 199, 9)
    b.set(198, 8, "C")
    b.block(202, 10); b.block(203, 10)
    b.set(203, 9, "C"); b.set(205, 9, "C")
    b.set(210, 11, "E")
    b.set(212, 9, "C")
    b.set(215, 11, "F")
    return Level(b.rows(), "Ember Keep", "lava")


LEVELS = [level1, level2, level3]
