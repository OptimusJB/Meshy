from textual.widgets import ListView, ListItem
from textual.worker import Worker
from Log import log
from services.MeshcoreManager import meshcore_manager
from screens.ConfirmDialog import ConfirmDialog


class CompagnonsView(ListView):
    BINDINGS = [
        ("delete", "supprimer", "Supprimer")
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

    def trier(self, recherche:str):
        if self.disabled or recherche == "":
            return
        self.disabled = True
        self.index = None
        i = 0
        for index_element in range(len(self.liste_cles)):
            element = self.children[index_element]
            if recherche.lower() in element.adv_name.lower():
                # on le met au dessus
                self.move_child(element, before=i)
                self.liste_cles.insert(i, self.liste_cles.pop(index_element))
                i+=1

        self.index = 0 if self.children else None
        self.disabled = False

    async def supprimer_element(self, index):
        # fonction qui supprime l'élément et sa public_key associée
        self.liste_cles.remove(self.children[index].public_key)
        await self.pop(index)

    async def on_worker_state_changed(self, event: Worker.StateChanged):
        tache = event.worker
        if tache.name == "supprimer_contact":
            if event.state == event.state.SUCCESS:
                await self.supprimer_element(self.index)

            elif event.state == event.state.ERROR:
                self.app.notify("Échec de la suppression du contact", title="Meshcore", severity="error", timeout=3)

            if event.state in [event.state.SUCCESS, event.state.ERROR]:
                self.disabled = False

    async def fin_push_screen(self, result):
        if not result:
            self.disabled = False
            return

        if self.id == "liste_contacts":
            # Il s'agit de la liste de contacts (et non de découvertes)
            # on récupère la clé publique de l'élément sélectionné
            public_key = self.highlighted_child.public_key

            async def suppression():
                return await meshcore_manager.supprimer_contact(public_key)

            # on lance la suppression
            self.run_worker(work=suppression, name="supprimer_contact", group="supprimer_contact", exit_on_error=False, exclusive=True)

        elif self.id == "liste_pending":
            # Il s'agit de la liste des pending
            await self.supprimer_element(self.index)
            self.disabled = False

    async def action_supprimer(self):
        if self.disabled:
            return
        self.disabled = True

        self.app.push_screen(ConfirmDialog(f"Supprimer {self.highlighted_child.adv_name} ?"), self.fin_push_screen)
