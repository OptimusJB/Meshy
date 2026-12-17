from textual.app import App, ComposeResult
from textual.containers import Vertical, Center, Middle
from textual.widgets import Button, Footer, Header, Input, Static, OptionList
from Log import log
from Screens.SelectionAppareil import SelectionAppareil

class Meshy(App):
    def __init__(self):
        super().__init__()
        self.selected = 0

    def compose(self) -> ComposeResult:
        yield Header()
        with Middle():
            with Center():
                options = OptionList("Se connecter à un compagnon", "Flasher un compagnon")
                options.styles.text_align = "center"
                options.styles.width = "auto"

                yield options
        yield Footer()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        event.option_list.disabled = True
        index_selection = event.option_index
        if index_selection == 1:
            # flasher sélectionné
            self.selected = 1
            self.exit()
        else:
            # on lance le screen de sélection d'appareils
            self.push_screen(SelectionAppareil())



if __name__ == "__main__":
    app = Meshy()
    app.run()
    result = app.selected == 1
    if result:
        # on lance le flasher
        print("flasher")