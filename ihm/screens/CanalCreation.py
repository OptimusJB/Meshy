from pyexpat import ErrorString

from textual.screen import ModalScreen
import textual.widgets as widgets
import textual.containers as containers
import secrets

from textual.worker import Worker

from Log import log
from services.MeshcoreManager import meshcore_manager


class CanalCreation(ModalScreen):
    def __init__(self):
        super().__init__()

    BINDINGS = [
        ("escape", "on_escape", "Retour"),
        ("down", "focus_next", "Suivant"),
        ("up", "focus_previous", "Précédent")
    ]

    def action_focus_next(self) -> None:
        self.screen.focus_next()

    def action_focus_previous(self) -> None:
        self.screen.focus_previous()

    def compose(self):
        yield widgets.Header()
        with containers.CenterMiddle() as centre:
            centre.styles.width = "100%"
            centre.styles.height = "100%"
            #yield widgets.Static("Nouveau Canal")
            with widgets.TabbedContent(id="tabbed_canal"):
                with widgets.TabPane("Créer canal privé", id="creer_prive"):
                    yield widgets.Input(placeholder="Nom du canal")
                with widgets.TabPane("Rejoindre canal privé", id="rejoindre_prive"):
                    yield widgets.Input(placeholder="Nom du canal")
                    yield widgets.Input(placeholder="Clé secrète (hex)")
                with widgets.TabPane("Rejoindre canal Hashtag", id="rejoindre_hashtag"):
                    yield widgets.Input("#", placeholder="Nom du canal")

            yield widgets.Button("Créer", id="bouton_creer_canal")
            yield widgets.Footer()

    def action_on_escape(self):
        if not self.query_one("#bouton_creer_canal").disabled:
            self.dismiss(None)

    def on_worker_state_changed(self, event:Worker.StateChanged):
        tache = event.worker
        if tache.name == "creer_canal":
            if event.state == event.state.SUCCESS:
                self.dismiss(tache.result)
            elif event.state == event.state.ERROR:
                if type(tache.error) == MemoryError:
                    self.app.notify("Vous avez atteint le nombre maximal de canaux", title="Meshcore", severity="error", timeout=3)
                elif type(tache.error) == ValueError:
                    log.log("Erreur creer_canal : les infos du nouveau canal n'ont pas pu être récupérés (ou alors il s'agit d'autre chose qui a déclenché le ValueError)")
                    self.dismiss("charger_canaux")
                else:
                    if str(tache.error) == "Doublon":
                        self.app.notify("Un canal avec cette clé secrète existe déjà", title="Meshcore", severity="error", timeout=3)
                    else:
                        log.log(f"Erreur : {tache.error}")
                        self.app.notify("Une erreur est survenue lors de la création", title="Meshcore", severity="error", timeout=3)

            if event.state in [event.state.SUCCESS, event.state.ERROR]:
                self.query_one("#bouton_creer_canal").disabled = False

    def on_button_pressed(self, event: widgets.Button.Pressed) -> None:
        if event.button.id == "bouton_creer_canal":
            if event.button.disabled:
                return
            event.button.disabled = True

            # on détermine quel type de canal a été choisi
            tabbed_canal = self.query_one("#tabbed_canal")
            type_choisi = tabbed_canal.active

            nom = ""
            cle = ""

            if type_choisi == "creer_prive":
                nom = self.query_one("#creer_prive").children[0].value
                if nom == "":
                    self.app.notify("Le nom ne doit pas être vide", title="Meshcore", severity="error", timeout=3)
                    event.button.disabled = False
                    return

                if nom[0] == "#":
                    self.app.notify("Le nom ne doit pas commencer par un #", title="Meshcore", severity="error", timeout=3)
                    event.button.disabled = False
                    return

                cle = secrets.token_bytes(16)
                cle_hex = cle.hex()

            elif type_choisi == "rejoindre_prive":
                nom = self.query_one("#rejoindre_prive").children[0].value
                cle_hex = self.query_one("#rejoindre_prive").children[1].value

                try:
                    cle = bytes.fromhex(cle_hex)
                except:
                    self.app.notify("Un problème est survenu lors du traitement de la clé", title="Meshcore", severity="error", timeout=3)
                    event.button.disabled = False
                    return

                if nom == "":
                    self.app.notify("Le nom ne doit pas être vide", title="Meshcore", severity="error", timeout=3)
                    event.button.disabled = False
                    return

                if nom[0] == "#":
                    self.app.notify("Le nom ne doit pas commencer par un #", title="Meshcore", severity="error", timeout=3)
                    event.button.disabled = False
                    return

                if len(cle) != 16:
                    self.app.notify("La clé doit faire 16 octets", title="Meshcore", severity="error", timeout=3)
                    event.button.disabled = False
                    return

            elif type_choisi == "rejoindre_hashtag":
                nom = self.query_one("#rejoindre_hashtag").children[0].value
                cle = None

                if len(nom) < 2:
                    self.app.notify("Le nom doit être composé d'au moins 2 caractères", title="Meshcore", severity="error", timeout=3)
                    event.button.disabled = False
                    return

                if nom[0] != "#":
                    self.app.notify("Le nom doit commencer par un #", title="Meshcore", severity="error", timeout=3)
                    event.button.disabled = False
                    return

                for lettre in nom[1:]:
                    if not lettre in "abcdefghijklmnopqrstuvwxyz0123456789-":
                        self.app.notify("Seulement a-z, 0-9 et les traits d'unions sont autorisés.", title="Meshcore", severity="error", timeout=3)
                        event.button.disabled = False
                        return
            else:
                log.log("CanalCreation : type choisi invalide")
                return

            # on lance le worker
            async def commande():
                return await meshcore_manager.creer_canal(nom, cle)

            self.run_worker(work=commande, name="creer_canal", group="creer_canal", exit_on_error=False, exclusive=True)