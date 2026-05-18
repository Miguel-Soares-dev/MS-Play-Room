"""Pós-processamento leve (vignette, grain) — sem escurecer a cena inteira."""

import pygame


class PostProcessor:
    """Aplica efeitos sutis sobre a cena já composta."""

    def __init__(self, width: int, height: int):
        self.width = width
        self.height = height
        self.vignette = self._build_vignette(width, height)
        self._grain_frames = [self._build_grain(width, height, seed=i * 97) for i in range(4)]
        self._grain_i = 0

    def _build_vignette(self, w: int, h: int) -> pygame.Surface:
        small_w, small_h = max(64, w // 8), max(36, h // 8)
        small = pygame.Surface((small_w, small_h), pygame.SRCALPHA)
        for y in range(small_h):
            ny = (y / max(1, small_h - 1)) * 2 - 1
            for x in range(small_w):
                nx = (x / max(1, small_w - 1)) * 2 - 1
                dist = min(1.0, (nx * nx + ny * ny) ** 0.65)
                alpha = int(85 * dist**2.4)
                small.set_at((x, y), (0, 0, 0, alpha))
        return pygame.transform.smoothscale(small, (w, h))

    def _build_grain(self, w: int, h: int, seed: int = 0) -> pygame.Surface:
        import random

        rng = random.Random(seed)
        grain = pygame.Surface((w, h), pygame.SRCALPHA)
        for _ in range(w * h // 1200):
            x = rng.randint(0, w - 1)
            y = rng.randint(0, h - 1)
            v = rng.randint(200, 255)
            grain.set_at((x, y), (v, v, v, rng.randint(4, 12)))
        return grain

    def grade_background(self, bg: pygame.Surface) -> pygame.Surface:
        """Retorna o wallpaper sem tint azulado."""
        return bg.convert()

    def apply(
        self,
        scene: pygame.Surface,
        dest: pygame.Surface,
        time_ms: int,
        frame_skip_grain: bool = False,
    ):
        dest.blit(scene, (0, 0))
        dest.blit(self.vignette, (0, 0))

        if not frame_skip_grain or (time_ms // 64) % 2 == 0:
            self._grain_i = (self._grain_i + 1) % len(self._grain_frames)
            dest.blit(self._grain_frames[self._grain_i], (0, 0))
