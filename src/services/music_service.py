import os
from yt_dlp import YoutubeDL


class MusicService:

    def __init__(self):

        self.cache_dir = "cache/music"

        os.makedirs(
            self.cache_dir,
            exist_ok=True
        )

    def baixar_preview(self, game_name):

        try:

            filename = f"{game_name}.mp3"

            output = os.path.join(
                self.cache_dir,
                filename
            )

            # cache
            if os.path.exists(output):

                print("Música em cache")

                return output

            query = f"ytsearch1:{game_name} soundtrack"

            print("Buscando:", query)

            ydl_opts = {

                "format": "bestaudio/best",

                "quiet": False,

                "noplaylist": True,

                "default_search": "ytsearch",

                "outtmpl": output.replace(
                    ".mp3",
                    ".%(ext)s"
                ),

                "postprocessors": [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }],
            }

            with YoutubeDL(ydl_opts) as ydl:

                ydl.download([query])

            if os.path.exists(output):

                print("Música baixada:", output)

                return output

            print("Falha ao criar mp3")

            return None

        except Exception as e:

            print("ERRO MUSIC SERVICE:", e)

            return None