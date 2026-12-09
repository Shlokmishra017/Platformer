import math
import os
import pickle
import random
import sys

import pygame

from levels import LEVELS
from particles import ParticleSystem
from settings import (FIREBALL_COOLDOWN, LEVEL_TIME, START_DELAY, STOMP_BOUNCE,
                      THEMES, TILE, WIDTH, HEIGHT, FPS)
from sprites import Coin, Door, Fireball, Flag, Flyer, Key, Player, Star, Walker

BEST_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "best_score.txt")
SOUND_CACHE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sound_cache.pkl")

# Cached surfaces
_BACKGROUND_CACHE = {}
_COIN_HUD_SURF = None
_PANEL_CACHE = {}
_VIGNETTE_SURF = None
_FLASH_SURF = None


def load_best():
    try:
        with open(BEST_FILE, "r") as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return 0


def save_best(value):
    try:
        with open(BEST_FILE, "w") as f:
            f.write(str(value))
    except OSError:
        pass


def _load_sound_cache():
    try:
        with open(SOUND_CACHE_FILE, "rb") as f:
            return pickle.load(f)
    except (OSError, pickle.PickleError, EOFError):
        return None


def _save_sound_cache(data):
    try:
        with open(SOUND_CACHE_FILE, "wb") as f:
            pickle.dump(data, f)
    except OSError:
        pass


def _get_background(theme_name, w, h):
    """Get or create cached background gradient surface."""
    key = (theme_name, w, h)
    if key not in _BACKGROUND_CACHE:
        theme = THEMES[theme_name]
        surf = pygame.Surface((w, h))
        for i in range(h):
            t = i / h
            r = int(theme["sky_top"][0] + (theme["sky_bot"][0] - theme["sky_top"][0]) * t)
            g = int(theme["sky_top"][1] + (theme["sky_bot"][1] - theme["sky_top"][1]) * t)
            b = int(theme["sky_top"][2] + (theme["sky_bot"][2] - theme["sky_top"][2]) * t)
            pygame.draw.line(surf, (r, g, b), (0, i), (w, i))
        _BACKGROUND_CACHE[key] = surf
    return _BACKGROUND_CACHE[key]


def _get_coin_hud():
    """Get or create cached coin HUD surface."""
    global _COIN_HUD_SURF
    if _COIN_HUD_SURF is None:
        _COIN_HUD_SURF = pygame.Surface((24, 30), pygame.SRCALPHA)
        Coin(12, 15).draw(_COIN_HUD_SURF, -12)
    return _COIN_HUD_SURF


def _get_panel(w, h):
    """Get or create cached panel surface."""
    key = (w, h)
    if key not in _PANEL_CACHE:
        panel = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(panel, (0, 0, 0, 170), panel.get_rect(), border_radius=14)
        _PANEL_CACHE[key] = panel
    return _PANEL_CACHE[key]


def _get_vignette(w, h):
    """Get or create cached vignette surface."""
    global _VIGNETTE_SURF
    if _VIGNETTE_SURF is None:
        _VIGNETTE_SURF = pygame.Surface((w, h), pygame.SRCALPHA)
        cx, cy = w // 2, h // 2
        max_r = max(w, h)
        for r in range(max_r, 0, -8):
            alpha = int(90 * (1.0 - r / max_r) ** 1.5)
            pygame.draw.circle(_VIGNETTE_SURF, (0, 0, 0, alpha), (cx, cy), r, 8)
    return _VIGNETTE_SURF


def _get_flash_surf(w, h):
    """Get or create cached flash surface."""
    global _FLASH_SURF
    if _FLASH_SURF is None:
        _FLASH_SURF = pygame.Surface((w, h))
        _FLASH_SURF.fill((255, 170, 170))
    return _FLASH_SURF


def draw_heart(surface, x, y, s=16, full=True):
    c = (235, 70, 80) if full else (90, 40, 45)
    pygame.draw.circle(surface, c, (x - s // 2, y - s // 4), int(s / 2.2))
    pygame.draw.circle(surface, c, (x + s // 2, y - s // 4), int(s / 2.2))
    pygame.draw.polygon(surface, c, [(x - s // 2, y), (x + s // 2, y), (x, y + s)])


def standing_on(player_rect, plat):
    return (player_rect.bottom <= plat.rect.top + 8 and
            player_rect.bottom >= plat.rect.top - 4 and
            player_rect.right > plat.rect.left + 2 and
            player_rect.left < plat.rect.right - 2)


class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Super Pixel Quest")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font_big = pygame.font.Font(None, 72)
        self.font_mid = pygame.font.Font(None, 40)
        self.font_small = pygame.font.Font(None, 26)
        self.font_tiny = pygame.font.Font(None, 20)
        self.best = load_best()
        self.sounds = self._make_sounds()
        self.particles = ParticleSystem()
        self.state = "start"
        self.shake = 0.0
        self.flash = 0.0
        self.paused = False
        self.level_bonus = 0
        self.inputs = {"left": False, "right": False, "down": False, "jump": False,
                       "shoot": False, "dash": False}
        self.fireballs = []
        self.load_level(0)

    def _make_sounds(self):
        cache = _load_sound_cache()
        sounds = {}
        try:
            pygame.mixer.init()
            if cache is not None:
                # Recreate Sound objects from cached raw audio data
                for name, audio_data in cache.items():
                    sounds[name] = pygame.mixer.Sound(buffer=audio_data)
                return sounds

            # Generate sounds and cache raw audio data
            raw_sounds = {}
            sound_defs = [
                ("jump", 720, 0.09, 0.3, False, False),
                ("coin", 1320, 0.1, 0.4, False, False),
                ("stomp", 220, 0.12, 0.5, False, False),
                ("key", 990, 0.12, 0.4, False, False),
                ("door", 520, 0.25, 0.5, True, False),
                ("die", 260, 0.5, 0.55, True, False),
                ("win", 880, 0.35, 0.5, False, True),
                ("shoot", 620, 0.12, 0.35, True, False),
                ("hit", 340, 0.16, 0.45, True, False),
                ("dash", 980, 0.1, 0.3, False, True),
                ("star", 1040, 0.22, 0.4, False, True),
            ]
            for name, freq, duration, volume, descend, square in sound_defs:
                raw_sounds[name] = self._tone_raw(freq, duration, volume, descend, square)
                sounds[name] = pygame.mixer.Sound(buffer=raw_sounds[name])
            _save_sound_cache(raw_sounds)
        except pygame.error:
            pass
        return sounds

    def _tone_raw(self, freq, duration, volume, descend=False, square=False):
        import array

        sample_rate = 22050
        frames = int(sample_rate * duration)
        samples = array.array("h")
        for i in range(frames):
            t = i / sample_rate
            f = freq - (freq * 0.6 * t / duration) if descend else freq
            envelope = (1 - i / frames) * volume
            if square:
                wave = 1.0 if math.sin(2 * math.pi * f * t) >= 0 else -1.0
            else:
                wave = math.sin(2 * math.pi * f * t)
            samples.append(int(wave * 32767 * envelope * 0.5))
        return samples.tobytes()

    def _play(self, name):
        s = self.sounds.get(name)
        if s:
            s.play()

    def load_level(self, idx, keep=False):
        self.level_index = idx
        self.transition_alpha = 255.0
        self.level = LEVELS[idx]()
        self.player = Player(*self.level.player_start)
        self.coins = [Coin(cx, cy) for cx, cy in self.level.coins]
        self.enemies = []
        for kind, cx, cy in self.level.enemies:
            self.enemies.append(Walker(cx, cy) if kind == "walker" else Flyer(cx, cy))
        self.key = Key(*self.level.key) if self.level.key else None
        self.door = Door(self.level.door_tiles) if self.level.door_tiles else None
        self.flag = Flag(*self.level.flag)
        self.star = Star(*self.level.star) if self.level.star else None
        self.has_fire = False
        self.has_key = False
        self.time = 0.0
        self.fireballs = []
        self.intro_timer = START_DELAY
        self.cam_x = self._clamp_cam()
        if not keep:
            self.score = 0
            self.lives = 3
            self.coins_collected = 0

    def _clamp_cam(self):
        return max(0, min(self.player.rect.centerx - WIDTH // 2,
                          self.level.width_px - WIDTH))

    def _record_best(self):
        if self.score > self.best:
            self.best = self.score
            save_best(self.best)

    def handle_events(self):
        jump = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return False
                if event.key == pygame.K_p and self.state in ("playing", "paused"):
                    self.paused = not self.paused
                    continue
                if self.state == "playing" and self.intro_timer > 0:
                    self.intro_timer = 0.0
                    if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        continue
                if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                    jump = True
                if self.state == "playing":
                    if event.key in (pygame.K_x, pygame.K_f):
                        self.inputs["shoot"] = True
                    if event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_j):
                        self.inputs["dash"] = True
                if self.state == "start":
                    self.load_level(0)
                    self.state = "playing"
                    jump = False
                elif self.state == "paused":
                    self.paused = False
                elif self.state == "level_clear":
                    if self.level_index + 1 < len(LEVELS):
                        self.load_level(self.level_index + 1)
                        self.state = "playing"
                    else:
                        self.state = "win"
                elif self.state == "gameover":
                    self.load_level(0)
                    self.state = "playing"
                elif self.state == "win":
                    self.load_level(0)
                    self.state = "start"
            if event.type == pygame.MOUSEBUTTONDOWN:
                if self.state == "start":
                    self.load_level(0)
                    self.state = "playing"
                elif self.state == "playing" and self.intro_timer > 0:
                    self.intro_timer = 0.0
                else:
                    jump = True
        keys = pygame.key.get_pressed()
        self.inputs["left"] = keys[pygame.K_LEFT] or keys[pygame.K_a]
        self.inputs["right"] = keys[pygame.K_RIGHT] or keys[pygame.K_d]
        self.inputs["down"] = keys[pygame.K_DOWN] or keys[pygame.K_s]
        self.inputs["jump"] = jump
        return True
    def kill_player(self):
        self.lives -= 1
        self.shake = 0.45
        self.flash = 0.5
        self.particles.burst(self.player.rect.centerx, self.player.rect.centery,
                             (255, 90, 90), count=26)
        self._play("die")
        if self.lives <= 0:
            self._record_best()
            self.state = "gameover"
        else:
            self.load_level(self.level_index, keep=True)
            self.player.invuln = 1.0

    def complete_level(self):
        bonus = 100 + max(0, int(LEVEL_TIME - self.time)) * 2
        self.score += bonus
        self.level_bonus = bonus
        self._record_best()
        self._play("win")
        self.particles.burst(self.flag.rect.centerx, self.flag.rect.centery,
                             (255, 220, 80), count=40)
        self.state = "level_clear"

    def update(self):
        dt = min(self.clock.tick(FPS) / 1000.0, 1.0 / 30.0)
        self.shake = max(0.0, self.shake - dt)
        self.flash = max(0.0, self.flash - dt)
        if hasattr(self, "player") and self.player.invuln > 0:
            self.player.invuln = max(0.0, self.player.invuln - dt)
        self.particles.update(dt)
        if hasattr(self, "transition_alpha"):
            self.transition_alpha = max(0.0, self.transition_alpha - dt * 450.0)

        if self.state != "playing" or self.paused:
            return

        left = self.inputs["left"]
        right = self.inputs["right"]
        down = self.inputs["down"]
        jump = self.inputs["jump"]
        shoot = self.inputs["shoot"] and self.has_fire
        dash = self.inputs["dash"]
        self.inputs["jump"] = False
        self.inputs["shoot"] = False
        self.inputs["dash"] = False

        if self.intro_timer > 0:
            self.intro_timer -= dt
            self.flag.update(dt)
            for c in self.coins:
                c.update(dt)
            if self.key:
                self.key.update(dt)
            if self.star:
                self.star.update(dt)
            self.player.update(dt, self.level, left, right, jump, shoot, dash, down_pressed=down)
            if self.player.jumped:
                self._play("jump")
                self.particles.poof(self.player.rect.centerx,
                                    self.player.rect.bottom, (210, 210, 210), count=6)
            self.cam_x = self._clamp_cam()
            return

        self.time += dt
        if self.time >= LEVEL_TIME:
            self.kill_player()
            return
        self.flag.update(dt)
        for c in self.coins:
            c.update(dt)
        if self.key:
            self.key.update(dt)
        if self.star:
            self.star.update(dt)

        self.player.update(dt, self.level, left, right, jump, shoot, dash, down_pressed=down)
        
        # Play appropriate sounds and emit particles based on movement state
        if self.player.jumped:
            self._play("jump")
            self.particles.poof(self.player.rect.centerx,
                                self.player.rect.bottom, (210, 210, 210), count=6)
        elif self.player.wall_jumped:
            self._play("jump")
            # Spawn wall-kick dust opposite facing direction
            wall_x = self.player.rect.left if self.player.facing == 1 else self.player.rect.right
            self.particles.emit(wall_x, self.player.rect.centery, 8, (210, 210, 210),
                                speed=120, angle=math.pi if self.player.facing == 1 else 0,
                                spread=math.pi*0.4, size=3.0, lifetime=0.35, gravity=50)
        elif self.player.double_jumped:
            self._play("jump")
            # Circular cloud/energy ring poof
            self.particles.emit(self.player.rect.centerx, self.player.rect.centery, 12, (230, 245, 255),
                                speed=160, angle=0, spread=math.tau, size=3.5, lifetime=0.4, gravity=80)

        # Ambient dust / sparks for wall slide and running
        if self.player.wall_sliding and random.random() < 0.3:
            wall_x = self.player.rect.left if self.player.facing == -1 else self.player.rect.right
            self.particles.emit(wall_x, self.player.rect.centery, 1, (240, 240, 245),
                                speed=40, angle=-math.pi/2, spread=math.pi*0.3, size=2.0,
                                lifetime=0.25, gravity=100)

        if self.player.on_ground and abs(self.player.vel.x) > 180 and random.random() < 0.22:
            self.particles.emit(self.player.rect.centerx - self.player.facing * 8, self.player.rect.bottom,
                                1, (220, 220, 220), speed=40, angle=-math.pi/2, spread=math.pi*0.5,
                                size=2.5, lifetime=0.3, gravity=-20)

        # Ground pound landing shockwave
        if self.player.ground_pound_landed:
            self._play("stomp")
            self.shake = 0.5
            # Broad ground shockwave
            self.particles.emit(self.player.rect.centerx, self.player.rect.bottom, 18, (220, 220, 220),
                                speed=240, angle=-math.pi/2, spread=math.pi*1.8, size=4.0,
                                lifetime=0.45, gravity=50)
            # Defeat nearby walkers
            for e in self.enemies[:]:
                if abs(e.rect.centerx - self.player.rect.centerx) < 140 and abs(e.rect.bottom - self.player.rect.bottom) < 32:
                    self.enemies.remove(e)
                    self.score += 25
                    self._play("hit")
                    self.particles.burst(e.rect.centerx, e.rect.centery, (255, 150, 60), count=14, speed=200)

        pr = self.player.rect
        for mp in self.level.platforms:
            mp.update(dt, self.level)
            if standing_on(pr, mp):
                pr.x += mp.dx
                pr.y += mp.dy
                self.player.on_ground = True
                self.player.vel.y = 0
                self.player.prev_bottom = pr.bottom
                self.player.fall_vel = 0
        for fp in self.level.planks:
            stood = fp.supports and standing_on(pr, fp)
            fp.update(dt, stood)
            if stood:
                pr.x += fp.dx
                pr.y += fp.dy
                self.player.on_ground = True
                self.player.vel.y = 0
                self.player.prev_bottom = pr.bottom
                self.player.fall_vel = 0

        if self.player.attacking:
            self._play("shoot")
            fb = Fireball(self.player.rect.centerx,
                          self.player.rect.centery - 4, self.player.facing)
            self.fireballs.append(fb)
            self.particles.poof(self.player.rect.centerx + self.player.facing * 14,
                                self.player.rect.centery, (255, 160, 60), count=6)

        if self.player.dashing:
            self._play("dash")
            self.particles.emit(self.player.rect.centerx - self.player.facing * 12,
                                self.player.rect.centery, 2, (205, 225, 255), speed=70,
                                angle=math.pi / 2, spread=math.pi, size=3.0,
                                lifetime=0.25, gravity=0)

        for e in self.enemies:
            e.update(dt, self.level)

        for fb in self.fireballs:
            fb.update(dt, self.level)
            for e in self.enemies[:]:
                if fb.rect.colliderect(e.rect):
                    self.enemies.remove(e)
                    fb.life = 0
                    self.score += 25
                    self._play("hit")
                    self.particles.burst(fb.rect.centerx, fb.rect.centery,
                                         (255, 150, 60), count=16, speed=220)
                    break
        self.fireballs = [fb for fb in self.fireballs
                          if fb.life > 0 and -100 < fb.rect.right
                          and fb.rect.left < self.level.width_px + 100]

        pr = self.player.rect
        px, py = pr.centerx, pr.centery

        for c in self.coins:
            if not c.taken and pr.colliderect(c.rect):
                c.taken = True
                self.coins_collected += 1
                self.score += 10
                self._play("coin")
                self.particles.poof(c.cx, c.cy, (255, 220, 80), count=10)

        if self.star and not self.star.taken and pr.colliderect(self.star.rect):
            self.star.taken = True
            self.has_fire = True
            self._play("star")
            self.particles.burst(self.star.cx, self.star.cy, (255, 215, 70),
                                 count=18, speed=240)
            self.particles.poof(self.star.cx, self.star.cy, (255, 245, 180), count=12)

        if self.key and not self.key.taken and pr.colliderect(self.key.rect):
            self.key.taken = True
            self.has_key = True
            self._play("key")
            self.particles.poof(self.key.cx, self.key.cy, (255, 210, 60), count=14)

        if (self.door and not self.door.opened and self.has_key
                and self.door.rect.inflate(10, 0).colliderect(pr)):
            self.door.opened = True
            self.level.clear_door()
            self._play("door")
            self.particles.poof(self.door.rect.centerx, self.door.rect.centery,
                                (255, 220, 120), count=16)

        if pr.colliderect(self.flag.rect):
            self.complete_level()
            return

        prev = pr.copy()
        prev.bottom = self.player.prev_bottom
        swept = prev.union(pr)
        falling = self.player.fall_vel > 0

        dead = []
        for e in self.enemies:
            if swept.colliderect(e.rect):
                if falling and prev.bottom <= e.rect.centery + 4:
                    self.player.vel.y = STOMP_BOUNCE
                    self.player.on_ground = False
                    self.score += 25
                    self._play("stomp")
                    self.particles.burst(e.rect.centerx, e.rect.centery,
                                         (255, 255, 255), count=14, speed=180)
                    dead.append(e)
                else:
                    self.kill_player()
                    return
        for e in dead:
            if e in self.enemies:
                self.enemies.remove(e)

        for r in self.level.spike_rects:
            if swept.colliderect(r):
                self.kill_player()
                return

        if pr.top > HEIGHT + 30:
            self.kill_player()
            return

        self.cam_x = self._clamp_cam()

    def draw_tiles(self, theme):
        cam = self.cam_x
        icam = int(cam)
        tx0 = max(0, icam // TILE - 1)
        tx1 = min(len(self.level.grid[0]), (icam + WIDTH) // TILE + 2)
        grid = self.level.grid
        solid_color = theme["solid"]
        solid_top_color = theme["solid_top"]
        platform_color = theme["platform"]
        spike_color = theme["spike"]
        dark_edge_45 = (max(0, solid_color[0] - 45), max(0, solid_color[1] - 45), max(0, solid_color[2] - 45))
        dark_edge_70 = (max(0, solid_color[0] - 70), max(0, solid_color[1] - 70), max(0, solid_color[2] - 70))
        platform_top = (95, 68, 42)
        platform_bot = (60, 40, 25)
        spike_outline = (80, 80, 90)
        top_accent = (30, 60, 30)

        for ty in range(len(grid)):
            row = grid[ty]
            for tx in range(tx0, tx1):
                x = tx * TILE - icam
                y = ty * TILE
                c = row[tx]
                if c == "#":
                    # subtle per-tile shade variation so slabs don't look flat
                    shade = ((tx * 7 + ty * 13) % 5 - 2) * 6
                    sr = max(0, min(255, solid_color[0] + shade))
                    sg = max(0, min(255, solid_color[1] + shade))
                    sb = max(0, min(255, solid_color[2] + shade))
                    base = (sr, sg, sb)
                    pygame.draw.rect(self.screen, base, (x, y, TILE, TILE))
                    # depth: darker bottom edge
                    pygame.draw.rect(self.screen, dark_edge_45, (x, y + TILE - 5, TILE, 5))
                    # outline so individual tiles read as blocks
                    pygame.draw.rect(self.screen, dark_edge_70, (x, y, TILE, TILE), 1)
                    # Check tile above inline
                    above_ty = ty - 1
                    if above_ty < 0 or above_ty >= len(grid) or grid[above_ty][tx] != "#":
                        pygame.draw.rect(self.screen, solid_top_color, (x, y, TILE, 9))
                        pygame.draw.rect(self.screen, top_accent, (x, y + 8, TILE, 2))
                elif c == "=":
                    pygame.draw.rect(self.screen, platform_color, (x, y, TILE, 16))
                    pygame.draw.rect(self.screen, platform_top, (x, y, TILE, 3))
                    pygame.draw.rect(self.screen, platform_bot, (x, y + 14, TILE, 2))
                elif c == "^":
                    pygame.draw.polygon(self.screen, spike_color,
                                        [(x + 4, y + TILE), (x + TILE // 2, y + 4),
                                         (x + TILE - 4, y + TILE)])
                    pygame.draw.polygon(self.screen, spike_outline,
                                        [(x + 8, y + TILE), (x + TILE // 2, y + 10),
                                         (x + TILE - 8, y + TILE)], 1)

    def draw_background(self, theme):
        # Draw cached sky gradient
        self.screen.blit(_get_background(self.level.theme, WIDTH, HEIGHT), (0, 0))

        # Hills (parallax) - these change with camera so can't be fully cached
        for factor, color, base_y, amp in ((0.4, theme["hill2"], HEIGHT - 60, 140),
                                            (0.6, theme["hill"], HEIGHT - 30, 170)):
            for i in range(-1, 3):
                cx = int((i * 900) - (self.cam_x * factor) % 900 + 450)
                pygame.draw.ellipse(self.screen, color,
                                    (cx - 500, base_y - 60, 1000, amp + 100))

        kind = self.level.theme
        ticks = pygame.time.get_ticks() / 1000.0
        cloud = theme["cloud"]

        # drifting parallax clouds
        for i in range(8):
            cx = int((i * 330 + (ticks * 14)) - self.cam_x * 0.1) % (WIDTH + 420) - 210
            cy = 40 + (i * 53) % 130
            pygame.draw.ellipse(self.screen, cloud, (cx, cy, 92, 26))
            pygame.draw.ellipse(self.screen, cloud, (cx + 28, cy - 12, 62, 26))
            pygame.draw.ellipse(self.screen, cloud, (cx + 60, cy - 4, 46, 22))

        # treeline behind the near hill
        if kind == "grass":
            for i in range(16):
                tx = int((i * 430 + 120) - self.cam_x * 0.55) % (WIDTH + 1200) - 600
                size = 30 + (i % 4) * 9
                ty = HEIGHT - 18
                pygame.draw.rect(self.screen, theme["trunk"], (tx - 4, ty - size, 9, size))
                pygame.draw.circle(self.screen, theme["tree"], (tx, ty - size - 4), size // 2 + 7)
                pygame.draw.circle(self.screen, theme["tree"], (tx - size // 3, ty - size), size // 3)
                pygame.draw.circle(self.screen, theme["tree"], (tx + size // 3, ty - size), size // 3)
        elif kind == "cave":
            for i in range(14):
                sx = int((i * 470 + 60) - self.cam_x * 0.5) % (WIDTH + 1200) - 600
                hgt = 70 + (i % 4) * 35
                tip = sx + 20
                pygame.draw.polygon(self.screen, (30, 24, 46),
                                    [(sx, 0), (sx + 40, 0), (tip, hgt)])
                pygame.draw.polygon(self.screen, (52, 44, 72),
                                    [(sx + 4, 0), (sx + 36, 0), (tip, hgt - 8)])
        else:
            for i in range(14):
                tx = int((i * 460 + 140) - self.cam_x * 0.55) % (WIDTH + 1200) - 600
                size = 34 + (i % 4) * 8
                ty = HEIGHT - 16
                pygame.draw.rect(self.screen, theme["trunk"], (tx - 4, ty - size, 8, size))
                for b in range(3):
                    bx = tx + ((b - 1) * 16)
                    pygame.draw.line(self.screen, theme["trunk"], (tx, ty - size),
                                     (bx, ty - size - 12), 4)
                    pygame.draw.circle(self.screen, theme["tree"], (bx, ty - size - 14), 6)

    def draw_hud(self):
        for i in range(3):
            draw_heart(self.screen, 34 + i * 34, 26, full=i < self.lives)

        sx, sy = 24, 62
        star_col = (255, 210, 60) if self.has_fire else (150, 150, 160)
        spts = Star._points(sx, sy)
        pygame.draw.polygon(self.screen, star_col, spts)
        if not self.has_fire:
            pygame.draw.rect(self.screen, (70, 70, 80), (sx - 12, sy + 12, 24, 3))
            self.draw_text("find the star for fire", self.font_tiny, (200, 200, 210),
                           (sx, sy + 24))

        if self.has_fire:
            bar_x, bar_y, bar_w, bar_h = 16, 86, 84, 8
            ready = self.player.attack_cooldown <= 0
            fill = bar_w if ready else int(bar_w * (1 - self.player.attack_cooldown / FIREBALL_COOLDOWN))
            pygame.draw.rect(self.screen, (55, 30, 30), (bar_x, bar_y, bar_w, bar_h), border_radius=4)
            pygame.draw.rect(self.screen, (255, 170, 50) if ready else (150, 85, 40),
                             (bar_x, bar_y, fill, bar_h), border_radius=4)
            pygame.draw.rect(self.screen, (255, 255, 255), (bar_x, bar_y, bar_w, bar_h), 1, border_radius=4)
            self.draw_text("FIRE  X/F", self.font_tiny,
                           (255, 220, 120) if ready else (180, 160, 150),
                           (bar_x + bar_w // 2, bar_y + bar_h + 8))

        name = self.level.name
        surf = self.font_tiny.render(name, True, (255, 255, 255))
        self.screen.blit(surf, (12, HEIGHT - 24))

        # Use cached coin HUD surface
        self.screen.blit(_get_coin_hud(), (WIDTH // 2 - 60, 6))
        self.draw_text(f"x {self.coins_collected}", self.font_small, (255, 255, 255),
                       (WIDTH // 2 - 12, 24))

        key_icon = (255, 210, 60) if self.has_key else (200, 200, 210)
        pygame.draw.circle(self.screen, key_icon, (WIDTH // 2 + 70, 24), 8)
        pygame.draw.rect(self.screen, key_icon, (WIDTH // 2 + 74, 22, 12, 5))
        if not self.has_key:
            pygame.draw.line(self.screen, (120, 60, 70),
                             (WIDTH // 2 + 60, 12), (WIDTH // 2 + 80, 36), 2)

        self.draw_text(f"Score {self.score}", self.font_mid, (255, 255, 255),
                       (WIDTH - 130, 24))
        self.draw_text(f"Best {self.best}", self.font_tiny, (220, 220, 220),
                       (WIDTH - 130, 54))
        remaining = max(0.0, LEVEL_TIME - self.time)
        mins, secs = int(remaining) // 60, int(remaining) % 60
        time_col = (255, 90, 90) if remaining <= 10 else (255, 255, 255)
        self.draw_text(f"{mins:02d}:{secs:02d}", self.font_mid, time_col,
                       (WIDTH - 130, 76))

    def draw_panel(self, center, w, h):
        panel = _get_panel(w, h)
        self.screen.blit(panel, (center[0] - w // 2, center[1] - h // 2))

    def draw_text(self, text, font, color, center):
        surf = font.render(text, True, color)
        self.screen.blit(surf, surf.get_rect(center=center))

    def draw(self):
        theme = THEMES[self.level.theme]
        shake_off = (random.randint(-3, 3), random.randint(-3, 3)) if self.shake > 0 else (0, 0)
        self.draw_background(theme)
        self.draw_tiles(theme)

        for mp in self.level.platforms:
            mp.draw(self.screen, self.cam_x, theme)
        for fp in self.level.planks:
            fp.draw(self.screen, self.cam_x, theme)

        for c in self.coins:
            if not c.taken:
                c.draw(self.screen, self.cam_x)
        if self.key and not self.key.taken:
            self.key.draw(self.screen, self.cam_x)
        if self.door:
            self.door.draw(self.screen, self.cam_x, self.has_key)
        self.flag.draw(self.screen, self.cam_x)
        if self.star and not self.star.taken:
            self.star.draw(self.screen, self.cam_x)

        for e in self.enemies:
            e.draw(self.screen, self.cam_x, theme)

        for fb in self.fireballs:
            fb.draw(self.screen, self.cam_x)

        self.player.draw(self.screen, self.cam_x, theme)
        self.particles.draw(self.screen, self.cam_x)

        self.draw_hud()

        if self.intro_timer > 0 and self.state == "playing":
            self.draw_panel((WIDTH // 2, HEIGHT // 2), 420, 170)
            self.draw_text("GET READY", self.font_big, (255, 220, 90),
                           (WIDTH // 2, HEIGHT // 2 - 50))
            self.draw_text(f"{max(1, math.ceil(self.intro_timer))}", self.font_big,
                           (255, 255, 255), (WIDTH // 2, HEIGHT // 2 + 5))
            self.draw_text("Press any key to start now", self.font_small,
                           (200, 200, 200), (WIDTH // 2, HEIGHT // 2 + 55))

        if self.paused:
            self.draw_panel((WIDTH // 2, HEIGHT // 2), 320, 140)
            self.draw_text("PAUSED", self.font_big, (255, 255, 255),
                           (WIDTH // 2, HEIGHT // 2 - 20))
            self.draw_text("Press P to resume", self.font_small, (200, 200, 200),
                           (WIDTH // 2, HEIGHT // 2 + 25))
        elif self.state == "start":
            self.draw_panel((WIDTH // 2, HEIGHT // 2), 640, 300)
            self.draw_text("SUPER PIXEL QUEST", self.font_big, (255, 220, 90),
                           (WIDTH // 2, HEIGHT // 2 - 110))
            self.draw_text("Reach the flag! Grab the key to unlock doors.",
                           self.font_small, (255, 255, 255), (WIDTH // 2, HEIGHT // 2 - 70))
            self.draw_text("Grab the star to shoot fireballs (X/F), SHIFT to dash",
                           self.font_small, (255, 255, 255), (WIDTH // 2, HEIGHT // 2 - 35))
            self.draw_text("Arrow keys / A D to move", self.font_small, (255, 255, 255),
                           (WIDTH // 2, HEIGHT // 2))
            self.draw_text("SPACE / W / click to jump", self.font_small, (255, 255, 255),
                           (WIDTH // 2, HEIGHT // 2 + 28))
            self.draw_text("Watch out - some planks crumble, ride the moving platforms!",
                           self.font_tiny, (255, 200, 130), (WIDTH // 2, HEIGHT // 2 + 56))
            self.draw_text("P to pause, ESC to quit", self.font_tiny, (200, 200, 200),
                           (WIDTH // 2, HEIGHT // 2 + 80))
            self.draw_text(f"Best: {self.best}", self.font_small, (255, 220, 90),
                           (WIDTH // 2, HEIGHT // 2 + 104))
        elif self.state == "level_clear":
            self.draw_panel((WIDTH // 2, HEIGHT // 2), 460, 220)
            self.draw_text("LEVEL CLEAR!", self.font_big, (110, 230, 120),
                           (WIDTH // 2, HEIGHT // 2 - 75))
            self.draw_text(f"{self.level.name}", self.font_small, (255, 255, 255),
                           (WIDTH // 2, HEIGHT // 2 - 30))
            self.draw_text(f"Time bonus +{self.level_bonus - 100}  Clear bonus +100",
                           self.font_small, (255, 255, 255), (WIDTH // 2, HEIGHT // 2))
            self.draw_text(f"Score: {self.score}", self.font_mid, (255, 220, 90),
                           (WIDTH // 2, HEIGHT // 2 + 35))
            self.draw_text("Press SPACE for next level", self.font_tiny, (200, 200, 200),
                           (WIDTH // 2, HEIGHT // 2 + 70))
        elif self.state == "gameover":
            self.draw_panel((WIDTH // 2, HEIGHT // 2), 440, 220)
            self.draw_text("GAME OVER", self.font_big, (240, 90, 90),
                           (WIDTH // 2, HEIGHT // 2 - 70))
            self.draw_text(f"Score: {self.score}  Best: {self.best}",
                           self.font_small, (255, 255, 255), (WIDTH // 2, HEIGHT // 2 - 20))
            self.draw_text("Press SPACE to try again", self.font_tiny, (200, 200, 200),
                           (WIDTH // 2, HEIGHT // 2 + 25))
        elif self.state == "win":
            self.draw_panel((WIDTH // 2, HEIGHT // 2), 520, 240)
            self.draw_text("YOU WIN!", self.font_big, (255, 220, 90),
                           (WIDTH // 2, HEIGHT // 2 - 80))
            self.draw_text(f"Final score: {self.score}", self.font_mid, (255, 255, 255),
                           (WIDTH // 2, HEIGHT // 2 - 25))
            if self.score >= self.best and self.score > 0:
                self.draw_text("NEW BEST SCORE!", self.font_small, (110, 230, 120),
                               (WIDTH // 2, HEIGHT // 2 + 15))
            self.draw_text("Press SPACE to play again", self.font_tiny, (200, 200, 200),
                           (WIDTH // 2, HEIGHT // 2 + 55))

        if hasattr(self, "transition_alpha") and self.transition_alpha > 0:
            fade_surf = pygame.Surface((WIDTH, HEIGHT))
            fade_surf.fill((0, 0, 0))
            fade_surf.set_alpha(int(self.transition_alpha))
            self.screen.blit(fade_surf, (0, 0))

        # vignette — darkened corners focus attention on the action (cached)
        self.screen.blit(_get_vignette(WIDTH, HEIGHT), (0, 0))

        # damage flash — full screen tint that fades after taking damage (cached surface)
        if self.flash > 0:
            alpha = int(220 * (self.flash / 0.5))
            flash_surf = _get_flash_surf(WIDTH, HEIGHT)
            flash_surf.set_alpha(alpha)
            self.screen.blit(flash_surf, (0, 0))

        if shake_off != (0, 0):
            self.screen.blit(self.screen, shake_off)
        pygame.display.flip()

    def run(self):
        running = True
        while running:
            running = self.handle_events()
            self.update()
            self.draw()
        pygame.quit()
        sys.exit(0)
