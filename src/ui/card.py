import pygame
import os

from src.utils.app_paths import resolve_cover_path

CARD_WIDTH = 280
CARD_HEIGHT = 380


def load_cover(path, w=CARD_WIDTH, h=CARD_HEIGHT):

    path = resolve_cover_path(path)
    if path and os.path.exists(path):

        try:

            image = pygame.image.load(path).convert()
            image = pygame.transform.smoothscale(image, (w, h))
            return image

        except:
            pass

    return None