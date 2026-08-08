import math
import random

import pygame


class Particle:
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

    def update(self, dt):
        self.vy += self.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt

    def draw(self, surface, cam_x):
        if self.life <= 0:
            return
        alpha = int(255 * max(0.0, min(1.0, self.life / self.max_life)))
        r = max(1, int(self.size * (0.4 + 0.6 * (self.life / self.max_life))))
        surf = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(surf, (*self.color, alpha), (r, r), r)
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
