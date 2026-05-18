"""Painéis e textos da interface (HUD)."""

import pygame

from src.ui.theme import (
    ACCENT,
    FONT_FALLBACK,
    FONT_UI,
    PANEL_BG,
    PANEL_BORDER,
    PANEL_HIGHLIGHT,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
)


def _font(size: int, bold: bool = False) -> pygame.font.Font:
    for name in (FONT_UI, FONT_FALLBACK):
        try:
            return pygame.font.SysFont(name, size, bold=bold)
        except Exception:
            pass
    return pygame.font.SysFont(FONT_FALLBACK, size, bold=bold)


def draw_glass_panel(
    target: pygame.Surface,
    rect: pygame.Rect,
    radius: int = 14,
    border: bool = True,
):
    panel = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
    pygame.draw.rect(panel, PANEL_BG, panel.get_rect(), border_radius=radius)
    pygame.draw.rect(panel, PANEL_HIGHLIGHT, panel.get_rect(), border_radius=radius, width=1)
    if border:
        pygame.draw.rect(panel, PANEL_BORDER, panel.get_rect(), border_radius=radius, width=1)
    target.blit(panel, rect.topleft)


def build_controls_panel(lines: list[str]) -> pygame.Surface:
    font = _font(20)
    line_h = 30
    pad = 18
    w = max(font.size(line)[0] for line in lines) + pad * 2
    h = len(lines) * line_h + pad * 2 - 4

    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    draw_glass_panel(surf, surf.get_rect(), radius=12)

    y = pad
    for line in lines:
        label, _, hint = line.partition("  ")
        if hint:
            lbl = font.render(label, True, TEXT_SECONDARY)
            hnt = font.render(hint.strip(), True, TEXT_MUTED)
            surf.blit(lbl, (pad, y))
            surf.blit(hnt, (pad + lbl.get_width() + 8, y))
        else:
            surf.blit(font.render(line, True, TEXT_SECONDARY), (pad, y))
        y += line_h

    return surf


def render_title_block(title: str, path: str, title_font: pygame.font.Font, path_font: pygame.font.Font) -> pygame.Surface:
    t = title_font.render(title, True, TEXT_PRIMARY)
    p = path_font.render(path, True, TEXT_MUTED)
    pad = 24
    w = max(t.get_width(), p.get_width()) + pad * 2
    h = t.get_height() + p.get_height() + 20 + pad
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    draw_glass_panel(surf, surf.get_rect(), radius=16)
    pygame.draw.line(
        surf,
        ACCENT,
        (pad, pad + t.get_height() + 8),
        (pad + min(120, t.get_width()), pad + t.get_height() + 8),
        2,
    )
    surf.blit(t, (w // 2 - t.get_width() // 2, pad))
    surf.blit(p, (w // 2 - p.get_width() // 2, pad + t.get_height() + 16))
    return surf
