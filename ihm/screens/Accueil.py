from textual.screen import Screen
import textual.widgets as widgets
import textual.containers as containers
import textual.app as app
from textual.worker import Worker

from messages.Ack import Ack
from messages.CanalMessage import CanalMessage
from messages.ContactMessage import ContactMessage
from messages.ContactsMaj import ContactsMaj
from messages.PendingMaj import PendingMaj
from screens.CanalCreation import CanalCreation
from screens.MessagesView import MessagesView
from widgets.CompagnonsView import CompagnonsView
from widgets.CanauxView import CanauxView
from Log import log
from services.MeshcoreManager import meshcore_manager
from services.DataBase import database

class Accueil(Screen):
    def __init__(self):
        super().__init__()
        self.chargement_contacts = False
        self.chargement_canaux = False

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

                            yield widgets.Input(placeholder="Rechercher", id="rechercher_contacts")
                            yield CompagnonsView(id="liste_contacts")

                        with widgets.TabPane("Découverts"):
                            yield widgets.Input(placeholder="Rechercher", id="rechercher_pending")
                            yield CompagnonsView(id="liste_pending")

                with widgets.TabPane("Canaux", id="tab_canaux"):
                    with containers.Horizontal(id="erreur_canaux", classes="erreur"):
                        texte = widgets.Static("Erreur lors de la récupération")
                        texte.styles.width = "auto"
                        yield texte
                        yield widgets.Button("Réessayer", id="retry_canaux")

                    with containers.Horizontal() as horizontal:
                        horizontal.styles.height = "auto"
                        yield widgets.Button("Nouveau canal", id="nouveau_canal")
                        yield widgets.Input(placeholder="Rechercher", id="rechercher_canaux")

                    yield CanauxView(id="liste_canaux")

                with widgets.TabPane("Paramètres", id="tab_parametres"):
                    with containers.VerticalScroll():
                        # annonces
                        with containers.Horizontal() as element:
                            element.styles.height = "auto"
                            element.styles.margin = 0, 0, 1, 0
                            yield widgets.Button("Annoncer", id="bouton_annonce")
                            yield widgets.Checkbox("Tout le réseau", id="checkbox_annonce")

                        # mode découvertes
                        element = widgets.Checkbox("Ajout manuel aux contacts", id="ajout_auto")
                        element.styles.margin = 0, 0, 1, 0
                        yield element

                        # nom du compagnon
                        element = widgets.Input(placeholder="Enntrez le nom de votre compagnon", id="nom_compagnon")
                        element.styles.margin = 0, 0, 1, 0
                        with containers.Horizontal() as horizontal:
                            horizontal.styles.height = "auto"
                            yield element
                            element.styles.width = "1fr"
                            yield widgets.Button("Changer le nom", id="changer_nom_compagnon")

                        # sélection de région
                        options = [
                            (f"{preset['title']} — {preset['description']}", i)
                            for i, preset in enumerate(meshcore_manager.get_freq_presets())
                        ]

                        element = widgets.Select(options, prompt="Choisir une configuration radio", allow_blank=True, id="radio_preset")
                        element.styles.margin = 0, 0, 1, 0
                        yield element

            yield widgets.Static("Messages")

        yield widgets.Footer()

    async def on_select_changed(self, event:widgets.Select.Changed):
        widget_select = event.select
        if widget_select.id == "radio_preset":
            if widget_select.value is widgets.Select.NULL:
                return
            if widget_select.disabled:
                return
            widget_select.disabled = True

            preset = meshcore_manager.get_freq_presets()[event.value]

            # on lance le worker
            async def commande():
                return await meshcore_manager.set_freq(preset["frequency"], preset["spreading_factor"], preset["bandwidth"], preset["coding_rate"])

            self.run_worker(work=commande, name="set_freq", group="set_freq", exit_on_error=False, exclusive=True)

    async def on_checkbox_changed(self, event:widgets.Checkbox.Changed):
        # on check de quelle checkbox il s'agit
        checkbox = event.checkbox
        if checkbox.id == "ajout_auto":
            if checkbox.disabled:
                return
            checkbox.disabled = True
            valeur = checkbox.value # booléen

            # on lance le worker
            async def commande():
                return await meshcore_manager.set_manual_add_contacts(valeur)

            self.run_worker(work=commande, name="set_manual_add_contacts", group="set_manual_add_contacts", exit_on_error=False, exclusive=True)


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
                    widget_contact = self.creer_item(public_key, element)
                    liste_contacts.append(widget_contact)
                    liste_contacts.liste_cles.append(public_key)

                await meshcore_manager.init_subscribers_contact_message() # on lance la réception des messages de contact

            elif etat == etat.ERROR:
                # on cache la liste et on affiche un un texte et un bouton à la place
                liste_contacts.display = False
                self.query_one("#erreur_enregistres").display = True
                log.log(f"erreur : {tache.error}")

            if etat in [etat.SUCCESS, etat.ERROR]:
                liste_contacts.loading = False
                self.chargement_contacts = True
                if self.chargement_contacts and self.chargement_canaux:
                    await meshcore_manager.start_receive_messages()

        elif tache.name == "get_canaux":
            liste_canaux = self.query_one("#liste_canaux")
            if etat == etat.SUCCESS:
                # on met les contacts dans la liste
                canaux = tache.result[0]
                liste_canaux.clear()
                liste_canaux.liste_cles.clear()

                for index_canal, element in canaux.items():
                    widget_canal = self.creer_item_canal(element)
                    liste_canaux.append(widget_canal)
                    liste_canaux.liste_cles.append(element["channel_secret"])

                await meshcore_manager.init_subscribers_canal_message()  # on lance la réception des messages de contact

            elif etat == etat.ERROR:
                # on cache la liste et on affiche un un texte et un bouton à la place
                liste_canaux.display = False
                self.query_one("#erreur_canaux").display = True
                log.log(f"erreur : {tache.error}")

            if etat in [etat.SUCCESS, etat.ERROR]:
                liste_canaux.loading = False
                self.chargement_canaux = True
                if self.chargement_canaux and self.chargement_contacts:
                    await meshcore_manager.start_receive_messages()

        elif tache.name == "annonce":
            if etat == etat.SUCCESS:
                self.app.notify("Annonce envoyée", title="Meshcore", severity="information", timeout=3)
            elif etat == etat.ERROR:
                self.app.notify("Échec de l'envoi de l'annonce, veuillez réessayer", title="Meshcore", severity="error", timeout=3)
            if etat in [etat.SUCCESS, etat.ERROR]:
                self.query_one("#bouton_annonce").disabled = False

        elif tache.name == "set_manual_add_contacts":
            widget_auto = self.query_one("#ajout_auto")
            if etat == etat.SUCCESS:
                pass
            elif etat == etat.ERROR:
                self.app.notify("Échec du changement du mode manuel", title="Meshcore", severity="error", timeout=3)
                widget_auto.value = not widget_auto.value
            if etat in [etat.SUCCESS, etat.ERROR]:
                widget_auto.disabled = False

        elif tache.name == "add_contact":
            liste_pending = self.query_one("#liste_pending")
            if etat == etat.SUCCESS:
                # on supprime l'élément des pending et on le met dans la liste de contacts
                liste_contacts = self.query_one("#liste_contacts")
                element_move = liste_pending.highlighted_child
                new_element = self.creer_item(element_move.public_key, element_move.full_infos)
                await liste_pending.supprimer_element(liste_pending.index)

                await liste_contacts.append(new_element)
                liste_contacts.liste_cles.append(new_element.public_key)

            elif etat == etat.ERROR:
                self.app.notify("Échec de l'ajout aux contacts", title="Meshcore", severity="error", timeout=3)
            if etat in [etat.SUCCESS, etat.ERROR]:
                liste_pending.disabled = False

        elif tache.name == "set_name":
            if etat == etat.SUCCESS:
                self.app.notify("Le nom a été changé", title="Meshcore", severity="information", timeout=3)

            elif etat == etat.ERROR:
                log.log(f"erreur set_name : {tache.error}")
                self.app.notify("Erreur lors du changement du nom", title="Meshcore", severity="error", timeout=3)

            if etat in [etat.SUCCESS, etat.ERROR]:
                self.query_one("#changer_nom_compagnon").disabled = False

        elif tache.name == "set_freq":
            if etat == etat.SUCCESS:
                self.app.notify("La région a été changée", title="Meshcore", severity="information", timeout=3)

            elif etat == etat.ERROR:
                log.log(f"erreur set_freq : {tache.error}")
                self.app.notify("Erreur lors du changement de la région", title="Meshcore", severity="error", timeout=3)
                self.query_one("#radio_preset").value = widgets.Select.NULL

            if etat in [etat.SUCCESS, etat.ERROR]:
                self.query_one("#radio_preset").disabled = False

    def creer_item(self, public_key, infos) -> widgets.ListItem:
        roles = {"1": "compagnon", "2": "répéteur", "3": "room"}
        nom = str(infos.get("adv_name"))
        type_contact = str(infos.get("type"))

        item = widgets.ListItem(
            widgets.Static(f"[bold]{nom}[/bold]"),
            widgets.Static(roles.get(type_contact, "inconnu")),
            widgets.Static(),
        )
        item.public_key = public_key
        item.adv_name = nom
        item.type_contact = type_contact
        item.full_infos = infos
        return item

    def creer_item_canal(self, infos):
        widget_secret = widgets.Static(infos["channel_secret"])
        widget_secret.display = False
        item = widgets.ListItem(widgets.Static(f"[bold]{infos['channel_name']}[/bold]"),
                                widget_secret,
                                widgets.Static())

        item.channel_name = infos["channel_name"]
        item.channel_secret = infos["channel_secret"]
        item.channel_idx = infos["channel_idx"]
        item.full_infos = infos
        return item

    def charger_contacts(self) -> None:
        liste_contacts = self.query_one("#liste_contacts")
        if liste_contacts.loading:
            return

        liste_contacts.loading = True
        liste_contacts.display = True
        self.query_one("#erreur_enregistres").display = False
        self.run_worker(work=meshcore_manager.get_contacts, name="get_contacts", group="get_contacts", exit_on_error=False, exclusive=True)

    def charger_canaux(self) -> None:
        liste_canaux = self.query_one("#liste_canaux")
        if liste_canaux.loading:
            return
        liste_canaux.loading = True
        liste_canaux.display = True
        self.query_one("#erreur_canaux").display = False
        self.run_worker(work=meshcore_manager.get_canaux, name="get_canaux", group="get_canaux", exit_on_error=False, exclusive=True)

    async def on_pending_maj(self, event: PendingMaj):
        # fonction appelée par meshcore_manager quand de nouveaux pendings sont disponibles
        # event.pending est une liste mais en pratique il y a normalement un seul élément
        new_pendings = event.pending
        liste_pending = self.query_one("#liste_pending")

        roles = {
            "1": "compagnon",
            "2": "répéteur",
            "3": "room",
            "-1": "inconnu"
        }
        for element in new_pendings:
            public_key = str(element.get("public_key"))
            nom_contact = str(element.get("adv_name"))  # normalement toujours transmis
            type_contact = str(element.get("type"))  # on utilise get car le type n'est pas forcément transmis
            type_str = roles.get(type_contact, "-1")

            # on vérifie que le contact n'est pas déjà présent (car contacts_maj renvoie les dernières modifications, pas les nouveaux contacts)
            if public_key in liste_pending.liste_cles:
                # on met à jour les infos
                widget_pending = liste_pending.children[liste_pending.liste_cles.index(public_key)]
                widget_pending.type_contact = type_contact
                widget_pending.public_key = public_key
                widget_pending.adv_name = nom_contact
                widget_pending.full_infos = element
                continue

            # on stocke toutes les infos dans le widget
            widget_pending = widgets.ListItem(widgets.Static(f"[bold]{nom_contact}[/bold]"),
                                              widgets.Static(f"{type_str}"), widgets.Static())
            widget_pending.type_contact = type_contact
            widget_pending.public_key = public_key
            widget_pending.adv_name = nom_contact
            widget_pending.full_infos = element

            liste_pending.append(widget_pending)
            liste_pending.liste_cles.append(public_key)

            self.app.notify(f"Nouveau contact en attente : {nom_contact}", title="Découvertes", severity="information", timeout=3)

    async def on_contacts_maj(self, event: ContactsMaj) -> None:
        # fonction appelée par meshcore_manager quand une mise à jourde contacts est disponible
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
                # on met à jour les infos
                widget_contact = liste_contacts.children[liste_contacts.liste_cles.index(public_key)]
                widget_contact.type_contact = type_contact
                widget_contact.public_key = public_key
                widget_contact.adv_name = nom_contact
                widget_contact.full_infos = element
                widget_contact.children[0].content = f"[bold]{nom_contact}[/bold]"
                continue

            # on stocke toutes les infos dans le widget
            widget_contact = widgets.ListItem(widgets.Static(f"[bold]{nom_contact}[/bold]"),
                                              widgets.Static(f"{type_str}"), widgets.Static())
            widget_contact.type_contact = type_contact
            widget_contact.public_key = public_key
            widget_contact.adv_name = nom_contact
            widget_contact.full_infos = element

            liste_contacts.append(widget_contact)
            liste_contacts.liste_cles.append(public_key)

            self.app.notify(f"Nouveau contact : {nom_contact}", title="Contacts", severity="information", timeout=3)

    async def on_contact_message(self, event:ContactMessage):
        infos_message = event.infos
        infos_contacts = event.contact
        if len(infos_contacts) != 1:
            # ambiguité ou inconnu
            self.app.notify("Un nouveau message est arrivé, mais il est impossible d'identifier précisément l'envoyeur", title="Ambiguïté", severity="warning", timeout=3)
            infos_contact = {"adv_name":"Inconnu/Ambiguïté", "public_key":"&AMBIGU&", "type":"1"}   # TODO à l'avenir, ajouter des éléments ici dans le cas où on utilise d'autres attributs
            event.contact = infos_contact
            await self.on_contacts_maj(ContactsMaj({"&AMBIGU&":infos_contact}))
        else:
            infos_contact = infos_contacts[0]
        database.add_contact_receive_message(meshcore_manager.meshcore.self_info["public_key"], infos_contact["public_key"], infos_message["text"])

        # on envoie l'event au MessagesView si c'est ouvert
        if isinstance(self.app.screen, MessagesView) and self.app.screen.type == 0 and self.app.screen.infos["public_key"] == infos_contact["public_key"]:
            self.app.screen.post_message(event)
        else:
            self.app.notify(infos_message["text"], title=infos_contact["adv_name"], severity="information", timeout=3)

    async def on_canal_message(self, event:CanalMessage):
        infos_message = event.infos

        # on récupère le channel_secret lié à l'index
        liste_canaux = self.query_one("#liste_canaux")
        canal_secret = None
        canal_nom = None
        for element in liste_canaux.children:
            if element.channel_idx == infos_message["channel_idx"]:
                canal_secret = element.channel_secret
                canal_nom = element.channel_name
                break

        if canal_secret is None:    # n'est pas censé arriver, cela voudrait dire soit que l'index a changé entre temps, soit que le canal n'était pas présent lors du chargement
            self.app.notify("Un message canal a été reçu, mais impossible d'identifier le canal", title="Meshcore", severity="error", timeout=3)
            log.log("Erreur on_channel_message : Un message canal a été reçu, mais impossible d'identifier le canal")
            return

        database.add_canal_message(meshcore_manager.meshcore.self_info["public_key"], canal_secret, infos_message["text"], False)

        # on envoie l'event au MessagesView si c'est ouvert
        if isinstance(self.app.screen, MessagesView) and self.app.screen.type == 1 and self.app.screen.infos["channel_secret"] == canal_secret:
            self.app.screen.post_message(event)
        else:
            self.app.notify(infos_message["text"], title=canal_nom, severity="information", timeout=3)

    async def on_ack(self, event: Ack):
        if isinstance(self.app.screen, MessagesView):
            self.app.screen.post_message(event)

    def on_tabbed_content_tab_activated(self, event:widgets.TabbedContent.TabActivated):
        # on regarde si le nouveau tab est celui des paramètres
        new_pane = event.pane
        if new_pane.id == "tab_parametres":
            # on met à jour les valeurs
            with self.prevent(widgets.Checkbox.Changed):
                self.query_one("#ajout_auto").value = meshcore_manager.get_current_manual_contacts_option()

            self.query_one("#nom_compagnon").value = meshcore_manager.get_current_name()

            with self.prevent(widgets.Select.Changed):
                index_preset = meshcore_manager.get_current_preset_index()
                if index_preset != -1:
                    self.query_one("#radio_preset").value = index_preset
                else:
                    self.query_one("#radio_preset").value = widgets.Select.NULL

    def on_list_view_selected(self, event:widgets.ListView.Selected):
        list_view = event.list_view
        item = event.item

        # on regarde de quel ListView il s'agit
        if list_view.id == "liste_pending":
            if list_view.disabled:
                return
            list_view.disabled = True
            element = event.item

            # on lance le worker
            async def commande():
                await meshcore_manager.add_contact(element.full_infos)

            self.run_worker(work=commande, name="add_contact", group="add_contact", exit_on_error=False, exclusive=True)

        elif list_view.id == "liste_contacts":
            if list_view.disabled:
                return

            if item.type_contact != "1":
                self.app.notify("Ce type d'appareil n'est pas pris en charge", title="Meshcore", severity="warning", timeout=3)
                return

            list_view.disabled = True

            # on met le MessagesView
            messages_view = self.app.get_screen("MessagesView")
            messages_view.type = 0
            messages_view.infos = item.full_infos

            async def retour(result):
                return self.messages_view_ended("#liste_contacts")

            self.app.push_screen("MessagesView", callback=retour)

        elif list_view.id == "liste_canaux":
            if list_view.disabled:
                return

            list_view.disabled = True

            # on met le MessagesView
            messages_view = self.app.get_screen("MessagesView")
            messages_view.type = 1
            messages_view.infos = item.full_infos

            async def retour(result):
                return self.messages_view_ended("#liste_canaux")

            self.app.push_screen("MessagesView", callback=retour)

    def messages_view_ended(self, liste:str):
        self.query_one(liste).disabled = False

    def canal_creation_ended(self, resultat):
        if resultat == "charger_canaux":
            self.charger_canaux()

        elif resultat is not None:
            canal = resultat[list(resultat.keys())[0]]

            # on ajoute à la suite un nouveau canal
            widget_canal = self.creer_item_canal(canal)
            liste_canaux = self.query_one("#liste_canaux")
            liste_canaux.append(widget_canal)
            liste_canaux.liste_cles.append(canal["channel_secret"])

        self.query_one("#nouveau_canal").disabled = False

    async def on_input_changed(self, event:widgets.Input.Changed):
        # on détermine l'input concerné
        input_changed = event.input

        if input_changed.id == "rechercher_contacts":
            self.query_one("#liste_contacts").trier(input_changed.value)
        elif input_changed.id == "rechercher_pending":
            self.query_one("#liste_pending").trier(input_changed.value)
        if input_changed.id == "rechercher_canaux":
            self.query_one("#liste_canaux").trier(input_changed.value)

    def on_button_pressed(self, event:widgets.Button.Pressed) -> None:
        bouton = event.button
        if bouton.id == "retry_enregistres":
            self.charger_contacts()
        elif bouton.id == "retry_canaux":
            self.charger_canaux()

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

        elif bouton.id == "nouveau_canal":
            if bouton.disabled:
                return
            bouton.disabled = True

            # on push un modalscreen
            self.app.push_screen(CanalCreation(), self.canal_creation_ended)

        elif bouton.id == "changer_nom_compagnon":
            if bouton.disabled:
                return
            bouton.disabled = True
            nouveau_nom = self.query_one("#nom_compagnon").value

            # on lance le worker
            async def commande():
                return await meshcore_manager.set_name(nouveau_nom)

            self.run_worker(work=commande, name="set_name", group="set_name", exit_on_error=False, exclusive=True)

    async def on_mount(self) -> None:
        for element in self.query(".erreur"):
            element.display = False

        # on met la référence de ce screen dans meshcore_manager pour recevoir les nouveaux contacts
        meshcore_manager.handle_screen = self

        await meshcore_manager.init_subscribers_contact()

        # on lance le chargement des contacts et des paramètres
        self.charger_contacts()
        self.charger_canaux()

    def on_unmount(self) -> None:
        # on enlève la référence de ce screen dans meshcore_manager
        if meshcore_manager.handle_screen is self:
            meshcore_manager.handle_screen = None