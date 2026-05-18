"""Menu de tipo de fundo (imagem ou vídeo do jogo)."""

import pygame

from src.ui.hud import draw_glass_panel
from src.ui.theme import ACCENT, FONT_FALLBACK, FONT_UI, TEXT_MUTED, TEXT_PRIMARY, TEXT_SECONDARY

BG_MODE_IMAGE = "image"
BG_MODE_VIDEO = "video"


def _font(size: int, bold: bool = False) -> pygame.font.Font:
    for name in (FONT_UI, FONT_FALLBACK):
        try:
            return pygame.font.SysFont(name, size, bold=bold)
        except Exception:
            pass
    return pygame.font.SysFont(FONT_FALLBACK, size, bold=bold)


class BgSettingsMenu:

    def __init__(self, screen_w: int, screen_h: int):
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.open = False
        self.cursor = 0
        self.status = ""
        self._options = [
            (BG_MODE_IMAGE, "Imagem do jogo"),
            (BG_MODE_VIDEO, "Vídeo do jogo (trailer)"),
        ]

    def open_for_game(self, current_mode: str):
        self.open = True
        self.status = ""
        self.cursor = 0 if current_mode != BG_MODE_VIDEO else 1

    def close(self):
        self.open = False
        self.status = ""

    def set_status(self, text: str):
        self.status = text

    def handle_key(self, key: int) -> str | None:
        """Retorna o modo escolhido, 'close' ou None."""
        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            self.close()
            return "close"

        if key in (pygame.K_UP, pygame.K_w):
            self.cursor = (self.cursor - 1) % len(self._options)
            return None

        if key in (pygame.K_DOWN, pygame.K_s):
            self.cursor = (self.cursor + 1) % len(self._options)
            return None

        if key in (pygame.K_RETURN, pygame.K_SPACE):
            mode, _ = self._options[self.cursor]
            self.close()
            return mode

        return None

    def handle_button(self, button: int) -> str | None:
        if button == 1:
            self.close()
            return "close"
        if button == 0:
            mode, _ = self._options[self.cursor]
            self.close()
            return mode
        return None

    def draw(self, target: pygame.Surface, game_name: str, current_mode: str):
        if not self.open:
            return

        dim = pygame.Surface((self.screen_w, self.screen_h), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        target.blit(dim, (0, 0))

        font_title = _font(30, bold=True)
        font_opt = _font(22)
        font_hint = _font(18)
        font_status = _font(17)

        pad = 28
        line_h = 44
        panel_w = 520
        panel_h = 320 + (24 if self.status else 0)
        px = (self.screen_w - panel_w) // 2
        py = (self.screen_h - panel_h) // 2

        panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        draw_glass_panel(panel, panel.get_rect(), radius=16)

        y = pad
        title = font_title.render("Fundo do jogo", True, TEXT_PRIMARY)
        panel.blit(title, (panel_w // 2 - title.get_width() // 2, y))
        y += 44

        sub = font_hint.render(game_name, True, TEXT_MUTED)
        panel.blit(sub, (panel_w // 2 - sub.get_width() // 2, y))
        y += 36

        for i, (mode, label) in enumerate(self._options):
            selected = i == self.cursor
            active = mode == current_mode
            color = ACCENT if selected else TEXT_SECONDARY
            prefix = "▸ " if selected else "  "
            suffix = "  ✓" if active else ""
            text = font_opt.render(prefix + label + suffix, True, color)
            panel.blit(text, (pad, y))
            y += line_h

        hints = [
            "↑ ↓ Navegar",
            "ENTER Confirmar",
            "ESC Fechar",
        ]
        y += 8
        for hint in hints:
            h = font_hint.render(hint, True, TEXT_MUTED)
            panel.blit(h, (pad, y))
            y += 24

        if self.status:
            st = font_status.render(self.status, True, ACCENT)
            panel.blit(st, (pad, panel_h - pad - st.get_height()))

        target.blit(panel, (px, py))
