import math
import random

import pygame

from physics import move_entity, solid_below, check_wall
from settings import (COYOTE_TIME, DASH_COOLDOWN, DASH_SPEED, DASH_TIME, ENEMY_SPEED,
                      FALL_DELAY, FALL_RESPAWN, FIREBALL_COOLDOWN, FIREBALL_LIFE,
                      FIREBALL_SPEED, GRAVITY, HEIGHT, JUMP_BUFFER, JUMP_VEL, MAX_FALL,
                      MAX_SPEED, PLAYER_ACCEL, PLAYER_FRICTION, SHAKE_TIME, SOLID, TILE)


# Pre-rendered ghost trail cache
_GHOST_CACHE = {}


def _get_ghost_surf(w, h, alpha):
    """Get or create a cached ghost trail surface."""
    key = (w, h)
    if key not in _GHOST_CACHE:
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        # Draw the base ghost silhouette
        pygame.draw.rect(surf, (100, 180, 255, 130), (1, 6, w - 2, h - 16), border_radius=4)
        pygame.draw.circle(surf, (160, 210, 255, 130), (w // 2, 4), 9)
        # Pre-multiply alpha versions for common alpha values
        _GHOST_CACHE[key] = {}
    cache = _GHOST_CACHE[key]
    if alpha not in cache:
        # Create a copy with the specific alpha
        alpha_surf = pygame.Surface((w, h), pygame.SRCALPHA)
        alpha_surf.blit(surf, (0, 0))
        # Apply alpha modulation
        alpha_surf.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
        cache[alpha] = alpha_surf
    return cache[alpha]


# Pre-computed sword angles for attack animation
_SWORD_ANGLES = [math.radians(-150.0 + 190.0 * i / 15) for i in range(16)]


class Player:
    __slots__ = ('rect', 'vel', 'on_ground', 'coyote', 'jump_buffer', 'facing', 'anim',
                 'jumped', 'prev_bottom', 'attack_timer', 'attack_cooldown', 'attacking',
                 'dash_timer', 'dash_cooldown', 'dash_dir', 'dashing', 'can_double_jump',
                 'wall_sliding', 'ground_pounding', 'ground_pound_landed', 'scale_x',
                 'scale_y', 'double_jump_spin', 'ghosts', 'invuln', 'fall_vel')
    W, H = 30, 40
    SWORD_LEN = 21
    ATTACK_TIME = 0.26

    def __init__(self, x, y):
        self.rect = pygame.Rect(0, 0, self.W, self.H)
        self.rect.centerx = x
        self.rect.bottom = y
        self.vel = pygame.math.Vector2(0, 0)
        self.on_ground = False
        self.coyote = 0.0
        self.jump_buffer = 0.0
        self.facing = 1
        self.anim = 0.0
        self.jumped = False
        self.prev_bottom = y
        self.attack_timer = 0.0
        self.attack_cooldown = 0.0
        self.attacking = False
        self.dash_timer = 0.0
        self.dash_cooldown = 0.0
        self.dash_dir = 1
        self.dashing = False
        self.can_double_jump = True
        self.wall_sliding = False
        self.ground_pounding = False
        self.ground_pound_landed = False
        self.scale_x = 1.0
        self.scale_y = 1.0
        self.double_jump_spin = 0.0
        self.ghosts = []
        self.invuln = 0.0
        self.fall_vel = 0.0

    def update(self, dt, level, left, right, jump_pressed, attack_pressed=False,
               dash_pressed=False, down_pressed=False):
        self.jumped = False
        self.double_jumped = False
        self.wall_jumped = False
        self.ground_pound_landed = False
        self.attacking = False
        self.dashing = False

        # Update ghost trails
        new_ghosts = []
        for gx, gy, gf, ga in self.ghosts:
            ga -= dt * 5.0
            if ga > 0:
                new_ghosts.append((gx, gy, gf, ga))
        self.ghosts = new_ghosts

        # Smoothly return scale to 1.0
        self.scale_x += (1.0 - self.scale_x) * 12 * dt
        self.scale_y += (1.0 - self.scale_y) * 12 * dt

        # Update double jump spin animation
        if self.double_jump_spin > 0:
            self.double_jump_spin -= dt * 4.0

        # Base movement input direction
        target = (1 if right else 0) - (1 if left else 0)

        # Handle Wall Slide check
        was_wall_sliding = self.wall_sliding
        self.wall_sliding = False
        if not self.on_ground and self.vel.y > 0:
            # Check if pushing against wall
            if (left and check_wall(self.rect, level, -1)) or (right and check_wall(self.rect, level, 1)):
                self.wall_sliding = True
                self.can_double_jump = True  # reset double jump on wall touch
                self.ground_pounding = False

        # Apply Horizontal Movement
        if self.wall_sliding:
            # Slow slide down wall
            self.vel.y = min(self.vel.y, 110)
            # Wall friction animation squish
            self.scale_x = 0.95
            self.scale_y = 1.05
            if target != 0:
                self.facing = target
        elif not self.ground_pounding:
            if target != 0:
                self.facing = target
                self.vel.x += target * PLAYER_ACCEL * dt
                self.vel.x = max(-MAX_SPEED, min(MAX_SPEED, self.vel.x))
            else:
                fr = PLAYER_FRICTION * dt
                if abs(self.vel.x) <= fr:
                    self.vel.x = 0.0
                else:
                    self.vel.x -= math.copysign(fr, self.vel.x)

        # Apply Gravity
        if not self.wall_sliding and self.dash_timer <= 0:
            grav_mult = 1.5 if self.ground_pounding else 1.0
            self.vel.y = min(self.vel.y + GRAVITY * grav_mult * dt, MAX_FALL if not self.ground_pounding else 1600)

        # Handle Jump input buffering
        if jump_pressed:
            self.jump_buffer = JUMP_BUFFER
        else:
            self.jump_buffer = max(0.0, self.jump_buffer - dt)
        self.coyote = COYOTE_TIME if self.on_ground else max(0.0, self.coyote - dt)

        # Execute Jump / Wall Jump / Double Jump
        if self.jump_buffer > 0:
            if self.wall_sliding:
                # Wall Jump
                wall_dir = -1 if check_wall(self.rect, level, 1) else 1
                self.vel.x = wall_dir * MAX_SPEED * 1.25
                self.vel.y = JUMP_VEL * 0.9
                self.facing = wall_dir
                self.on_ground = False
                self.wall_sliding = False
                self.coyote = 0.0
                self.jump_buffer = 0.0
                self.wall_jumped = True
                self.scale_x = 0.8
                self.scale_y = 1.3
            elif self.coyote > 0:
                # Normal Jump
                self.vel.y = JUMP_VEL
                self.on_ground = False
                self.coyote = 0.0
                self.jump_buffer = 0.0
                self.jumped = True
                self.scale_x = 0.8
                self.scale_y = 1.25
            elif self.can_double_jump:
                # Double Jump
                self.vel.y = JUMP_VEL * 0.85
                self.can_double_jump = False
                self.jump_buffer = 0.0
                self.double_jumped = True
                self.double_jump_spin = 1.0
                self.scale_x = 0.75
                self.scale_y = 1.35

        # Attack logic
        if attack_pressed and self.attack_cooldown <= 0:
            self.attack_timer = self.ATTACK_TIME
            self.attack_cooldown = FIREBALL_COOLDOWN
            self.attacking = True
        self.attack_timer = max(0.0, self.attack_timer - dt)
        self.attack_cooldown = max(0.0, self.attack_cooldown - dt)

        # Dash logic
        if dash_pressed and self.dash_cooldown <= 0:
            self.dash_timer = DASH_TIME
            self.dash_cooldown = DASH_COOLDOWN
            self.dash_dir = self.facing
            self.ground_pounding = False

        if self.dash_timer > 0:
            self.dash_timer -= dt
            self.dashing = True
            self.vel.x = self.dash_dir * DASH_SPEED * 1.15
            self.vel.y = 0
            self.scale_x = 1.35
            self.scale_y = 0.75
            # Spawn ghost trail
            self.ghosts.append((self.rect.x, self.rect.y, self.facing, 0.7))
        else:
            self.dash_cooldown = max(0.0, self.dash_cooldown - dt)

        # Ground Pound trigger
        if down_pressed and not self.on_ground and not self.wall_sliding and not self.dashing and not self.ground_pounding:
            self.ground_pounding = True
            self.vel.x = 0
            self.vel.y = 1100
            self.scale_x = 0.7
            self.scale_y = 1.4

        self.fall_vel = self.vel.y
        self.prev_bottom = self.rect.bottom

        # Execute Movement and resolve collisions
        was_on_ground = self.on_ground
        on_ground, _ = move_entity(self.rect, self.vel, dt, level)
        self.on_ground = on_ground

        # Check Landing
        if self.on_ground and not was_on_ground:
            if self.ground_pounding:
                self.ground_pounding = False
                self.ground_pound_landed = True
                self.scale_x = 1.45
                self.scale_y = 0.55
            else:
                self.scale_x = 1.22
                self.scale_y = 0.78
            self.can_double_jump = True
        
        self.anim += dt * (12 if abs(self.vel.x) > 20 else 0)

    def draw(self, surface, cam_x, theme):
        # invulnerability blink after taking damage
        if self.invuln > 0 and int(self.invuln * 30) % 2 == 0:
            return

        # Draw Ghost Trails (cached)
        for gx, gy, gf, ga in self.ghosts:
            alpha = int(130 * ga)
            if alpha > 0:
                ghost_surf = _get_ghost_surf(self.W, self.H, alpha)
                surface.blit(ghost_surf, (gx - cam_x, gy))

        # Create temporary surface for Player drawing
        # standard W=30, H=40. Let's make the canvas 90x90 to allow sword/legs extension
        temp_w, temp_h = 90, 90
        temp_surf = pygame.Surface((temp_w, temp_h), pygame.SRCALPHA)
        
        # Local anchor point is bottom-center: x = 45, y = 75
        x = 45 - self.W // 2
        y = 75 - self.H
        w, h = self.W, self.H
        facing = self.facing
        run = abs(self.vel.x) > 20
        lean = 2 if run else 0

        leg_phase = math.sin(self.anim * 2.0)
        if run:
            leg_off = int(leg_phase * 5)
        elif not self.on_ground:
            leg_off = -6
        else:
            leg_off = int(leg_phase * 1)

        # legs
        pygame.draw.rect(temp_surf, (35, 40, 65), (x + 3, y + h - 12 + leg_off, 9, 8))
        pygame.draw.rect(temp_surf, (35, 40, 65), (x + 18, y + h - 12 - leg_off, 9, 8))
        pygame.draw.rect(temp_surf, (95, 55, 45), (x + 1, y + h - 4 + leg_off, 12, 4))
        pygame.draw.rect(temp_surf, (95, 55, 45), (x + w - 13, y + h - 4 - leg_off, 12, 4))

        # torso
        tx = x + 1 + lean * facing
        pygame.draw.rect(temp_surf, (60, 110, 230), (tx, y + 6, w - 2, h - 16))
        pygame.draw.rect(temp_surf, (200, 60, 60), (tx, y + 6, w - 2, 8))

        # shield (held in the hand opposite the facing / back hand)
        sx = x + (6 if facing == 1 else w - 6)
        pygame.draw.ellipse(temp_surf, (55, 75, 95), (sx - 6, y + 11, 12, 18))
        pygame.draw.ellipse(temp_surf, (120, 150, 175), (sx - 5, y + 12, 10, 16), 2)
        pygame.draw.circle(temp_surf, (200, 215, 230), (sx, y + 20), 3)
        pygame.draw.line(temp_surf, (70, 95, 115), (sx, y + 12), (sx, y + 28), 2)

        # sword (held in the front hand) with swing on attack
        hx = x + (w - 4 if facing == 1 else 4)
        hy = y + 14
        if self.attack_timer > 0:
            p = 1.0 - self.attack_timer / self.ATTACK_TIME
            idx = int(p * 15)
            if idx >= 16:
                idx = 15
            rad = _SWORD_ANGLES[idx]
        else:
            rad = math.radians(-70.0)
        dx, dy = math.cos(rad), math.sin(rad)
        tip = (hx + dx * self.SWORD_LEN * facing, hy + dy * self.SWORD_LEN)
        handle = (hx - dx * 6 * facing, hy - dy * 6)
        px, py = -dy, dx
        g1 = (hx + px * 4 * facing, hy + py * 4)
        g2 = (hx - px * 4 * facing, hy - py * 4)

        pygame.draw.line(temp_surf, (110, 78, 45), handle, (hx, hy), 4)
        pygame.draw.line(temp_surf, (160, 120, 55), g1, g2, 3)
        pygame.draw.line(temp_surf, (215, 225, 240), (hx, hy), tip, 5)
        pygame.draw.line(temp_surf, (248, 252, 255), (hx, hy), tip, 2)

        # head + cap
        skin = (244, 195, 145)
        pygame.draw.circle(temp_surf, skin, (x + w // 2 + lean * facing, y + 4), 9)
        pygame.draw.rect(temp_surf, (200, 60, 60), (x + 2, y - 2, w - 4, 6), border_radius=3)

        eye_x = x + w // 2 + 3 * facing
        pygame.draw.circle(temp_surf, (255, 255, 255), (eye_x, y + 2), 3)
        pygame.draw.circle(temp_surf, (30, 30, 30), (eye_x + facing, y + 2), 1)

        # dash speed streaks
        if self.dashing:
            for i in range(3):
                sx2 = hx - facing * (8 + i * 6)
                pygame.draw.circle(temp_surf, (210, 230, 255), (sx2, hy + i), 2)

        # Apply rotation for Double Jump spin
        if self.double_jump_spin > 0:
            angle = self.double_jump_spin * 360 * facing
            temp_surf = pygame.transform.rotate(temp_surf, angle)
            # Find the new center after rotation to keep alignment
            rw, rh = temp_surf.get_size()
            scaled_w = int(rw * self.scale_x)
            scaled_h = int(rh * self.scale_y)
            temp_surf = pygame.transform.smoothscale(temp_surf, (scaled_w, scaled_h))
            # Blit centered around player rect center
            blit_rect = temp_surf.get_rect(center=self.rect.center)
            surface.blit(temp_surf, (blit_rect.x - cam_x, blit_rect.y))
        else:
            # Scale the canvas for Squash & Stretch
            scaled_w = int(temp_w * self.scale_x)
            scaled_h = int(temp_h * self.scale_y)
            temp_surf = pygame.transform.smoothscale(temp_surf, (scaled_w, scaled_h))
            
            # Blit anchored to bottom center of self.rect
            local_anchor_x = 45.0
            local_anchor_y = 75.0
            blit_x = int((self.rect.centerx - cam_x) - local_anchor_x * self.scale_x)
            blit_y = int(self.rect.bottom - local_anchor_y * self.scale_y)
            surface.blit(temp_surf, (blit_x, blit_y))


class Walker:
    __slots__ = ('rect', 'vel', 't')
    W, H = 36, 30

    def __init__(self, x, y):
        self.rect = pygame.Rect(0, 0, self.W, self.H)
        self.rect.centerx = x
        self.rect.bottom = y
        self.vel = pygame.math.Vector2(-ENEMY_SPEED, 0)
        self.t = random.uniform(0, 6)

    def update(self, dt, level):
        self.t += dt
        self.vel.y = min(self.vel.y + GRAVITY * dt, MAX_FALL)
        on_ground, blocked_x = move_entity(self.rect, self.vel, dt, level)
        if blocked_x:
            self.vel.x = -self.vel.x
        elif on_ground and not solid_below(self.rect, level, ahead=self.vel.x * 0.4):
            self.vel.x = -self.vel.x

    def draw(self, surface, cam_x, theme):
        x = self.rect.x - cam_x
        y = self.rect.y
        w, h = self.W, self.H
        wob = int(math.sin(self.t * 10) * 2)
        facing = 1 if self.vel.x >= 0 else -1

        # feet
        pygame.draw.rect(surface, (120, 60, 45), (x + 4, y + h - 8, 11, 8))
        pygame.draw.rect(surface, (120, 60, 45), (x + w - 15, y + h - 8, 11, 8))

        # body
        pygame.draw.ellipse(surface, (170, 60, 90), (x, y + 6, w, h - 10))
        pygame.draw.ellipse(surface, (130, 45, 70), (x, y + 6, w, h - 10), 2)

        # arm + spiked club toward movement direction
        hand_x = x + (w - 4 if facing == 1 else 4)
        hand_y = y + h - 12
        pygame.draw.line(surface, (150, 60, 85),
                         (x + w // 2 + facing * 3, y + 12), (hand_x, hand_y - 3), 4)
        swing = math.sin(self.t * 9)
        ang = math.radians(40 + 25 * swing)
        cdx, cdy = math.cos(ang), math.sin(ang)
        ctip = (hand_x + cdx * 17 * facing, hand_y - cdy * 17)
        pygame.draw.line(surface, (100, 65, 38), (hand_x, hand_y), ctip, 5)
        pygame.draw.line(surface, (70, 42, 22), (hand_x, hand_y), ctip, 2)
        pygame.draw.circle(surface, (60, 60, 70), (int(ctip[0]), int(ctip[1])), 3)

        # cap
        cap = (90, 150, 200)
        pygame.draw.rect(surface, cap, (x + 4, y + 4 + wob, w - 8, 10), border_radius=5)

        # eyes follow direction
        pygame.draw.rect(surface, (255, 255, 255), (x + 8, y + 12, 4, 4))
        pygame.draw.rect(surface, (255, 255, 255), (x + w - 12, y + 12, 4, 4))
        pupil = 2 if facing == 1 else 0
        pygame.draw.rect(surface, (20, 20, 20), (x + 8 + pupil, y + 12, 2, 2))
        pygame.draw.rect(surface, (20, 20, 20), (x + w - 12 + pupil, y + 12, 2, 2))


class Flyer:
    __slots__ = ('base', 't', 'rect')
    W, H = 40, 28

    def __init__(self, cx, cy):
        self.base = pygame.math.Vector2(cx, cy)
        self.t = random.uniform(0, math.tau)
        self.rect = pygame.Rect(0, 0, self.W, self.H)
        self.rect.center = self.base

    def update(self, dt, level):
        self.t += dt
        x = self.base.x + math.sin(self.t * 1.6) * 70
        y = self.base.y + math.cos(self.t * 2.2) * 50
        self.rect.center = (int(x), int(y))

    def draw(self, surface, cam_x, theme):
        x = self.rect.x - cam_x
        y = self.rect.y
        w, h = self.W, self.H
        flap = int(math.sin(self.t * 14) * 6)

        # staff + glowing spear tip held in one wing
        sx, sy = x + w - 8, y + h // 2
        pygame.draw.line(surface, (95, 62, 42), (sx - 14, sy + 14), (sx + 8, sy - 14), 3)
        tipx, tipy = sx + 8, sy - 14
        pygame.draw.polygon(surface, (150, 210, 255),
                            [(tipx - 3, tipy - 9), (tipx + 3, tipy - 9), (tipx, tipy + 3)])
        pygame.draw.circle(surface, (200, 240, 255), (tipx, tipy - 7), 2)

        for dx in (-6, w - 14):
            pygame.draw.polygon(surface, (160, 220, 245),
                                [(x + 10 + dx, y + h // 2 + flap),
                                 (x - 8 + dx, y - 4 - flap),
                                 (x + 6 + dx, y + h // 2 + flap)])
        pygame.draw.ellipse(surface, (150, 100, 220), (x + 8, y + 8, w - 16, h - 14))
        pygame.draw.circle(surface, (255, 255, 255), (x + 14, y + 12), 3)
        pygame.draw.circle(surface, (255, 255, 255), (x + w - 14, y + 12), 3)
        pygame.draw.circle(surface, (30, 30, 30), (x + 14, y + 12), 1)
        pygame.draw.circle(surface, (30, 30, 30), (x + w - 14, y + 12), 1)


def _star_points(cx, cy, outer, inner, rot=0.0):
    pts = []
    for i in range(10):
        ang = rot + math.pi * i / 5
        r = outer if i % 2 == 0 else inner
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    return pts


class Star:
    __slots__ = ('cx', 'cy', 't', 'rect', 'taken')

    def __init__(self, cx, cy):
        self.cx = cx
        self.cy = cy
        self.t = random.uniform(0, math.tau)
        self.rect = pygame.Rect(cx - 14, cy - 14, 28, 28)
        self.taken = False

    @staticmethod
    def _points(cx, cy):
        return _star_points(cx, cy, 9, 4.5, 0)

    def update(self, dt):
        self.t += dt

    def draw(self, surface, cam_x):
        x = self.cx - cam_x
        y = self.cy + math.sin(self.t * 3) * 4
        glow = int(10 + math.sin(self.t * 5) * 3)
        s = pygame.Surface((glow * 2 + 30, glow * 2 + 30), pygame.SRCALPHA)
        pygame.draw.circle(s, (255, 200, 60, 55), (glow + 15, glow + 15), glow + 12)
        surface.blit(s, (int(x) - glow - 15, int(y) - glow - 15))
        pts = _star_points(x, y, 13, 6, self.t * 1.2)
        pygame.draw.polygon(surface, (255, 210, 60), pts)
        pygame.draw.polygon(surface, (255, 245, 170), pts, 2)


class Fireball:
    __slots__ = ('rect', 'dir', 't', 'life')
    W, H = 18, 18

    def __init__(self, x, y, dir_x):
        self.rect = pygame.Rect(0, 0, self.W, self.H)
        self.rect.center = (x, y)
        self.dir = dir_x
        self.t = 0.0
        self.life = FIREBALL_LIFE

    def update(self, dt, level):
        self.t += dt
        self.life -= dt
        self.rect.x += self.dir * FIREBALL_SPEED * dt
        if self._hits_solid(level):
            self.life = 0

    def _hits_solid(self, level):
        tx0, tx1 = self.rect.left // TILE, (self.rect.right - 1) // TILE
        ty0, ty1 = self.rect.top // TILE, (self.rect.bottom - 1) // TILE
        for ty in range(ty0, ty1 + 1):
            for tx in range(tx0, tx1 + 1):
                if level.tile(tx, ty) == SOLID:
                    return True
        return False

    def draw(self, surface, cam_x):
        x = self.rect.centerx - cam_x
        y = self.rect.centery
        r = 7 + int(math.sin(self.t * 40) * 2)
        pygame.draw.circle(surface, (200, 90, 20), (x, y), r + 4)
        pygame.draw.circle(surface, (255, 150, 40), (x, y), r)
        pygame.draw.circle(surface, (255, 220, 90), (x, y), max(2, r // 2))
        for i in range(3):
            bx = x - self.dir * (r + 4 + i * 5)
            br = 4 - i
            if br > 0:
                pygame.draw.circle(surface, (255, 160, 50), (int(bx), y), br)


class Coin:
    __slots__ = ('cx', 'cy', 't', 'rect', 'taken')
    R = 11

    def __init__(self, cx, cy):
        self.cx = cx
        self.cy = cy
        self.t = random.uniform(0, math.tau)
        self.rect = pygame.Rect(cx - 12, cy - 15, 24, 30)
        self.taken = False

    def update(self, dt):
        self.t += dt

    def draw(self, surface, cam_x):
        x = self.cx - cam_x
        y = self.cy + math.sin(self.t * 3) * 4
        squish = abs(math.cos(self.t * 2))
        w = int(self.R * 2 * (0.4 + 0.6 * squish))
        pygame.draw.ellipse(surface, (60, 40, 20), (x - self.R, y - self.R, self.R * 2, self.R * 2))
        pygame.draw.ellipse(surface, (255, 200, 40), (x - w // 2, y - self.R, w, self.R * 2))
        pygame.draw.ellipse(surface, (255, 235, 130), (x - w // 2, y - self.R + 3, w, self.R * 2 - 6))
        if w > 10:
            pygame.draw.line(surface, (255, 230, 120), (x, y - self.R + 4), (x, y + self.R - 4), 2)
        # rotating gleam sparkle
        gleam_angle = self.t * 6
        gx = x + math.cos(gleam_angle) * (self.R - 3)
        gy = y + math.sin(gleam_angle) * (self.R - 3)
        pygame.draw.circle(surface, (255, 255, 220), (int(gx), int(gy)), 2)


class Key:
    __slots__ = ('cx', 'cy', 't', 'rect', 'taken')

    def __init__(self, cx, cy):
        self.cx = cx
        self.cy = cy
        self.t = 0.0
        self.rect = pygame.Rect(cx - 13, cy - 16, 26, 32)
        self.taken = False

    def update(self, dt):
        self.t += dt

    def draw(self, surface, cam_x):
        x = self.cx - cam_x
        y = self.cy + math.sin(self.t * 3) * 4
        pygame.draw.circle(surface, (120, 95, 10), (x - 4, y - 4), 10)
        pygame.draw.circle(surface, (255, 210, 60), (x - 4, y - 4), 7)
        pygame.draw.circle(surface, (120, 95, 10), (x - 4, y - 4), 3)
        pygame.draw.rect(surface, (255, 210, 60), (x + 2, y - 3, 10, 5))
        pygame.draw.rect(surface, (255, 210, 60), (x + 4, y + 2, 4, 5))
        pygame.draw.rect(surface, (255, 210, 60), (x + 7, y + 5, 3, 5))


class Door:
    __slots__ = ('rect', 'opened')

    def __init__(self, tile_list):
        xs = [t[0] for t in tile_list]
        ys = [t[1] for t in tile_list]
        tx0, tx1 = min(xs), max(xs)
        ty0, ty1 = min(ys), max(ys)
        self.rect = pygame.Rect(tx0 * TILE, ty0 * TILE, (tx1 - tx0 + 1) * TILE, (ty1 - ty0 + 1) * TILE)
        self.opened = False

    def draw(self, surface, cam_x, has_key):
        x = self.rect.x - cam_x
        y = self.rect.y
        if self.opened:
            pygame.draw.rect(surface, (20, 18, 24), (x, y, self.rect.w, self.rect.h))
            pygame.draw.rect(surface, (70, 60, 80), (x, y, self.rect.w, self.rect.h), 3)
            return
        pygame.draw.rect(surface, (120, 78, 50), (x, y, self.rect.w, self.rect.h), border_radius=6)
        pygame.draw.rect(surface, (90, 58, 38), (x, y, self.rect.w, self.rect.h), 3, border_radius=6)
        pygame.draw.rect(surface, (80, 52, 34), (x + self.rect.w // 2 - 3, y, 6, self.rect.h))
        pygame.draw.rect(surface, (150, 105, 65), (x + 8, y + 8, self.rect.w - 16, self.rect.h - 16), 2)
        lock_color = (255, 220, 80) if has_key else (200, 200, 210)
        pygame.draw.circle(surface, lock_color, (x + self.rect.w // 2, y + self.rect.h - 18), 8)
        pygame.draw.rect(surface, (90, 58, 38), (x + self.rect.w // 2 - 6, y + self.rect.h - 34, 12, 14))
        pygame.draw.circle(surface, lock_color, (x + self.rect.w // 2, y + self.rect.h - 24), 4)


class Flag:
    __slots__ = ('cx', 'cy', 't', 'rect')

    def __init__(self, cx, cy):
        self.cx = cx
        self.cy = cy
        self.t = 0.0
        self.rect = pygame.Rect(cx - 15, cy - 70, 30, 70)

    def update(self, dt):
        self.t += dt

    def draw(self, surface, cam_x):
        x = self.cx - cam_x
        y = self.cy
        pygame.draw.rect(surface, (160, 165, 175), (x - 2, y - 72, 5, 74))
        pygame.draw.circle(surface, (255, 215, 60), (x, y - 76), 5)
        wave = int(math.sin(self.t * 6) * 3)
        pygame.draw.polygon(surface, (60, 180, 100),
                            [(x + 3, y - 70), (x + 34, y - 62 + wave), (x + 3, y - 52)])
        pygame.draw.circle(surface, (255, 255, 255), (x + 18, y - 61 + wave), 4)


class MovingPlatform:
    """A platform that patrols a short path and carries the player.
    axis 'x' slides side to side; axis 'y' works like a lift."""
    __slots__ = ('rect', 'sx', 'sy', 'x', 'y', 'axis', 'dist', 'speed', 'dir', 'dx', 'dy')
    H = 16

    def __init__(self, x, y, w, axis, dist, speed):
        self.rect = pygame.Rect(x, y, w, self.H)
        self.sx = float(x)
        self.sy = float(y)
        self.x = float(x)
        self.y = float(y)
        self.axis = axis
        self.dist = dist
        self.speed = speed
        self.dir = -1 if axis == "y" else 1
        self.dx = 0.0
        self.dy = 0.0

    def _overlaps_solid(self, level):
        tx0, tx1 = self.rect.left // TILE, (self.rect.right - 1) // TILE
        ty0, ty1 = self.rect.top // TILE, (self.rect.bottom - 1) // TILE
        for ty in range(ty0, ty1 + 1):
            for tx in range(tx0, tx1 + 1):
                if level.tile(tx, ty) == SOLID:
                    return True
        return False

    def update(self, dt, level):
        prev = (self.rect.x, self.rect.y)
        step = self.speed * dt * self.dir
        if self.axis == "x":
            self.x += step
            lo, hi = self.sx, self.sx + self.dist - self.rect.w
            if self.x < lo or self.x > hi:
                self.x = max(lo, min(hi, self.x))
                self.dir *= -1
        else:
            self.y += step
            lo, hi = self.sy - self.dist, self.sy
            if self.y < lo or self.y > hi:
                self.y = max(lo, min(hi, self.y))
                self.dir *= -1
        self.rect.x = int(round(self.x))
        self.rect.y = int(round(self.y))
        if self._overlaps_solid(level):
            if self.axis == "x":
                self.x -= step
            else:
                self.y -= step
            self.rect.x = int(round(self.x))
            self.rect.y = int(round(self.y))
            self.dir *= -1
        self.dx = self.rect.x - prev[0]
        self.dy = self.rect.y - prev[1]

    def draw(self, surface, cam_x, theme):
        x = self.rect.x - cam_x
        y = self.rect.y
        w, h = self.rect.w, self.rect.h
        pygame.draw.rect(surface, (160, 120, 80), (x, y, w, h))
        pygame.draw.rect(surface, (95, 68, 42), (x, y, w, 3))
        pygame.draw.rect(surface, (60, 40, 25), (x, y + h - 3, w, 3))
        if self.axis == "x":
            for wx in (x + 8, x + w - 8):
                pygame.draw.circle(surface, (45, 45, 50), (int(wx), int(y + h + 4)), 5)
                pygame.draw.circle(surface, (130, 130, 140), (int(wx), int(y + h + 4)), 2)
        else:
            for cx in (x + 6, x + w - 6):
                pygame.draw.line(surface, (150, 150, 160), (int(cx), int(y - 16)),
                                 (int(cx), int(y)), 2)
                pygame.draw.circle(surface, (150, 150, 160), (int(cx), int(y - 18)), 3)


class FallingPlank:
    """A one-way plank that shakes and drops after being stood on too long,
    then respawns after a short delay."""
    __slots__ = ('rect', 'ox', 'oy', 'stand_time', 'state_timer', 'vel', 'state', 'dx', 'dy', 't')
    H = 16

    def __init__(self, x, y, w):
        self.rect = pygame.Rect(x, y, w, self.H)
        self.ox = x
        self.oy = y
        self.stand_time = 0.0
        self.state_timer = 0.0
        self.vel = 0.0
        self.state = "idle"
        self.dx = 0.0
        self.dy = 0.0
        self.t = random.uniform(0, math.tau)

    @property
    def supports(self):
        return self.state in ("idle", "shaking")

    def update(self, dt, stood):
        prev = (self.rect.x, self.rect.y)
        if self.state == "idle":
            if stood:
                self.stand_time += dt
                if self.stand_time >= FALL_DELAY:
                    self.state = "shaking"
                    self.state_timer = 0.0
            else:
                self.stand_time = max(0.0, self.stand_time - dt * 2)
        elif self.state == "shaking":
            self.state_timer += dt
            if self.state_timer >= SHAKE_TIME:
                self.state = "falling"
                self.vel = 0.0
        elif self.state == "falling":
            self.vel = min(self.vel + GRAVITY * dt, MAX_FALL)
            self.rect.y += int(self.vel * dt)
            if self.rect.top > self.oy + HEIGHT + 100:
                self.state = "gone"
                self.state_timer = 0.0
        elif self.state == "gone":
            self.state_timer += dt
            if self.state_timer >= FALL_RESPAWN:
                self.rect.topleft = (self.ox, self.oy)
                self.stand_time = 0.0
                self.vel = 0.0
                self.state = "idle"
        self.dx = self.rect.x - prev[0]
        self.dy = self.rect.y - prev[1]

    def draw(self, surface, cam_x, theme):
        if self.state == "gone":
            return
        x = self.rect.x - cam_x
        y = self.rect.y
        w, h = self.rect.w, self.rect.h
        if self.state == "shaking":
            x += int(math.sin(self.t * 45) * 2)
        body = (150, 110, 70) if self.state == "idle" else (185, 140, 90)
        edge = (95, 68, 42) if self.state == "idle" else (110, 80, 50)
        pygame.draw.rect(surface, body, (x, y, w, h))
        pygame.draw.rect(surface, edge, (x, y, w, 3))
        pygame.draw.rect(surface, (60, 40, 25), (x, y + h - 3, w, 3))
        if self.state in ("shaking", "falling"):
            pygame.draw.line(surface, (70, 50, 35), (x + 4, y + 3), (x + 4, y + h - 3), 1)
            pygame.draw.line(surface, (70, 50, 35), (x + w - 4, y + 3), (x + w - 4, y + h - 3), 1)
