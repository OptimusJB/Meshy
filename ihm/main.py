from textual.app import App, ComposeResult
from textual.containers import Vertical, Center, Middle
from textual.widgets import Button, Footer, Header, Input, Static, OptionList
from Log import log
from screens.SelectionAppareil import SelectionAppareil
from screens.SelectionMode import SelectionMode
from screens.Accueil import Accueil

class Meshy(App):
    MODES = {"SelectionAppareil": SelectionAppareil,
             "SelectionMode": SelectionMode,
             "Accueil": Accueil}

    DEFAULT_MODE = "SelectionMode"

    def __init__(self):
        super().__init__()
        self.selected = 0

if __name__ == "__main__":
    app = Meshy()
    app.run()
    result = app.selected == 1
    if result:
        # on lance le flasher
        print("flasher")