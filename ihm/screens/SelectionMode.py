from textual.screen import Screen
import textual.widgets as widgets
import textual.containers as containers
import textual.app as app

class SelectionMode(Screen):
    def __init__(self):
        super().__init__()

    def compose(self) -> app.ComposeResult:
        yield widgets.Header()
        with containers.Middle():
            with containers.Center():
                options = widgets.OptionList("Se connecter à un compagnon", "Flasher un compagnon")
                options.styles.text_align = "center"
                options.styles.width = "auto"

                yield options
        yield widgets.Footer()

    def on_option_list_option_selected(self, event: widgets.OptionList.OptionSelected) -> None:
        event.option_list.disabled = True
        index_selection = event.option_index
        if index_selection == 1:
            # flasher sélectionné
            self.app.selected = 1
            self.app.exit()
        else:
            # on lance le screen de sélection d'appareils
            self.app.switch_mode("SelectionAppareil")