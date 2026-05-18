import json
import os


class GameManager:

    def __init__(self):

        self.save_path = "data/games.json"

        self.games = []

        self.load_games()

    def ensure_dirs(self):

        os.makedirs("data", exist_ok=True)
        os.makedirs("assets/covers", exist_ok=True)
        os.makedirs("assets/backgrounds", exist_ok=True)
        os.makedirs("assets/cache", exist_ok=True)
        os.makedirs("cache/videos", exist_ok=True)

    def load_games(self):

        self.ensure_dirs()

        if not os.path.exists(self.save_path):

            with open(self.save_path, "w", encoding="utf-8") as f:
                json.dump([], f)

        try:

            with open(self.save_path, "r", encoding="utf-8") as f:
                self.games = json.load(f)

        except:
            self.games = []

    def save_games(self):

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
        self.games[index].update(campos)
        self.save_games()