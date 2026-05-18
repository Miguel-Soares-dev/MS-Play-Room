import pygame
import random
import math

from src.config.constants import WIDTH, HEIGHT


# =========================================================
# PARTÍCULA
# =========================================================

class Particle:

    def __init__(self, center_x, center_y):

        # nasce fora da tela
        self.x = random.randint(-500, -100)
        self.y = random.randint(HEIGHT + 100, HEIGHT + 500)

        self.center_x = center_x
        self.center_y = center_y

        # estados
        self.phase = "arriving"

        # movimento inicial
        self.speed = random.uniform(0.04, 0.08)

        # órbita
        self.angle = random.uniform(0, math.pi * 2)

        self.radius = random.randint(250, 700)

        self.orbit_speed = random.uniform(0.08, 0.18)

        # tamanho
        self.size = random.choice([1, 1, 1, 2])

        # alpha
        self.alpha = 255

        # tempo orbitando
        self.orbit_timer = random.randint(80, 140)

        # saída
        self.exit_speed_x = random.uniform(10, 28)
        self.exit_speed_y = random.uniform(-28, -10)

        self.dead = False

    # =====================================================
    # UPDATE
    # =====================================================

    def update(self):

        # =================================================
        # CHEGANDO
        # =================================================

        if self.phase == "arriving":

            dx = self.center_x - self.x
            dy = self.center_y - self.y

            self.x += dx * self.speed
            self.y += dy * self.speed

            dist = math.hypot(dx, dy)

            # começa órbita
            if dist < 220:

                self.phase = "orbit"

        # =================================================
        # ORBITANDO
        # =================================================

        elif self.phase == "orbit":

            self.angle += self.orbit_speed

            # espiral fechando
            self.radius *= 0.985

            self.x = (
                self.center_x +
                math.cos(self.angle) * self.radius
            )

            self.y = (
                self.center_y +
                math.sin(self.angle) * self.radius
            )

            self.orbit_timer -= 1

            # começa saída
            if self.orbit_timer <= 0:

                self.phase = "leaving"

        # =================================================
        # SAINDO
        # =================================================

        elif self.phase == "leaving":

            self.x += self.exit_speed_x
            self.y += self.exit_speed_y

            self.alpha -= 2

            if self.alpha <= 0:

                self.dead = True

    # =====================================================
    # DRAW
    # =====================================================

    def draw(self, screen):

        if self.alpha <= 0:
            return

        # glow externo
        glow = pygame.Surface(
            (self.size * 18, self.size * 18),
            pygame.SRCALPHA
        )

        pygame.draw.circle(
            glow,
            (
                70,
                150,
                255,
                self.alpha // 12
            ),
            (
                glow.get_width() // 2,
                glow.get_height() // 2
            ),
            self.size * 4
        )

        screen.blit(
            glow,
            (
                self.x - glow.get_width() // 2,
                self.y - glow.get_height() // 2
            ),
            special_flags=pygame.BLEND_RGBA_ADD
        )

        # glow médio
        glow2 = pygame.Surface(
            (self.size * 10, self.size * 10),
            pygame.SRCALPHA
        )

        pygame.draw.circle(
            glow2,
            (
                120,
                190,
                255,
                self.alpha // 6
            ),
            (
                glow2.get_width() // 2,
                glow2.get_height() // 2
            ),
            self.size * 2
        )

        screen.blit(
            glow2,
            (
                self.x - glow2.get_width() // 2,
                self.y - glow2.get_height() // 2
            ),
            special_flags=pygame.BLEND_RGBA_ADD
        )

        # núcleo
        pygame.draw.circle(
            screen,
            (
                220,
                240,
                255
            ),
            (
                int(self.x),
                int(self.y)
            ),
            self.size
        )


# =========================================================
# SISTEMA
# =========================================================

class ParticleSystem:

    def __init__(self):

        self.particles = []

        # card invisível no começo
        self.card_visible = False

    # =====================================================
    # CRIAR EFEITO
    # =====================================================

    def create_card_effect(self, rect):

        self.card_visible = False

        center_x = rect.centerx
        center_y = rect.centery

        self.particles.clear()

        for _ in range(9000):

            self.particles.append(
                Particle(
                    center_x,
                    center_y
                )
            )




    
    def create_destroy_effect(self, rect):

        center_x = rect.centerx
        center_y = rect.centery

        for _ in range(8000):

            particle = Particle(
                center_x,
                center_y,
                rect
            )

        # começa já saindo
            particle.phase = "leaving"

        # espalhamento forte
            particle.x = random.randint(
                rect.x,
                rect.x + rect.width
            )

            particle.y = random.randint(
                rect.y,
                rect.y + rect.height
            )

            particle.exit_speed_x = random.uniform(8, 30)
            particle.exit_speed_y = random.uniform(-25, -8)

            self.particles.append(particle)
    # =====================================================
    # UPDATE
    # =====================================================

    def update(self):

        orbit_count = 0

        for particle in self.particles[:]:

            particle.update()

            if particle.phase == "orbit":

                orbit_count += 1

            if particle.dead:

                self.particles.remove(
                    particle
                )

        # mostra card quando partículas cobrirem ele
        if orbit_count > 5000:

            self.card_visible = True

    # =====================================================
    # DRAW
    # =====================================================

    def draw(self, screen):

        for particle in self.particles:

            particle.draw(screen)
