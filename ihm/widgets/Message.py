import textual.widgets as widgets
import textual.containers as containers
import textual.app as app
from textual.widget import Widget
from textual.worker import Worker
from textual.reactive import reactive

from Log import log
import asyncio

class Message(Widget):  # ATTENTION à ne pas confondre avec textual.message.Message
    def __init__(self, message="", auteur="", id:str | None = None):
        super().__init__(id=id)
        self.message = message
        self.auteur = auteur

        self.composed = False

        self.color = "dodgerblue"

    sending = reactive(False, init=False)

    def on_worker_state_changed(self, event: Worker.StateChanged):
        tache = event.worker
        if tache.name == "wait_sending":
            if event.state == event.state.ERROR:
                log.log("erreur wait_sending : n'est pas censé arriver")
            elif event.state == event.state.SUCCESS:
                # on regarde le sending
                if self.sending:
                    # on suppose que le message s'est perdu
                    self.query_one("#sending").content = "[bold]Échec ![/bold]"

    async def wait(self):
        await asyncio.sleep(20)
        return self.sending

    def auto_start_wait(self):
        if self.sending:
            self.run_worker(work=self.wait, name="wait_sending", group="wait_sending", exit_on_error=False, exclusive=True)

    def compose(self):
        self.styles.height = "auto"
        yield widgets.Static(f"[bold]{self.auteur}[/bold]", classes="auteur")
        message = widgets.Static(self.message, classes="message")
        message.styles.max_width = "60%"
        message.styles.width = "auto"
        message.styles.border = "heavy", self.color

        yield message

        yield widgets.Static("[bold]Envoi...[/bold]", id="sending")

        yield widgets.Static()  # espacement

        self.composed = True

    def watch_sending(self, value:bool):
        if not self.composed:
            return
        self.query_one("#sending").display = value
        if value:
            self.auto_start_wait()

    def on_mount(self):
        if self.sending:
            self.auto_start_wait()
        else:
            self.query_one("#sending").display = False