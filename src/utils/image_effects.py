import pygame


def blur_image(path, size, scale=18):

    image = pygame.image.load(path).convert()

    image = pygame.transform.scale(image, size)

    small = pygame.transform.smoothscale(
        image,
        (
            max(1, size[0] // scale),
            max(1, size[1] // scale)
        )
    )

    blurred = pygame.transform.smoothscale(
        small,
        size
    )

    return blurred