import os

import cv2
import pygame


class VideoPlayer:
    """Vídeo de fundo — decodifica só quando ativo (economiza CPU)."""

    def __init__(self, path: str | None, width: int, height: int):
        self.width = width
        self.height = height
        self.path = ""
        self.cap = None
        self.active = False
        self._last_frame: pygame.Surface | None = None
        if path:
            self.load(path)

    def load(self, path: str) -> bool:
        self.release()
        self.path = path
        if not path or not os.path.exists(path):
            return False
        self.cap = cv2.VideoCapture(path)
        self.active = self.cap.isOpened()
        return self.active

    def pause(self):
        self.active = False

    def resume(self):
        if self.cap and self.cap.isOpened():
            self.active = True

    def get_frame(self) -> pygame.Surface | None:
        if not self.active:
            return self._last_frame

        if not self.cap or not self.cap.isOpened():
            return self._last_frame

        success, frame = self.cap.read()
        if not success:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            success, frame = self.cap.read()

        if not success:
            return self._last_frame

        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame = frame.swapaxes(0, 1)
        surface = pygame.surfarray.make_surface(frame)

        if surface.get_size() != (self.width, self.height):
            surface = pygame.transform.smoothscale(surface, (self.width, self.height))

        surface = surface.convert()
        self._last_frame = surface
        return surface

    def release(self):
        if self.cap:
            self.cap.release()
            self.cap = None
        self._last_frame = None
        self.active = False
