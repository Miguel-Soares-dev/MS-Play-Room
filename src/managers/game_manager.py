import json
import os

from src.utils.app_paths import (
    canonical_background_path,
    canonical_cover_path,
    ensure_app_dirs,
    get_games_json,
    migrate_games_json_if_needed,
    migrate_user_data_from_localappdata,
    resolve_background_path,
    resolve_cover_path,
)


class GameManager:

    def __init__(self):

        ensure_app_dirs()
        migrate_user_data_from_localappdata()
        self.save_path = get_games_json()
        migrate_games_json_if_needed(self.save_path)

        self.games = []

        self.load_games()

    def ensure_dirs(self):

        ensure_app_dirs()
        os.makedirs("cache/videos", exist_ok=True)

    def _normalize_media_fields(self, game: dict) -> bool:
        changed = False

        for key, canonical in (
            ("cover", canonical_cover_path),
            ("background", canonical_background_path),
        ):
            stored = game.get(key)
            if not stored:
                continue

            resolved = resolve_cover_path(stored) if key == "cover" else resolve_background_path(stored)
            canonical_value = canonical(resolved or stored)
            if canonical_value and canonical_value != stored:
                game[key] = canonical_value
                changed = True

        return changed

    def _migrate_media_paths(self) -> None:
        changed = False

        for game in self.games:
            if self._normalize_media_fields(game):
                changed = True

        if changed:
            self.save_games()

    def load_games(self):

        self.ensure_dirs()

        if not os.path.exists(self.save_path):

            with open(self.save_path, "w", encoding="utf-8") as f:
                json.dump([], f)

        try:

            with open(self.save_path, "r", encoding="utf-8") as f:
                self.games = json.load(f)

        except Exception:
            self.games = []

        self._migrate_media_paths()

    def save_games(self):

        for game in self.games:
            self._normalize_media_fields(game)

        with open(self.save_path, "w", encoding="utf-8") as f:

            json.dump(
                self.games,
                f,
                indent=4,
                ensure_ascii=False
            )

    @staticmethod
    def _norm_path(path: str | None) -> str:
        if not path:
            return ""
        return os.path.normcase(os.path.normpath(os.path.abspath(path)))

    def adicionar(self, jogo) -> bool:
        path = self._norm_path(jogo.get("path"))
        if not path:
            return False

        jogo["path"] = path
        self._normalize_media_fields(jogo)

        for game in self.games:
            if self._norm_path(game.get("path")) == path:
                return False

        self.games.append(jogo)
        self.save_games()
        return True

    def remover(self, index):

        if index < 0 or index >= len(self.games):
            return

        self.games.pop(index)

        self.save_games()

    def atualizar(self, index: int, **campos):
        if index < 0 or index >= len(self.games):
            return

        if "cover" in campos:
            campos["cover"] = canonical_cover_path(campos["cover"])
        if "background" in campos:
            campos["background"] = canonical_background_path(campos["background"])

        self.games[index].update(campos)
        self.save_games()
