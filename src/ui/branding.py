"""Logo MS PLAY ROOM — alinhado e sem brilho azul."""

import pygame

from src.ui.theme import ACCENT, FONT_FALLBACK, FONT_UI, TEXT_PRIMARY, TEXT_SECONDARY


def _pick_font(size: int, bold: bool = False) -> pygame.font.Font:
    for name in (FONT_UI, "Calibri", FONT_FALLBACK):
        try:
            return pygame.font.SysFont(name, size, bold=bold)
        except Exception:
            continue
    return pygame.font.SysFont(FONT_FALLBACK, size, bold=bold)


def _render_spaced(font: pygame.font.Font, text: str, color: tuple, spacing: int = 5) -> pygame.Surface:
    glyphs = []
    total_w = 0
    max_h = 0
    for ch in text:
        if ch == " ":
            total_w += spacing * 2
            continue
        g = font.render(ch, True, color)
        glyphs.append(g)
        total_w += g.get_width() + spacing
        max_h = max(max_h, g.get_height())

    surf = pygame.Surface((max(total_w, 1), max(max_h, 1)), pygame.SRCALPHA)
    x = 0
    for g in glyphs:
        surf.blit(g, (x, (max_h - g.get_height()) // 2))
        x += g.get_width() + spacing
    return surf


def build_logo() -> pygame.Surface:
    """MS em cima; PLAY ROOM centralizado abaixo (mesmo eixo)."""
    font_ms = _pick_font(88, bold=True)
    font_sub = _pick_font(24)

    ms_main = font_ms.render("MS", True, TEXT_PRIMARY)
    sub = _render_spaced(font_sub, "PLAY ROOM", TEXT_SECONDARY, spacing=5)

    gap = 10
    line_h = 2
    inner_w = max(ms_main.get_width(), sub.get_width())
    inner_h = ms_main.get_height() + gap + line_h + gap + sub.get_height()

    pad_x, pad_y = 20, 14
    w = inner_w + pad_x * 2
    h = inner_h + pad_y * 2

    logo = pygame.Surface((w, h), pygame.SRCALPHA)

    ms_x = pad_x + (inner_w - ms_main.get_width()) // 2
    ms_y = pad_y
    logo.blit(ms_main, (ms_x, ms_y))

    line_y = ms_y + ms_main.get_height() + gap
    line_w = min(inner_w, ms_main.get_width() + 24)
    line_x = pad_x + (inner_w - line_w) // 2
    pygame.draw.line(logo, ACCENT, (line_x, line_y), (line_x + line_w, line_y), line_h)

    sub_x = pad_x + (inner_w - sub.get_width()) // 2
    sub_y = line_y + line_h + gap
    logo.blit(sub, (sub_x, sub_y))

    return logo
