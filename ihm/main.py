from textual.app import App, ComposeResult
from textual.containers import Vertical, Center, Middle
from textual.widgets import Button, Footer, Header, Input, Static, OptionList
from Log import log
from screens.SelectionAppareil import SelectionAppareil
from screens.SelectionMode import SelectionMode
from screens.Accueil import Accueil
from services.MeshcoreManager import meshcore_manager


class Meshy(App):
    MODES = {"SelectionAppareil": SelectionAppareil,
             "SelectionMode": SelectionMode,
             "Accueil": Accueil}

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

if __name__ == "__main__":
    app = Meshy()
    app.run()
    result = app.selected == 1
    if result:
        # on lance le flasher
        print("flasher")