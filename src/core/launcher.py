import pygame
import os
import subprocess
import tkinter as tk
import time
import threading
import math
import win32gui
import win32con


from tkinter import filedialog

from src.config.constants import *
from src.config.settings import STEAMGRIDDB_API_KEY

from src.managers.game_manager import GameManager
from src.services.steamgriddb_service import SteamGridDBService
from src.services.music_service import MusicService
from src.services.video_bg_service import VideoBgService
from src.utils.app_paths import resolve_background_path
from src.utils.resource_path import resource_path

from src.utils.file_utils import normalizar_nome_busca, pegar_nome_jogo
from src.ui.renderer import draw_card, draw_selection_glow
from src.ui.branding import build_logo
from src.ui.post_process import PostProcessor
from src.ui.hud import build_controls_panel, render_title_block
from src.ui.ambient import AmbientParticles
from src.ui.bg_settings_menu import BgSettingsMenu, BG_MODE_IMAGE, BG_MODE_VIDEO
from src.ui.transitions import (
    ease_in_out_cubic,
    ease_in_quad,
    ease_out_back,
    ease_out_cubic,
    lerp,
)
from src.ui.theme import ACCENT, FONT_FALLBACK, FONT_UI, TEXT_MUTED, TEXT_PRIMARY
from src.video.video_player import VideoPlayer



class Launcher:

    # ──────────────────────────────────────────────
    # INIT
    # ──────────────────────────────────────────────

    def __init__(self):
        pygame.init()
        pygame.font.init()
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
        pygame.joystick.init()

        # Tela
        self.screen = pygame.display.set_mode(
            (WIDTH, HEIGHT),
            pygame.DOUBLEBUF | pygame.HWSURFACE,
        )

        icon = pygame.image.load(resource_path("assets/icon.ico"))
        pygame.display.set_icon(icon)

        pygame.display.set_caption("MS PLAY ROOM")

        self.clock   = pygame.time.Clock()
        self.running = True

        # Caches
        self.bg_cache            = {}
        self.card_cache          = {}
        self.selected_card_cache = {}
        self.music_cache         = {}

        # Controle
        self.joystick              = None
        self.last_axis_move        = 0
        self._axis_ignore_until    = 0.0
        self._full_reconnect_pending = False
        self._full_reconnect_at    = 0.0
        self._joy_status_surf      = None
        self._joy_connected        = None
        self.rumble_lock           = threading.Lock()
        self._allowed_events = (
            pygame.QUIT,
            pygame.KEYDOWN,
            pygame.JOYBUTTONDOWN,
            pygame.JOYDEVICEADDED,
            pygame.JOYDEVICEREMOVED,
        )
        pygame.event.set_allowed(self._allowed_events)
        self._connect_first_controller()

        # Vídeos de fundo (menu padrão + trailer do jogo)
        # Fundo preto fixo
        # Vídeos de fundo
        self.game_bg_video = VideoPlayer(None, WIDTH, HEIGHT)
        self.video_bg_service = VideoBgService()
        self.game_video_frame = None
        self.game_video_last_update = 0
        self._artwork_fetching = False
        self._artwork_result = None
        self._artwork_lock = threading.Lock()
        self._display_bg_kind = BG_KIND_BLACK
        self._target_bg_kind = BG_KIND_BLACK
        self._from_bg_kind = BG_KIND_BLACK
        self.bg_menu = BgSettingsMenu(WIDTH, HEIGHT)
        self._bg_download_result = None
        self._fade_from_layer = None
        self._fade_to_layer = None
        self._boot_overlay = pygame.Surface((WIDTH, HEIGHT))
        self._boot_overlay.fill((0, 0, 0))

        # Estado de abertura do jogo
        self.launching_game = False
        self.launch_anim = 0.0
        self.launch_target_game = None

        # Fade UI
        self.ui_alpha = 255

        # SFX
        self._load_sfx()

        # Música de serviço
        self.music_service  = MusicService()
        self.current_music  = None
        self.music_loading  = False

        # Música de fundo padrão
        self.sfx_boot.play()
        pygame.mixer.music.load(resource_path("assets/sounds/music.mp3"))
        pygame.mixer.music.set_volume(BG_MUSIC_VOLUME)
        pygame.mixer.music.play(-1)

        # Managers
        self.game_manager = GameManager()
        self.games        = self.game_manager.games
        self.sgdb         = SteamGridDBService(STEAMGRIDDB_API_KEY)

        # Estado
        self.selected      = 0
        self.current_scroll = 0.0
        self.target_scroll  = 0.0
        self.current_bg     = None
        self.bg_from        = None
        self.bg_to          = None
        self.bg_blend       = 1.0
        self.title_from     = None
        self.title_to       = None
        self.title_blend    = 1.0
        self._card_entrance_name = None
        self._card_entrance_t    = 1.0
        self.boot_alpha     = 255

        # Render: cena + pós-processamento (shaders em CPU)
        self.scene = pygame.Surface((WIDTH, HEIGHT))
        self.post  = PostProcessor(WIDTH, HEIGHT)
        self.ambient = AmbientParticles(WIDTH, HEIGHT, count=40)

        # Fontes e UI
        self._init_fonts()
        self._init_ui_cache()

        # Superfícies de overlay/gradiente
        self._init_surfaces()

        self.title_block = None

        if self.games:
            self.transition_to_selected(instant=True)
            self._schedule_artwork_fetch(self.selected)

    # ──────────────────────────────────────────────
    # HELPERS DE INICIALIZAÇÃO
    # ──────────────────────────────────────────────

    def _load_sfx(self):
        def sfx(path):
            return pygame.mixer.Sound(path)

        self.sfx_move   = sfx(resource_path("assets/sounds/move.wav"))
        self.sfx_select = sfx(resource_path("assets/sounds/select.wav"))
        self.sfx_boot   = sfx(resource_path("assets/sounds/boot.wav"))
        self.sfx_create = sfx(resource_path("assets/sounds/create.wav"))
        self.sfx_delete = sfx(resource_path("assets/sounds/delete.wav"))

    def _sys_font(self, size: int, bold: bool = False) -> pygame.font.Font:
        for name in (FONT_UI, FONT_FALLBACK):
            try:
                return pygame.font.SysFont(name, size, bold=bold)
            except Exception:
                pass
        return pygame.font.SysFont(FONT_FALLBACK, size, bold=bold)

    def _init_fonts(self):
        self.title_font = self._sys_font(32, bold=True)
        self.path_font  = self._sys_font(17)
        self.small_font = self._sys_font(17)

    def _init_ui_cache(self):
        self.logo = build_logo()
        self.controls_panel = build_controls_panel([
            "← →   Navegar",
            "ENTER   Abrir jogo",
            "M   Fundo do jogo",
            "A   Adicionar jogo",
            "DEL   Remover jogo",
            "ESC   Sair",
        ])

    def _restore_display(self):
        """Restaura a janela após iconify ou diálogo do sistema."""
        self.screen = pygame.display.set_mode(
            (WIDTH, HEIGHT),
            pygame.DOUBLEBUF | pygame.HWSURFACE,
        )
        pygame.display.set_caption("MS PLAY ROOM")

    def _init_surfaces(self):
        self.overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.overlay.fill((0, 0, 0, 38))

        self.gradiente_top = pygame.Surface((WIDTH, 160), pygame.SRCALPHA)
        for i in range(160):
            alpha = int(((160 - i) / 160) * 90)
            pygame.draw.line(self.gradiente_top, (0, 0, 0, alpha), (0, i), (WIDTH, i))

        self.gradiente_bottom = pygame.Surface((WIDTH, 220), pygame.SRCALPHA)
        for i in range(220):
            alpha = int((i / 220) ** 1.3 * 110)
            pygame.draw.line(self.gradiente_bottom, (0, 0, 0, alpha), (0, i), (WIDTH, i))

        self._cards_layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self._title_layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self._controls_alpha = -1
        self._controls_faded = None
        self._scaled_card_cache = {}
        self._launch_glow_cache = {}

    # ──────────────────────────────────────────────
    # CONTROLE / VIBRAÇÃO
    # ──────────────────────────────────────────────

    def _connect_first_controller(self):
        """Conecta o primeiro controle já presente (sem reinicializar o subsistema)."""
        try:
            if pygame.joystick.get_count() > 0:
                joy = pygame.joystick.Joystick(0)
                if not joy.get_init():
                    joy.init()
                self.joystick = joy
                self._axis_ignore_until = time.time() + AXIS_WARMUP
                print(f"Controle conectado: {joy.get_name()}")
                self._rumble_async(0.3, 1.0, 250)
            else:
                self.joystick = None
        except Exception as exc:
            print(f"Erro ao conectar controle: {exc}")
            self.joystick = None

    def _on_joystick_added(self, device_index: int):
        """Hot-plug: evita joystick.quit()/init() — principal causa de travamento."""
        if self.joystick is not None:
            return
        try:
            joy = pygame.joystick.Joystick(device_index)
            joy.init()
            self.joystick = joy
            self._axis_ignore_until = time.time() + AXIS_WARMUP
            self._invalidate_joy_status()
            print(f"Controle conectado: {joy.get_name()}")
            self._rumble_async(0.3, 1.0, 250)
        except Exception as exc:
            print(f"Erro ao conectar controle: {exc}")
            self._schedule_full_reconnect()

    def _on_joystick_removed(self, instance_id: int):
        if not self.joystick:
            return
        try:
            if self.joystick.get_instance_id() != instance_id:
                return
        except Exception:
            pass
        self.joystick = None
        self._invalidate_joy_status()
        print("Controle desconectado.")

    def _schedule_full_reconnect(self, delay: float = JOY_RECONNECT_DEBOUNCE):
        """Reinit completo só em erro — debounced para não empilhar chamadas."""
        self._full_reconnect_pending = True
        self._full_reconnect_at = time.time() + delay

    def _process_pending_reconnect(self):
        if not self._full_reconnect_pending:
            return
        if time.time() < self._full_reconnect_at:
            return
        self._full_reconnect_pending = False
        self._full_joystick_reinit()

    def _full_joystick_reinit(self):
        """Último recurso: reinicializa o subsistema de joystick (pode travar brevemente)."""
        try:
            pygame.joystick.quit()
            pygame.joystick.init()
            pygame.event.set_allowed(self._allowed_events)
            count = pygame.joystick.get_count()
            print(f"Reinit joystick — controles: {count}")
            if count > 0:
                joy = pygame.joystick.Joystick(0)
                joy.init()
                self.joystick = joy
                self._axis_ignore_until = time.time() + AXIS_WARMUP
                self._invalidate_joy_status()
                self._rumble_async(0.3, 1.0, 250)
            else:
                self.joystick = None
                self._invalidate_joy_status()
        except Exception as exc:
            print(f"Erro reinit controle: {exc}")
            self.joystick = None
            self._invalidate_joy_status()

    def _invalidate_joy_status(self):
        self._joy_status_surf = None
        self._joy_connected = None

    def safe_rumble(self, low: float, high: float, duration: int):
        """Dispara rumble com lock para evitar race-condition."""
        if not self.joystick:
            return
        try:
            with self.rumble_lock:
                self.joystick.rumble(low, high, duration)
        except Exception as exc:
            print(f"Erro rumble: {exc}")

    def _rumble_async(self, low: float, high: float, duration: int):
        """Envia rumble em thread separada para não bloquear o loop principal."""
        threading.Thread(
            target=self.safe_rumble,
            args=(low, high, duration),
            daemon=True,
        ).start()

    def dualsense_move_vibration(self, direction: str = "right"):
        if not self.joystick:
            return
        if direction == "right":
            self._rumble_async(0.2, 0.8, 120)
        else:
            self._rumble_async(0.8, 0.2, 120)

    def game_launch_rumble(self):
        sequence = [
            (1.0, 1.0, 120),
            (0.0, 0.0, 60),
            (1.0, 0.7, 140),
            (0.0, 0.0, 70),
            (0.6, 1.0, 180),
        ]
        for low, high, dur in sequence:
            self.safe_rumble(low, high, dur)
            time.sleep(dur / 1000)

    # ──────────────────────────────────────────────
    # MÚSICA
    # ──────────────────────────────────────────────

    def load_music_async(self, game_name: str):
        """Carrega a música do jogo em background, evitando múltiplas cargas simultâneas."""
        if self.music_loading:
            return
        self.music_loading = True

        def worker():
            try:
                self._play_game_music(game_name)
            finally:
                self.music_loading = False

        threading.Thread(target=worker, daemon=True).start()

    def _play_game_music(self, game_name: str):
        try:
            music_path = self.music_cache.get(game_name)

            if not music_path:
                music_path = self.music_service.baixar_preview(game_name)
                if music_path:
                    self.music_cache[game_name] = music_path

            if not music_path or not os.path.exists(music_path):
                return

            if self.current_music == music_path:
                return

            pygame.mixer.music.stop()
            pygame.mixer.music.load(music_path)
            pygame.mixer.music.set_volume(MUSIC_VOLUME)
            pygame.mixer.music.play(-1)
            self.current_music = music_path
            print(f"Música: {game_name}")

        except Exception as exc:
            print(f"Erro ao reproduzir música: {exc}")

    # ──────────────────────────────────────────────
    # BACKGROUND / TRANSIÇÕES
    # ──────────────────────────────────────────────

    def _load_bg_surface(self, game: dict) -> pygame.Surface | None:
        bg_path = resolve_background_path(game.get("background"))
        if not bg_path or not os.path.exists(bg_path):
            return None

        cache_key = f"{bg_path}::v{BG_CACHE_VER}"
        if cache_key in self.bg_cache:
            return self.bg_cache[cache_key]

        try:
            img = pygame.image.load(bg_path).convert()
            img = pygame.transform.smoothscale(img, (WIDTH, HEIGHT))
            img = self.post.grade_background(img)
            dark = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            dark.fill((0, 0, 0, BG_DARK_ALPHA))
            img.blit(dark, (0, 0))
            self.bg_cache[cache_key] = img
            return img
        except Exception as exc:
            print(f"Erro ao carregar background '{bg_path}': {exc}")
            return None

    def _resolve_background(self, game: dict) -> tuple[str, pygame.Surface | None]:
        mode = game.get("bg_mode", BG_MODE_IMAGE)
        if mode == BG_MODE_VIDEO:
            path = game.get("background_video")
            if path and os.path.exists(path) and self.game_bg_video is not None and self.game_bg_video.load(path):
                return BG_KIND_GAME_VIDEO, None
            surf = self._load_bg_surface(game)
            if surf:
                return BG_KIND_IMAGE, surf
            return BG_KIND_BLACK, None

        surf = self._load_bg_surface(game)
        if surf:
            return BG_KIND_IMAGE, surf
        return BG_KIND_BLACK, None

    def _current_bg_snapshot(self) -> pygame.Surface | None:
        if self.bg_blend >= 1.0 and self.bg_to is not None:
            return self.bg_to
        if self.bg_blend > 0 and self.bg_from is not None:
            return self.bg_from
        if self._display_bg_kind == BG_KIND_GAME_VIDEO:
            frame = self._get_game_video_frame()
            return frame.copy() if frame else None
        if self.current_bg is not None:
            return self.current_bg
       
        return None

    def _active_bg_kind(self) -> str:
        if self.bg_blend < 1.0:
            return self._target_bg_kind
        return self._display_bg_kind


    

    def _clear_fade_layers(self):
        self._fade_from_layer = None
        self._fade_to_layer = None

    def _prepare_fade_layers(self):
        self._clear_fade_layers()
        if self.bg_from is not None:
            self._fade_from_layer = self.bg_from.copy()
        if self.bg_to is not None:
            self._fade_to_layer = self.bg_to.copy()

    def transition_to_selected(self, instant: bool = False, card_entrance: bool = False):
        if not self.games:
            return

        game = self.games[self.selected]
        new_kind, new_bg = self._resolve_background(game)
        self._target_bg_kind = new_kind
        new_title = render_title_block(
            game["name"],
            game["path"],
            self.title_font,
            self.path_font,
        )

        if card_entrance:
            self._card_entrance_name = game["name"]
            self._card_entrance_t = 0.0

        if instant:
            self.bg_from = None
            self.bg_to = new_bg
            self.bg_blend = 1.0
            self.current_bg = new_bg
            self._display_bg_kind = new_kind
            self._from_bg_kind = new_kind
            self.title_from = None
            self.title_to = new_title
            self.title_block = new_title
            self.title_blend = 1.0
            self._clear_fade_layers()
            self.load_music_async(game["name"])
            return

        self._from_bg_kind = self._display_bg_kind
        self.bg_from = self._current_bg_snapshot()
        self.bg_to = new_bg
        self.bg_blend = 0.0
        self.current_bg = new_bg
        self._prepare_fade_layers()

        self.title_from = self.title_block
        self.title_to = new_title
        self.title_blend = 0.0

        
        self.load_music_async(game["name"])

    def _update_transitions(self, dt: float):
        if self.bg_blend < 1.0:
            self.bg_blend = min(1.0, self.bg_blend + dt / BG_TRANSITION_S)
            if self.bg_blend >= 1.0:
                self._display_bg_kind = self._target_bg_kind
                self._clear_fade_layers()
        if self.title_blend < 1.0:
            self.title_blend = min(1.0, self.title_blend + dt / BG_TRANSITION_S)
            if self.title_blend >= 1.0:
                self.title_block = self.title_to
                self.title_from = None
        if self._card_entrance_t < 1.0:
            self._card_entrance_t = min(1.0, self._card_entrance_t + dt / 0.4)

    def _launch_progress(self) -> float:
        return min(1.0, self.launch_anim / LAUNCH_DURATION)

    def _launch_card_transform(self, p: float) -> tuple[float, int, int]:
        """Escala, alpha e deslocamento Y do card durante o lançamento."""
        if p < 0.12:
            t = p / 0.12
            scale = lerp(1.0, 0.93, ease_in_out_cubic(t))
            alpha = 255
            lift = 0
        elif p < 0.52:
            t = (p - 0.12) / 0.40
            scale = lerp(0.93, 1.34, ease_out_back(t))
            alpha = 255
            lift = int(lerp(0, -28, ease_out_cubic(t)))
        else:
            t = (p - 0.52) / 0.48
            scale = lerp(1.34, 1.72, ease_in_quad(t))
            alpha = int(lerp(255, 0, ease_in_out_cubic(t)))
            lift = int(lerp(-28, -52, ease_out_cubic(t)))

        return scale, alpha, lift

    def update_launch_animation(self, dt):

        if not self.launching_game:
            return

        self.launch_anim += dt
        p = self._launch_progress()

        self.ui_alpha = max(
            0,
            int(255 * (1.0 - ease_in_out_cubic(min(1.0, p / 0.72)))),
        )

        if self.launch_anim >= LAUNCH_DURATION:

            self.launching_game = False
            game = self.launch_target_game

            pygame.display.iconify()

            process = subprocess.Popen(game["path"])
            process.wait()

            self._restore_display()

            self.ui_alpha = 0
            fade_start = time.time()

            while self.ui_alpha < 255:
                elapsed = time.time() - fade_start
                t = min(1.0, elapsed / 0.55)
                self.ui_alpha = int(255 * ease_out_cubic(t))
                self.draw()
                pygame.display.update()
                self.clock.tick(FPS)


    def _get_game_video_frame(self) -> pygame.Surface | None:
        now = pygame.time.get_ticks()
        if now - self.game_video_last_update > VIDEO_INTERVAL:
            self.game_video_last_update = now
            frame = self.game_bg_video.get_frame()
            if frame is not None:
                graded = frame.copy()
                dark = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                dark.fill((0, 0, 0, BG_DARK_ALPHA))
                graded.blit(dark, (0, 0))
                self.game_video_frame = graded
        return self.game_video_frame

    def _blit_game_video(self, target: pygame.Surface, alpha: int = 255):
        frame = self._get_game_video_frame()
        if not frame:
            target.fill((0, 0, 0))
            return
        if alpha >= 255:
            target.blit(frame, (0, 0))
        else:
            layer = frame.copy()
            layer.set_alpha(alpha)
            target.blit(layer, (0, 0))

    def _blit_bg_for_kind(
        self,
        target: pygame.Surface,
        kind: str,
        alpha: int = 255
    ):

        # =====================================================
        # FUNDO PRETO
        # =====================================================

        if kind == BG_KIND_BLACK:

            target.fill((0, 0, 0))
            return

        # =====================================================
        # IMAGEM
        # =====================================================

        if kind == BG_KIND_IMAGE and self.bg_to:

            if alpha >= 255:

                target.blit(
                    self.bg_to,
                    (0, 0)
                )

            else:

                layer = self._fade_to_layer or self.bg_to

                layer.set_alpha(alpha)

                target.blit(
                    layer,
                    (0, 0)
                )

                layer.set_alpha(255)


    def toggle_bg_menu(self):
        if not self.games:
            return
        if self.bg_menu.open:
            self.bg_menu.close()
        else:
            game = self.games[self.selected]
            self.bg_menu.open_for_game(game.get("bg_mode", BG_MODE_IMAGE))

    def _apply_bg_mode(self, mode: str):
        if not self.games:
            return
        idx = self.selected
        game = self.games[idx]
        if game.get("bg_mode", BG_MODE_IMAGE) == mode:
            return

        self.game_manager.atualizar(idx, bg_mode=mode)
        self.games = self.game_manager.games

        if mode == BG_MODE_VIDEO:
            self.bg_menu.set_status("Baixando vídeo de fundo...")
            threading.Thread(
                target=self._download_video_bg_worker,
                args=(idx,),
                daemon=True,
            ).start()
        else:
            self.bg_menu.close()
            self.transition_to_selected()

    def _download_video_bg_worker(self, index: int):
        try:
            game = self.game_manager.games[index]
            path = self.video_bg_service.baixar_trailer(game["name"])
            self._bg_download_result = (index, path)
        except Exception as exc:
            print(f"Erro download vídeo fundo: {exc}")
            self._bg_download_result = (index, None)

    def _process_bg_download(self):
        if self._bg_download_result is None:
            return
        index, path = self._bg_download_result
        self._bg_download_result = None
        if path:
            self.game_manager.atualizar(index, background_video=path)
            self.games = self.game_manager.games
        self.bg_menu.close()
        if self.selected == index:
            self.transition_to_selected()

    # ──────────────────────────────────────────────
    # AÇÕES DE JOGO
    # ──────────────────────────────────────────────

    def move_left(self):
        if self.bg_menu.open:
            return
        if self.selected > 0:
            self.selected      -= 1
            self.target_scroll  = self.selected
            self.sfx_move.play()
            self.transition_to_selected()
            self.dualsense_move_vibration("left")

    def move_right(self):
        if self.bg_menu.open:
            return
        if self.selected < len(self.games) - 1:
            self.selected      += 1
            self.target_scroll  = self.selected
            self.sfx_move.play()
            self.transition_to_selected()
            self.dualsense_move_vibration("right")

    def open_game(self):

        if not self.games:
            return

        self.sfx_select.play()
        threading.Thread(target=self.game_launch_rumble, daemon=True).start()

        self.launching_game = True
        self.launch_anim = 0.0
        self.launch_target_game = self.games[self.selected]

    def delete_game(self):
        if not self.games:
            return

        self.game_manager.remover(self.selected)
        self.games = self.game_manager.games
        self.sfx_delete.play()

        if not self.games:
            self.selected      = 0
            self.target_scroll = 0.0
            self.current_bg    = None
            self.bg_from       = None
            self.bg_to         = None
            self.title_block   = None
            self.title_to      = None
            self._clear_fade_layers()
            
            return

        self.selected      = min(self.selected, len(self.games) - 1)
        self.target_scroll = float(self.selected)
        self.transition_to_selected()

    def _invalidate_game_cache(self, name: str):
        self.card_cache.pop(name, None)
        self.selected_card_cache.pop(name, None)
        self._scaled_card_cache.clear()

    def _schedule_artwork_fetch(self, index: int):
        if index < 0 or index >= len(self.games):
            return
        if self._artwork_fetching:
            return

        game = self.games[index]
        if game.get("cover") and game.get("background"):
            return

        nome_busca = normalizar_nome_busca(game.get("name", ""))
        if not nome_busca:
            return

        self._artwork_fetching = True
        threading.Thread(
            target=self._fetch_artwork_worker,
            args=(index, nome_busca),
            daemon=True,
        ).start()

    def adicionar_jogo(self):
        pygame.display.iconify()

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        caminho = filedialog.askopenfilename(
            title="Selecione o jogo",
            filetypes=[("Executáveis", "*.exe")],
        )
        root.destroy()

        self._restore_display()

        # força foco da janela
        pygame.display.flip()

        try:
            

            hwnd = pygame.display.get_wm_info()["window"]

            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(hwnd)

        except Exception as e:
            print("Erro ao restaurar foco:", e)

        pygame.event.pump()
        pygame.event.clear()

        if not caminho:
            return

        caminho = os.path.normpath(os.path.abspath(caminho))
        nome_jogo = pegar_nome_jogo(caminho)

        jogo = {
            "name": nome_jogo,
            "path": caminho,
            "cover": None,
            "background": None,
            "background_video": None,
            "bg_mode": BG_MODE_IMAGE,
        }

        if not self.game_manager.adicionar(jogo):
            print("Jogo já está na biblioteca.")
            return

        self.games = self.game_manager.games
        self.selected = len(self.games) - 1
        self.current_scroll = float(self.selected)
        self.target_scroll = float(self.selected)
        self.ui_alpha = 255
        self.sfx_create.play()
        self.transition_to_selected(card_entrance=True)
        self._schedule_artwork_fetch(self.selected)

    def _fetch_artwork_worker(self, index: int, nome_busca: str):
        """Baixa capa e fundo no SteamGridDB sem bloquear a biblioteca."""
        payload = {"index": index}

        try:
            print(f"Buscando metadados SteamGridDB: {nome_busca}")
            metadata = self.sgdb.buscar_jogo(nome_busca)
            if not metadata:
                print("Metadados não encontrados.")
            else:
                game_id = metadata["id"]
                print(f"Jogo encontrado: {metadata.get('name')} (id={game_id})")
                payload["name"] = metadata.get("name", nome_busca)

                capa = self.sgdb.baixar_capa(game_id)
                fundo = self.sgdb.baixar_fundo(game_id)
                if capa:
                    payload["cover"] = capa
                    print(f"Capa salva: {capa}")
                if fundo:
                    payload["background"] = fundo
                    print(f"Fundo salvo: {fundo}")
        except Exception as e:
            print("Erro SteamGridDB:", e)

        with self._artwork_lock:
            self._artwork_result = payload

    def _process_artwork_update(self):
        with self._artwork_lock:
            result = self._artwork_result
            self._artwork_result = None

        if result is None:
            return

        self._artwork_fetching = False
        index = result.get("index", -1)
        if index < 0 or index >= len(self.games):
            return

        old_name = self.games[index]["name"]
        updates = {}
        if result.get("name"):
            updates["name"] = result["name"]
        if result.get("cover"):
            updates["cover"] = result["cover"]
        if result.get("background"):
            updates["background"] = result["background"]

        if not updates:
            print("Nenhuma arte recebida do SteamGridDB.")
            return

        self.game_manager.atualizar(index, **updates)
        self.games = self.game_manager.games
        self._invalidate_game_cache(old_name)
        new_name = updates.get("name")
        if new_name and new_name != old_name:
            self._invalidate_game_cache(new_name)

        if index == self.selected:
            self.transition_to_selected()
        elif updates.get("cover") or updates.get("background"):
            self._invalidate_game_cache(self.games[index]["name"])

    # ──────────────────────────────────────────────
    # EVENTOS
    # ──────────────────────────────────────────────

    def handle_events(self):
        try:
            pygame.event.pump()
            events = pygame.event.get()
        except pygame.error as exc:
            print(f"Erro pygame ao obter eventos: {exc}")
            self._schedule_full_reconnect()
            return
        except Exception as exc:
            print(f"Erro inesperado em eventos: {exc}")
            return

        for event in events:
            if event.type == pygame.QUIT:
                self.running = False

            elif event.type == pygame.JOYDEVICEADDED:
                self._on_joystick_added(event.device_index)

            elif event.type == pygame.JOYDEVICEREMOVED:
                self._on_joystick_removed(event.instance_id)

            elif event.type == pygame.KEYDOWN:
                self._handle_keydown(event.key)

            elif event.type == pygame.JOYBUTTONDOWN:
                self._handle_button(event.button)

    def _handle_keydown(self, key: int):
        if self.bg_menu.open:
            result = self.bg_menu.handle_key(key)
            if result == "close":
                return
            if result in (BG_MODE_IMAGE, BG_MODE_VIDEO):
                self._apply_bg_mode(result)
            return

        mapping = {
            pygame.K_ESCAPE: lambda: setattr(self, "running", False),
            pygame.K_LEFT:   self.move_left,
            pygame.K_RIGHT:  self.move_right,
            pygame.K_RETURN: self.open_game,
            pygame.K_DELETE: self.delete_game,
            pygame.K_a:      self.adicionar_jogo,
            pygame.K_m:      self.toggle_bg_menu,
        }
        action = mapping.get(key)
        if action:
            action()

    def _handle_button(self, button: int):
        if self.bg_menu.open:
            result = self.bg_menu.handle_button(button)
            if result == "close":
                return
            if result in (BG_MODE_IMAGE, BG_MODE_VIDEO):
                self._apply_bg_mode(result)
            return

        mapping = {
            0: self.open_game,
            1: lambda: setattr(self, "running", False),
            3: self.toggle_bg_menu,
            7: self.adicionar_jogo,
        }
        action = mapping.get(button)
        if action:
            action()

    def _poll_controller_axis(self):
        """Uma leitura por frame — evita processar centenas de JOYAXISMOTION."""
        if self.bg_menu.open:
            return
        if not self.joystick:
            return

        now = time.time()
        if now < self._axis_ignore_until:
            return
        if now - self.last_axis_move < AXIS_COOLDOWN:
            return

        try:
            axis = self.joystick.get_axis(0)
        except Exception:
            self._schedule_full_reconnect()
            return

        if axis < -AXIS_DEADZONE:
            self.move_left()
            self.last_axis_move = now
        elif axis > AXIS_DEADZONE:
            self.move_right()
            self.last_axis_move = now

    def _get_joy_status_surf(self) -> pygame.Surface:
        connected = self.joystick is not None
        if connected != self._joy_connected:
            self._joy_connected = connected
            text = "● Controle conectado" if connected else "○ Nenhum controle"
            self._joy_status_surf = self.small_font.render(text, True, TEXT_MUTED)
        return self._joy_status_surf

    # ──────────────────────────────────────────────
    # CACHE DE CARDS
    # ──────────────────────────────────────────────

    def get_cached_card(self, game: dict) -> pygame.Surface:
        key = game["name"]
        if key not in self.card_cache:
            surf = pygame.Surface((260, 380), pygame.SRCALPHA)
            draw_card(surf, game, 130, 190, False)
            surf.set_alpha(120)
            self.card_cache[key] = pygame.transform.scale(surf, (210, 310))
        return self.card_cache[key]

    def get_selected_card(self, game: dict) -> pygame.Surface:
        key = game["name"]
        if key not in self.selected_card_cache:
            surf = pygame.Surface((320, 460), pygame.SRCALPHA)
            draw_card(surf, game, 160, 230, True)
            self.selected_card_cache[key] = surf
        return self.selected_card_cache[key]

    # ──────────────────────────────────────────────
    # DRAW
    # ──────────────────────────────────────────────

    def _blit_scaled_center(
        self,
        target: pygame.Surface,
        surf: pygame.Surface,
        cx: int,
        cy: int,
        scale: float,
        alpha: int,
    ):
        w, h = surf.get_size()
        nw = max(1, int(w * scale))
        nh = max(1, int(h * scale))
        scaled = pygame.transform.scale(surf, (nw, nh))
        scaled.set_alpha(max(0, min(255, alpha)))
        target.blit(scaled, (cx - nw // 2, cy - nh // 2))

    def _draw_background(self, target: pygame.Surface):
        """Crossfade entre imagem, vídeo do jogo ou vídeo do menu."""
        blend = ease_in_out_cubic(self.bg_blend)

        if blend >= 1.0:
            self._blit_bg_for_kind(target, self._target_bg_kind)
            return

        k_to = self._target_bg_kind
        k_from = self._from_bg_kind

        if (
            k_to == BG_KIND_IMAGE
            and k_from == BG_KIND_IMAGE
            and self.bg_to
            and self.bg_from
        ):
            from_layer = self._fade_from_layer or self.bg_from
            to_layer = self._fade_to_layer or self.bg_to
            from_layer.set_alpha(int(255 * (1.0 - blend)))
            target.blit(from_layer, (0, 0))
            from_layer.set_alpha(255)
            to_layer.set_alpha(int(255 * blend))
            target.blit(to_layer, (0, 0))
            to_layer.set_alpha(255)
            return

      

        if self.bg_from and not (
            k_to == BG_KIND_IMAGE and k_from == BG_KIND_IMAGE and self.bg_to
        ):
            layer = self._fade_from_layer or self.bg_from
            layer.set_alpha(int(255 * (1.0 - blend)))
            target.blit(layer, (0, 0))
            layer.set_alpha(255)

    def draw_games(self, target: pygame.Surface, time_ms: int):
        if not self.games:
            return

        if not self.launching_game and self._scaled_card_cache:
            self._scaled_card_cache.clear()

        launch_fade = 1.0

        launch_p = self._launch_progress() if self.launching_game else 0.0
        launch_fade = max(0.0, 1.0 - ease_in_out_cubic(min(1.0, launch_p * 1.6)))

        center_x = WIDTH // 2
        start_x  = center_x - (self.current_scroll * CARD_SPACING)
        glow_phase = time_ms * 0.004

        for i, game in enumerate(self.games):
            x = start_x + (i * CARD_SPACING)

            if self.launching_game and i != self.selected:
                side = 1 if i > self.selected else -1
                x += int(lerp(0, 200, ease_out_cubic(launch_p)) * side)

            if x < -220 or x > WIDTH + 220:
                continue

            y = HEIGHT // 2 - 40

            if i == self.selected:
                card = self.get_selected_card(game)
                entering = (
                    self._card_entrance_name == game["name"]
                    and self._card_entrance_t < 1.0
                )
                if entering:
                    t = ease_out_cubic(self._card_entrance_t)
                    scale = lerp(0.72, 1.0, t)
                    alpha = int(lerp(0, 255, t))
                    self._blit_scaled_center(target, card, x, y, scale, alpha)
                    if t > 0.35:
                        draw_selection_glow(target, x, y, glow_phase)
                else:
                    if self.launching_game:
                        scale, alpha, lift = self._launch_card_transform(launch_p)
                        y += lift
                    else:
                        scale, alpha = 1.0, 255

                    w = max(1, int(card.get_width() * scale))
                    h = max(1, int(card.get_height() * scale))
                    cache_key = (game["name"], w, h, alpha, self.launching_game)
                    scaled = self._scaled_card_cache.get(cache_key)
                    if scaled is None:
                        scaled = pygame.transform.scale(card, (w, h))
                        scaled.set_alpha(alpha)
                        self._scaled_card_cache[cache_key] = scaled
                    target.blit(scaled, (x - w // 2, y - h // 2))

                    if self.launching_game:
                        draw_selection_glow(target, x, y, glow_phase + launch_p * 6.0)
                    else:
                        draw_selection_glow(target, x, y, glow_phase)
            else:
                card = self.get_cached_card(game)
                pos = (x - 105, y - 155)
                if launch_fade < 1.0:
                    faded = card.copy()
                    faded.set_alpha(int(120 * launch_fade))
                    target.blit(faded, pos)
                else:
                    target.blit(card, pos)
    
    
    def _get_launch_glow(self, radius: int) -> pygame.Surface:
        key = radius // 8 * 8
        cached = self._launch_glow_cache.get(key)
        if cached is not None:
            return cached

        glow = pygame.Surface((key * 2, key * 2), pygame.SRCALPHA)
        for i in range(8):
            alpha = max(0, 28 - i * 3)
            pygame.draw.circle(
                glow,
                (*ACCENT[:3], alpha),
                (key, key),
                max(4, key - i * (key // 9)),
            )
        pygame.draw.circle(glow, (220, 245, 255, 36), (key, key), int(key * 0.55))
        self._launch_glow_cache[key] = glow
        return glow

    def _draw_launch_fx(self, target: pygame.Surface, x: int, y: int, p: float, time_ms: int):
        """Anéis expansivos, flash e texto ao abrir o jogo."""
        if p <= 0:
            return

        pulse = (math.sin(time_ms * 0.012) + 1) * 0.5
        base_r = int(lerp(90, 340, ease_out_cubic(p)) + pulse * 12)
        glow = self._get_launch_glow(min(380, base_r))
        scaled = pygame.transform.smoothscale(glow, (base_r * 2, base_r * 2))
        scaled.set_alpha(int(lerp(40, 200, 1.0 - p) * min(1.0, p * 2.5)))
        target.blit(scaled, scaled.get_rect(center=(x, y)))

        for ring in range(3):
            ring_p = max(0.0, min(1.0, p * 1.15 - ring * 0.18))
            if ring_p <= 0:
                continue
            rr = int(lerp(60, 420, ease_out_cubic(ring_p)))
            ring_alpha = int(lerp(90, 0, ring_p))
            pygame.draw.circle(
                target,
                (*ACCENT[:3], ring_alpha),
                (x, y),
                rr,
                max(1, 3 - ring),
            )

        if p > 0.42:
            flash_t = (p - 0.42) / 0.58
            peak = 1.0 - abs(flash_t * 2 - 1.0)
            flash_alpha = int(lerp(0, 150, peak) * (1.0 - flash_t * 0.85))
            if flash_alpha > 0:
                flash = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                flash.fill((*ACCENT[:3], flash_alpha))
                target.blit(flash, (0, 0))

        if p > 0.28:
            label_a = int(255 * ease_out_cubic(min(1.0, (p - 0.28) / 0.35)) * (1.0 - max(0, (p - 0.78) / 0.22)))
            if label_a > 0:
                label = self.title_font.render("INICIANDO", True, TEXT_PRIMARY)
                label.set_alpha(label_a)
                target.blit(label, (x - label.get_width() // 2, y + 200))


    def _draw_title_block(self, target: pygame.Surface):
        if not self.games or not self.title_to:
            return

        y = HEIGHT - 36
        blend = ease_in_out_cubic(self.title_blend)

        if self.title_from and blend < 1.0:
            a_from = int(255 * (1.0 - blend))
            a_to = int(255 * blend)
            if a_from > 0:
                tx = WIDTH // 2 - self.title_from.get_width() // 2
                ty = y - self.title_from.get_height()
                self.title_from.set_alpha(a_from)
                target.blit(self.title_from, (tx, ty))
                self.title_from.set_alpha(255)
            if a_to > 0:
                tx = WIDTH // 2 - self.title_to.get_width() // 2
                ty = y - self.title_to.get_height()
                self.title_to.set_alpha(a_to)
                target.blit(self.title_to, (tx, ty))
                self.title_to.set_alpha(255)
        else:
            surf = self.title_to or self.title_block
            if surf:
                tx = WIDTH // 2 - surf.get_width() // 2
                target.blit(surf, (tx, y - surf.get_height()))

    def _draw_loading_indicator(self, target: pygame.Surface, t: int):
        """Spinner + texto 'Buscando metadados...' no canto inferior."""
        text = "Buscando metadados..."
        surf = self.small_font.render(text, True, (200, 200, 200))

        # Fundo semitransparente atrás do texto
        pad = 10
        bg = pygame.Surface(
            (surf.get_width() + pad * 2 + 28, surf.get_height() + pad * 2),
            pygame.SRCALPHA,
        )
        bg.fill((0, 0, 0, 160))
        bx = WIDTH // 2 - bg.get_width() // 2
        by = HEIGHT - bg.get_height() - 14
        target.blit(bg, (bx, by))

        # Spinner (arco girando)
        cx = bx + pad + 10
        cy = by + bg.get_height() // 2
        angle = (t / 600) * 360
        for i in range(8):
            a = angle + i * 45
            rad = math.radians(a)
            alpha = int(60 + 195 * (i / 8))
            px = int(cx + math.cos(rad) * 7)
            py = int(cy + math.sin(rad) * 7)
            pygame.draw.circle(target, (100, 180, 255, alpha), (px, py), 2)

        target.blit(surf, (bx + pad + 22, by + pad))

    def draw(self):
        t = pygame.time.get_ticks()
        self.ambient.update()

        self.scene.fill((0, 0, 0))
        self._draw_background(self.scene)
        self.scene.blit(self.overlay, (0, 0))
        self.scene.blit(self.gradiente_top, (0, 0))
        self.scene.blit(self.gradiente_bottom, (0, HEIGHT - 220))
        self.ambient.draw(self.scene, t)

        if self.launching_game:
            lp = self._launch_progress()
            cx, cy = WIDTH // 2, HEIGHT // 2 - 40
            self._draw_launch_fx(self.scene, cx, cy, lp, t)

        if self.ui_alpha > 0:
            self._cards_layer.fill((0, 0, 0, 0))
            self.draw_games(self._cards_layer, t)
            self._cards_layer.set_alpha(self.ui_alpha)
            self.scene.blit(self._cards_layer, (0, 0))

        self.scene.blit(self.logo, (LOGO_MARGIN_X, LOGO_MARGIN_Y))

        if self.ui_alpha > 0:
            self._title_layer.fill((0, 0, 0, 0))
            self._draw_title_block(self._title_layer)
            self._title_layer.set_alpha(self.ui_alpha)
            self.scene.blit(self._title_layer, (0, 0))

        panel_x = WIDTH - self.controls_panel.get_width() - 48
        panel_y = HEIGHT - self.controls_panel.get_height() - 52
        if self.ui_alpha > 0:
            if self.ui_alpha >= 255:
                self.scene.blit(self.controls_panel, (panel_x, panel_y))
            else:
                if self._controls_alpha != self.ui_alpha:
                    self._controls_alpha = self.ui_alpha
                    self._controls_faded = self.controls_panel.copy()
                    self._controls_faded.set_alpha(self.ui_alpha)
                self.scene.blit(self._controls_faded, (panel_x, panel_y))

        self.scene.blit(self._get_joy_status_surf(), (56, HEIGHT - 44))

        if self.boot_alpha > 0:
            self._boot_overlay.set_alpha(self.boot_alpha)
            self.scene.blit(self._boot_overlay, (0, 0))
            self.boot_alpha = max(0, self.boot_alpha - BOOT_FADE_STEP)

        if self.games and self.bg_menu.open:
            game = self.games[self.selected]
            self.bg_menu.draw(
                self.scene,
                game["name"],
                game.get("bg_mode", BG_MODE_IMAGE),
            )

        self.post.apply(self.scene, self.screen, t, frame_skip_grain=True)

        if self._artwork_fetching:
            self._draw_loading_indicator(self.screen, t)

        pygame.display.update()

    # ──────────────────────────────────────────────
    # LOOP PRINCIPAL
    # ──────────────────────────────────────────────

    def run(self):
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            self._process_pending_reconnect()
            self.handle_events()
            self._poll_controller_axis()
            self._update_transitions(dt)
            self.update_launch_animation(dt)
            self._process_bg_download()
            self._process_artwork_update()

            # Scroll suavizado
            delta = self.target_scroll - self.current_scroll
            if abs(delta) < SCROLL_EPSILON:
                self.current_scroll = self.target_scroll
            else:
                self.current_scroll += delta * SCROLL_SPEED

            self.draw()

        if self.game_bg_video is not None:
            self.game_bg_video.release()
        if getattr(self, "menu_video", None) is not None:
            self.menu_video.release()
        pygame.quit()

