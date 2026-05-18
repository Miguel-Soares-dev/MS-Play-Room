
import math
import random
import pygame

from src.ui.theme import ACCENT_SOFT

PARTICLE_WHITE = (210, 218, 235)
PARTICLE_BLUE = (60, 190, ACCENT_SOFT[2])
BLUE_RATIO = 0.72


def _particle_color() -> tuple[int, int, int]:
    if random.random() < BLUE_RATIO:
        return PARTICLE_BLUE
    return PARTICLE_WHITE


class AmbientParticles:
    def __init__(self, width: int, height: int, count: int = 40):
        self.width = width
        self.height = height
        self._layer = pygame.Surface((width, height), pygame.SRCALPHA)
        self._blend = getattr(pygame, "BLEND_RGBA_ADD", pygame.BLEND_ADD)
        self.dots = []
        for _ in range(count):
            self.dots.append({
                "x": random.uniform(0, width),
                "y": random.uniform(0, height),
                "r": random.uniform(1.4, 2.8),
                "speed": random.uniform(0.25, 0.65),
                "phase": random.uniform(0, math.pi * 2),
                "alpha": random.randint(70, 150),
                "color": _particle_color(),
            })

    def update(self, dt: float = 1.0):
        for d in self.dots:
            d["y"] -= d["speed"] * dt
            d["phase"] += 0.025 * dt
            if d["y"] < -12:
                d["y"] = self.height + 12
                d["x"] = random.uniform(0, self.width)

    def draw(self, target: pygame.Surface, time_ms: int):
        self._layer.fill((0, 0, 0, 0))
        t = time_ms * 0.001
        for d in self.dots:
            pulse = (math.sin(t * 2.2 + d["phase"]) + 1) * 0.5
            alpha = int(d["alpha"] * (0.75 + 0.25 * pulse))
            pygame.draw.circle(
                self._layer,
                (*d["color"], alpha),
                (int(d["x"]), int(d["y"])),
                max(2, int(d["r"])),
            )
        target.blit(self._layer, (0, 0), special_flags=self._blend)
