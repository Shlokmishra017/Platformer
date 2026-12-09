import math
import random

import pygame


# Pre-rendered particle cache: (size, color) -> list of surfaces for different alpha levels
_PARTICLE_CACHE = {}
_CACHE_MAX_SIZE = 32


def _get_particle_surf(size, color):
    """Get or create a cached particle surface for the given size and color."""
    key = (size, color)
    if key not in _PARTICLE_CACHE:
        # Create surfaces for 16 alpha levels (0-255 step 16)
        surfaces = []
        for alpha_step in range(16):
            alpha = alpha_step * 16
            surf = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
            pygame.draw.circle(surf, (*color, alpha), (size, size), size)
            surfaces.append(surf)
        _PARTICLE_CACHE[key] = surfaces
        # Simple cache eviction
        if len(_PARTICLE_CACHE) > _CACHE_MAX_SIZE:
            _PARTICLE_CACHE.pop(next(iter(_PARTICLE_CACHE)))
    return _PARTICLE_CACHE[key]


class Particle:
    __slots__ = ('x', 'y', 'vx', 'vy', 'life', 'max_life', 'color', 'size', 'gravity', '_cached_surfaces', '_base_size')

    def __init__(self, x, y, vx, vy, life, color, size, gravity=400.0):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.life = life
        self.max_life = life
        self.color = color
        self.size = size
        self.gravity = gravity
        self._base_size = size
        self._cached_surfaces = _get_particle_surf(max(1, int(size)), color)

    def update(self, dt):
        self.vy += self.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt

    def draw(self, surface, cam_x):
        if self.life <= 0:
            return
        life_ratio = self.life / self.max_life
        alpha_idx = int(life_ratio * 15)
        if alpha_idx < 0:
            return
        r = max(1, int(self._base_size * (0.4 + 0.6 * life_ratio)))
        surf = self._cached_surfaces[alpha_idx]
        surface.blit(surf, (int(self.x - cam_x - r), int(self.y - r)))


class ParticleSystem:
    def __init__(self):
        self.items = []

    def emit(self, x, y, count, color, speed=200.0, angle=math.pi, spread=math.pi, size=4.0,
             lifetime=0.5, gravity=400.0):
        for _ in range(count):
            a = angle + random.uniform(-spread / 2, spread / 2)
            v = speed * random.uniform(0.4, 1.0)
            self.items.append(Particle(
                x + random.uniform(-4, 4),
                y + random.uniform(-4, 4),
                math.cos(a) * v,
                math.sin(a) * v,
                lifetime * random.uniform(0.6, 1.0),
                color,
                size * random.uniform(0.7, 1.2),
                gravity,
            ))

    def burst(self, x, y, color, count=24, speed=260.0, gravity=500.0):
        self.emit(x, y, count, color, speed=speed, angle=math.pi / 2, spread=math.tau,
                  size=5.0, lifetime=0.6, gravity=gravity)

    def poof(self, x, y, color, count=12, speed=140.0):
        self.emit(x, y, count, color, speed=speed, angle=-math.pi / 2, spread=math.pi * 0.7,
                  size=3.0, lifetime=0.35, gravity=-60.0)

    def update(self, dt):
        for p in self.items:
            p.update(dt)
        self.items = [p for p in self.items if p.life > 0]

    def draw(self, surface, cam_x):
        for p in self.items:
            p.draw(surface, cam_x)
