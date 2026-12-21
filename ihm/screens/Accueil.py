from textual.screen import Screen
import textual.widgets as widgets
import textual.containers as containers
import textual.app as app
from textual.worker import Worker
from widgets.CompagnonsView import CompagnonsView
from Log import log
from services.MeshcoreManager import meshcore_manager
from messages.ContactsMaj import ContactsMaj

class Accueil(Screen):
    def __init__(self):
        super().__init__()

    def compose(self) -> app.ComposeResult:
        yield widgets.Header()
        with containers.Horizontal():
            with widgets.TabbedContent():
                with widgets.TabPane("Contacts", id="tab_contacts"):
                    with widgets.TabbedContent():
                        with widgets.TabPane("Enregistrés"):

                            with containers.Horizontal(id="erreur_enregistres", classes="erreur"):
                                texte = widgets.Static("Erreur lors de la récupération")
                                texte.styles.width = "auto"
                                yield texte
                                yield widgets.Button("Réessayer", id="retry_enregistres")

                            yield CompagnonsView(id="liste_contacts")

                        with widgets.TabPane("Découverts"):

                            with containers.Horizontal(id="erreur_decouvertes", classes="erreur"):
                                yield widgets.Static("Erreur lors de la récupération")
                                yield widgets.Button("Réessayer", id="retry_decouvertes")

                with widgets.TabPane("Canaux", id="tab_canaux"):
                    yield widgets.Static("Canaux")

                with widgets.TabPane("Paramètres", id="tab_parametres"):
                    with containers.Horizontal():
                        yield widgets.Button("Annoncer", id="bouton_annonce")
                        yield widgets.Checkbox("Tout le réseau", id="checkbox_annonce")

            yield widgets.Static("Messages")

        yield widgets.Footer()

    async def on_worker_state_changed(self, event: Worker.StateChanged):
        tache = event.worker
        etat = event.state
        if tache.name == "get_contacts":
            liste_contacts = self.query_one("#liste_contacts")
            if etat == etat.SUCCESS:
                # on met les contacts dans la liste
                contacts = tache.result
                liste_contacts.clear()
                liste_contacts.liste_cles.clear()

                roles = {
                    "1":"compagnon",
                    "2":"répéteur",
                    "3":"room",
                    "-1":"inconnu"
                }
                for public_key, element in contacts.items():
                    nom_contact = str(element.get("adv_name"))   # normalement toujours transmis
                    type_contact = str(element.get("type"))  # on utilise get car le type n'est pas forcément transmis
                    type_str = roles.get(type_contact, "-1")

                    # on stocke toutes les infos dans le widget
                    widget_contact = widgets.ListItem(widgets.Static(f"[bold]{nom_contact}[/bold]"), widgets.Static(f"{type_str}"), widgets.Static())
                    widget_contact.type_contact = type_contact
                    widget_contact.public_key = public_key
                    widget_contact.adv_name = nom_contact

                    liste_contacts.append(widget_contact)
                    liste_contacts.liste_cles.append(public_key)

            elif etat == etat.ERROR:
                # on cache la liste et on affiche un un texte et un bouton à la place
                liste_contacts.display = False
                self.query_one("#erreur_enregistres").display = True
                log.log(f"erreur : {tache.error}")

            if etat in [etat.SUCCESS, etat.ERROR]:
                liste_contacts.loading = False

        elif tache.name == "annonce":
            if etat == etat.SUCCESS:
                self.app.notify("Annonce envoyée", title="Meshcore", severity="information", timeout=3)
            elif etat == etat.ERROR:
                self.app.notify("Échec de l'envoi de l'annonce, veuillez réessayer", title="Meshcore", severity="error", timeout=3)
            if etat in [etat.SUCCESS, etat.ERROR]:
                self.query_one("#bouton_annonce").disabled = False


    def charger_contacts(self) -> None:
        liste_contacts = self.query_one("#liste_contacts")
        if liste_contacts.loading:
            return

        liste_contacts.loading = True
        liste_contacts.display = True
        self.query_one("#erreur_enregistres").display = False
        self.run_worker(work=meshcore_manager.get_contacts, name="get_contacts", group="get_contacts", exit_on_error=False, exclusive=True)

    def charger_decouvertes(self) -> None:
        pass    # TODO à coder

    def on_contacts_maj(self, event: ContactsMaj) -> None:
        # fonction appelée par meshcore_manager quand de nouveaux contacts sont disponibles
        # on ajoute dans la liste les nouveaux contacts
        new_contacts = event.contacts
        liste_contacts = self.query_one("#liste_contacts")

        roles = {
            "1": "compagnon",
            "2": "répéteur",
            "3": "room",
            "-1": "inconnu"
        }
        for public_key, element in new_contacts.items():
            nom_contact = str(element.get("adv_name"))  # normalement toujours transmis
            type_contact = str(element.get("type"))  # on utilise get car le type n'est pas forcément transmis
            type_str = roles.get(type_contact, "-1")

            # on vérifie que le contact n'est pas déjà présent (car contacts_maj renvoie les dernières modifications, pas les nouveaux contacts)
            if public_key in liste_contacts.liste_cles:
                continue

            # on stocke toutes les infos dans le widget
            widget_contact = widgets.ListItem(widgets.Static(f"[bold]{nom_contact}[/bold]"),
                                              widgets.Static(f"{type_str}"), widgets.Static())
            widget_contact.type_contact = type_contact
            widget_contact.public_key = public_key
            widget_contact.adv_name = nom_contact

            liste_contacts.append(widget_contact)
            liste_contacts.liste_cles.append(public_key)

            self.app.notify(f"Nouveau contact : {nom_contact}", title="Contacts", severity="information", timeout=3)

    def on_button_pressed(self, event:widgets.Button.Pressed) -> None:
        bouton = event.button
        if bouton.id == "retry_enregistres":
            self.charger_contacts()
        elif bouton.id == "retry_decouvertes":
            self.charger_decouvertes()

        elif bouton.id == "bouton_annonce":
            if bouton.disabled:
                return
            bouton.disabled = True

            # on récupère la portée
            est_tout_le_monde = self.query_one("#checkbox_annonce").value

            # on crée une fonction spéciale car annoncer prend un argument
            async def annoncer():
                await meshcore_manager.annoncer(est_tout_le_monde)

            self.run_worker(work=annoncer, name="annonce", group="annonce", exit_on_error=False, exclusive=True)

    def on_mount(self) -> None:
        for element in self.query(".erreur"):
            element.display = False

        # on met la référence de ce screen dans meshcore_manager pour recevoir les nouveaux contacts
        meshcore_manager.handle_screen = self

        # on lance le chargement des contacts et des paramètres
        self.charger_contacts()

    def on_unmount(self) -> None:
        # on enlève la référence de ce screen dans meshcore_manager
        if meshcore_manager.handle_screen is self:
            meshcore_manager.handle_screen = None