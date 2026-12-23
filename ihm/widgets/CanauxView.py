from textual.widgets import ListView, ListItem
from textual.worker import Worker
from Log import log
from services.MeshcoreManager import meshcore_manager
from screens.ConfirmDialog import ConfirmDialog


class CanauxView(ListView):
    BINDINGS = [
        ("delete", "supprimer", "Supprimer"),
        ("p", "toggle_secret", "Afficher la clé"),
    ]

    def __init__(
        self,
        *children: ListItem,
        initial_index: int | None = 0,
        name: str | None = None,
        id: str | None = None,
        classes: str | None = None,
        disabled: bool = False,
    ):
        super().__init__(*children, initial_index=initial_index, name=name, id=id, classes=classes, disabled=disabled)
        self.liste_cles = []

    def trier(self, recherche: str):
        if self.disabled or recherche == "":
            return
        self.disabled = True
        self.index = None
        i = 0
        for index_element in range(len(self.liste_cles)):
            element = self.children[index_element]
            if recherche.lower() in element.channel_name.lower():
                # on le met au dessus
                self.move_child(element, before=i)
                self.liste_cles.insert(i, self.liste_cles.pop(index_element))
                i += 1

        self.index = 0 if self.children else None
        self.disabled = False

    async def supprimer_element(self, index):
        # fonction qui supprime l'élément et sa public_key associée
        self.liste_cles.remove(self.children[index].channel_secret)
        await self.pop(index)

    async def on_worker_state_changed(self, event: Worker.StateChanged):
        tache = event.worker
        if tache.name == "supprimer_canal":
            if event.state == event.state.SUCCESS:
                await self.supprimer_element(self.index)

            elif event.state == event.state.ERROR:
                if type(tache.error) == ValueError:
                    self.app.notify("Vous ne pouvez pas supprimer ce canal", title="Meshcore", severity="error", timeout=3)
                else:
                    self.app.notify("Échec de la suppression du canal", title="Meshcore", severity="error", timeout=3)

            if event.state in [event.state.SUCCESS, event.state.ERROR]:
                self.disabled = False

    async def fin_push_screen(self, result):
        if not result:
            self.disabled = False
            return

        # Il s'agit de la liste de contacts (et non de découvertes)
        # on récupère l'index du canal sélectionné
        index_canal = self.highlighted_child.channel_idx

        async def suppression():
            return await meshcore_manager.supprimer_canal(index_canal)

        # on lance la suppression
        self.run_worker(work=suppression, name="supprimer_canal", group="supprimer_canal", exit_on_error=False, exclusive=True)

    def action_toggle_secret(self):
        item = self.highlighted_child
        if item is None or len(item.children) < 2:
            return

        secret = item.children[1]
        secret.display = not secret.display

    async def action_supprimer(self):
        if self.disabled:
            return
        self.disabled = True

        self.app.push_screen(ConfirmDialog(f"Supprimer {self.highlighted_child.channel_name} ?"), self.fin_push_screen)
