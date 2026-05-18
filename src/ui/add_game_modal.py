import tkinter as tk

from tkinter import filedialog


class AddGameModal:

    def __init__(self, launcher):

        self.launcher = launcher

        self.active = False

    def open(self):

        self.active = True

        root = tk.Tk()

        root.withdraw()

        exe_path = filedialog.askopenfilename(
            title="Selecione o jogo",
            filetypes=[
                ("Executável", "*.exe")
            ]
        )

        root.destroy()

        if not exe_path:

            self.active = False

            return

        game_name = exe_path.split("/")[-1]
        game_name = game_name.replace(".exe", "")

        game_data = {
            "name": game_name,
            "path": exe_path,
            "cover": "",
            "background": ""
        }

        self.launcher.game_manager.add_game(
            game_data
        )

        self.active = False

    def handle_event(self, event):
        pass

    def draw(self, screen):
        pass