import pygame
import math

from src.ui.card import load_cover, CARD_WIDTH, CARD_HEIGHT
from src.ui.theme import CARD_BRANCO, CARD_CINZA, CARD_DESTAQUE, FONT_FALLBACK, FONT_UI


def _font(size: int, bold: bool = False) -> pygame.font.Font:
    for name in (FONT_UI, FONT_FALLBACK):
        try:
            return pygame.font.SysFont(name, size, bold=bold)
        except Exception:
            pass
    return pygame.font.SysFont(FONT_FALLBACK, size, bold=bold)


def draw_selection_glow(screen, cx: int, cy: int, phase: float):
    """Contorno claro no card selecionado — sem bloom azul."""
    w = int(CARD_WIDTH * 1.08)
    h = int(CARD_HEIGHT * 1.08)
    ox, oy = cx - w // 2, cy - h // 2
    pulse = (math.sin(phase) + 1) * 0.5
    border_a = int(140 + 50 * pulse)
    pygame.draw.rect(
        screen,
        (235, 238, 245, border_a),
        (ox, oy, w, h),
        2,
        border_radius=18,
    )


def draw_card(screen, game, x, y, selected=False, alpha=255):

    escala = 1.08 if selected else 0.92
    w = int(CARD_WIDTH * escala)
    h = int(CARD_HEIGHT * escala)
    ox = x - w // 2
    oy = y - h // 2

    # Sombra suave
    sombra = pygame.Surface((w + 28, h + 28), pygame.SRCALPHA)
    shadow_a = 130 if selected else 85
    pygame.draw.rect(
        sombra,
        (0, 0, 0, shadow_a),
        (14, 14, w, h),
        border_radius=18,
    )
    screen.blit(sombra, (ox - 14, oy - 14))

    card_surf = pygame.Surface((w, h), pygame.SRCALPHA)
    capa = load_cover(game.get("cover"), w, h)

    if capa:
        mask = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, w, h), border_radius=18)
        card_surf.blit(capa, (0, 0))
        card_surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    else:
        cor_fundo = (18, 28, 52) if selected else (14, 18, 38)
        pygame.draw.rect(card_surf, cor_fundo, (0, 0, w, h), border_radius=18)
        letra = game.get("name", "?")[0].upper()
        cor_letra = CARD_DESTAQUE if selected else CARD_CINZA
        icone = _font(int(w * 0.38), bold=True).render(letra, True, cor_letra)
        card_surf.blit(icone, (w // 2 - icone.get_width() // 2, h // 2 - icone.get_height() // 2))

    gradiente = pygame.Surface((w, h), pygame.SRCALPHA)
    for i in range(h):
        a = int((i / h) ** 2.2 * 210)
        pygame.draw.line(gradiente, (0, 0, 0, a), (0, i), (w, i))
    card_surf.blit(gradiente, (0, 0))

    card_surf.set_alpha(alpha)
    screen.blit(card_surf, (ox, oy))

    if selected:
        pygame.draw.rect(
            screen,
            (210, 215, 225),
            (ox, oy, w, h),
            2,
            border_radius=18,
        )

    # Faixa de título (vidro)
    bar_h = 56
    overlay_nome = pygame.Surface((w, bar_h), pygame.SRCALPHA)
    pygame.draw.rect(overlay_nome, (8, 12, 24, 190), (0, 0, w, bar_h), border_radius=0)
    pygame.draw.line(overlay_nome, (255, 255, 255, 40), (0, 0), (w, 0), 1)
    screen.blit(overlay_nome, (ox, oy + h - bar_h))

    nome = _font(19).render(game.get("name", ""), True, CARD_BRANCO)
    screen.blit(nome, (ox + w // 2 - nome.get_width() // 2, oy + h - 40))
