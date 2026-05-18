"""Baixa trailer do jogo (YouTube) para fundo em vídeo."""

import os
import re
from yt_dlp import YoutubeDL


def _safe_filename(name: str) -> str:
    clean = re.sub(r"[^\w\s\-]", "", name, flags=re.UNICODE).strip()
    clean = re.sub(r"\s+", "_", clean)
    return (clean[:80] or "jogo")


class VideoBgService:

    def __init__(self):
        self.cache_dir = "cache/videos"
        os.makedirs(self.cache_dir, exist_ok=True)

    def baixar_trailer(self, game_name: str) -> str | None:
        filename = f"{_safe_filename(game_name)}.mp4"
        output = os.path.join(self.cache_dir, filename)

        if os.path.exists(output) and os.path.getsize(output) > 0:
            print("Vídeo de fundo em cache:", output)
            return output

        query = f"ytsearch1:{game_name} trailer oficial"
        print("Buscando vídeo de fundo:", query)

        ydl_opts = {
            "format": "best[height<=1080][ext=mp4]/best[height<=1080]/best",
            "quiet": True,
            "noplaylist": True,
            "default_search": "ytsearch",
            "outtmpl": output.replace(".mp4", ".%(ext)s"),
            "merge_output_format": "mp4",
        }

        try:
            with YoutubeDL(ydl_opts) as ydl:
                ydl.download([query])

            if os.path.exists(output):
                return output

            for f in os.listdir(self.cache_dir):
                if f.startswith(_safe_filename(game_name)) and f.endswith((".mp4", ".webm", ".mkv")):
                    path = os.path.join(self.cache_dir, f)
                    if f != filename:
                        try:
                            os.replace(path, output)
                        except OSError:
                            return path
                    return output

            print("Falha ao baixar vídeo de fundo")
            return None

        except Exception as exc:
            print("ERRO VIDEO BG SERVICE:", exc)
            return None
