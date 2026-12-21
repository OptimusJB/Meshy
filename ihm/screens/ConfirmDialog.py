from textual.screen import ModalScreen
import textual.widgets as widgets
import textual.containers as containers


class ConfirmDialog(ModalScreen[bool]):
    def __init__(self, texte):
        super().__init__()
        self.texte = texte

    BINDINGS = [
        ("right", "focus_next", "Suivant"),
        ("left", "focus_previous", "Précédent")
    ]

    def compose(self):
        with containers.CenterMiddle() as centre:
            centre.styles.width = "100%"
            centre.styles.height = "100%"
            yield widgets.Label(self.texte)
            with containers.Horizontal():
                yield widgets.Button("Oui", id="oui")
                yield widgets.Button("Non", id="non")

    def on_mount(self):
        for element in self.query("Label, Button, Horizontal"):
            element.styles.width = "auto"
            element.styles.height = "auto"
        self.styles.background = "transparent"
        self.query_one("#oui", widgets.Button).focus()

    def action_focus_next(self) -> None:
        self.focus_next(widgets.Button)

    def action_focus_previous(self) -> None:
        self.focus_previous(widgets.Button)

    def on_button_pressed(self, event: widgets.Button.Pressed) -> None:
        if event.button.id == "oui":
            self.dismiss(True)
        else:
            self.dismiss(False)