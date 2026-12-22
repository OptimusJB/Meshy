from textual.app import App
from screens.SelectionAppareil import SelectionAppareil
from screens.SelectionMode import SelectionMode
from screens.Accueil import Accueil
from services.MeshcoreManager import meshcore_manager
from services.DataBase import database
from screens.MessagesView import MessagesView


class Meshy(App):
    MODES = {"SelectionAppareil": SelectionAppareil,
             "SelectionMode": SelectionMode,
             "Accueil": Accueil}

    SCREENS = {
        "MessagesView": MessagesView,
    }

    DEFAULT_MODE = "SelectionMode"

    BINDINGS = [
        ("down", "focus_next", "Suivant"),
        ("up", "focus_previous", "Précédent")
    ]

    def action_focus_next(self) -> None:
        self.screen.focus_next()

    def action_focus_previous(self) -> None:
        self.screen.focus_previous()

    def __init__(self):
        super().__init__()
        meshcore_manager.textual_app = self
        self.selected = 0

    async def on_unmount(self):
        await meshcore_manager.se_deconnecter()
        database.close_db()

if __name__ == "__main__":
    # on vérifie d'abord que la database s'est lancée
    if not database.db_opened:
        print("Erreur : La database ne s'est pas ouverte correctement")
    else:
        app = Meshy()
        app.run()
        result = app.selected == 1
        if result:
            # on lance le flasher
            database.close_db()
            print("flasher")