import textual.widgets as widgets
import textual.containers as containers
from textual.screen import Screen
from textual.worker import Worker

from messages.Ack import Ack
from messages.CanalMessage import CanalMessage
from messages.ContactMessage import ContactMessage
from services.DataBase import database
from services.MeshcoreManager import meshcore_manager
from Log import log
from widgets.Message import Message

class MessagesView(Screen):

    BINDINGS = [
        ("escape", "on_escape", "Retour")
    ]

    def __init__(self):
        super().__init__()
        self.types_string = {0:"contacts", 1:"canaux"}
        self.type = 0

        self.infos = {}

        self.messages = []
        self.auteurs = []
        self.nb_messages_affiches = 0
        self.max_messages_affiches = 20 # au delà il faudra cliquer sur le bouton "afficher_plus"

        self.sendings = []

        self.is_ambigu = False

    def reset(self):
        self.sendings = []
        self.messages = []
        self.auteurs = []
        self.nb_messages_affiches = 0

    def compose(self):
        yield widgets.Header()
        with containers.Vertical():
            yield widgets.Static(id="titre")
            yield widgets.Static()  # espacement

            with containers.VerticalScroll(id="liste_messages") as liste_messages:
                liste_messages.styles.height = "1fr"
                yield widgets.Button("Afficher plus", id="afficher_plus")

            with containers.Horizontal(id="barre_message") as horizontal:
                horizontal.styles.height = "auto"
                horizontal.styles.align_vertical = "bottom"
                text_area = widgets.TextArea(id="message_area", placeholder="Entrez votre message")
                text_area.styles.height = "auto"
                text_area.styles.max_height = 6
                yield text_area

                bouton = widgets.Button("Envoyer", id="message_send")
                yield bouton
        yield widgets.Footer()

    def on_worker_state_changed(self, event: Worker.StateChanged):
        tache = event.worker
        if tache.name == "send_contact_message":
            text_area = self.query_one("#message_area")
            liste_messages = self.query_one("#liste_messages")

            if event.state == event.state.SUCCESS:
                # on ajoute le texte (en mode sending)
                widget_message = Message(text_area.text, meshcore_manager.meshcore.self_info["name"])
                widget_message.sending = True
                liste_messages.mount(widget_message)
                liste_messages.scroll_end(animate=False)

                # on ajoute le ack dans la liste
                expected_ack = tache.result
                self.sendings.append({"ack":expected_ack, "widget":widget_message})

                text_area.clear()

            elif event.state == event.state.ERROR:
                if type(tache.error) == BufferError:
                    self.app.notify("Votre message est trop grand", title="Meshcore", severity="warning", timeout=3)
                else:
                    self.app.notify("Une erreur est survenue lors de l'envoi du message", title="Meshcore", severity="error", timeout=3)

            if event.state in [event.state.SUCCESS, event.state.ERROR]:
                if self.infos["public_key"] != "&AMBIGU&":
                    self.query_one("#barre_message").disabled = False
                    self.is_ambigu = False
                else:
                    self.is_ambigu = True

        elif tache.name == "send_canal_message":
            text_area = self.query_one("#message_area")
            liste_messages = self.query_one("#liste_messages")
            if event.state == event.state.SUCCESS:
                # on ajoute le texte (pas de sending car pas de ack)
                widget_message = Message(text_area.text, meshcore_manager.meshcore.self_info["name"])
                widget_message.sending = False
                liste_messages.mount(widget_message)
                liste_messages.scroll_end(animate=False)

                database.add_canal_message(meshcore_manager.meshcore.self_info["public_key"], self.infos["channel_secret"], text_area.text, True)
                text_area.clear()

            elif event.state == event.state.ERROR:
                if type(tache.error) == BufferError:
                    self.app.notify("Votre message est trop grand", title="Meshcore", severity="warning", timeout=3)
                else:
                    self.app.notify("Une erreur est survenue lors de l'envoi du message", title="Meshcore", severity="error", timeout=3)

            if event.state in [event.state.SUCCESS, event.state.ERROR]:
                self.query_one("#barre_message").disabled = False   # pas d'ambiguïté



    def action_on_escape(self):
        self.dismiss(None)

    def on_button_pressed(self, event:widgets.Button.Pressed):
        bouton = event.button
        if bouton.id == "afficher_plus":
            # on affiche plus d'éléments
            self.display_messages()

        elif bouton.id == "message_send":
            barre_messages = self.query_one("#barre_message")
            if barre_messages.disabled:
                return
            barre_messages.disabled = True

            if self.type == 0:
                # on envoie le message
                async def commande():
                    return await meshcore_manager.send_contact_message(self.infos, self.query_one("#message_area").text)

                self.run_worker(work=commande, name="send_contact_message", group="send_contact_message", exit_on_error=False, exclusive=True)

            elif self.type == 1:
                # on envoie le message
                async def commande():
                    return await meshcore_manager.send_canal_message(self.infos, self.query_one("#message_area").text)

                self.run_worker(work=commande, name="send_canal_message", group="send_canal_message", exclusive=True, exit_on_error=False)

    def on_ack(self, event: Ack):
        for element in self.sendings:
            if event.code == element["ack"]:
                widget_message = element["widget"]
                widget_message.sending = False
                self.sendings.remove(element)
                database.add_contact_send_message(meshcore_manager.meshcore.self_info["public_key"], self.infos["public_key"], widget_message.message)
                break

    def display_messages(self):
        liste_messages = self.query_one("#liste_messages")
        bouton_afficher_plus = self.query_one("#afficher_plus")

        # on ajoute tous les messages
        compteur = 0
        for index_message in range(self.nb_messages_affiches, len(self.messages)):
            if self.auteurs[index_message] == self.infos["public_key"]:
                auteur = self.infos["adv_name"]
                couleur = "ghostwhite"
            else:
                auteur = meshcore_manager.meshcore.self_info["name"]
                couleur = "dodgerblue"

            widget_message = Message(self.messages[index_message], auteur)
            widget_message.color = couleur
            liste_messages.mount(widget_message, after=0)
            compteur += 1
            self.nb_messages_affiches += 1

            if compteur == self.max_messages_affiches:
                break
        if self.nb_messages_affiches == len(self.messages):
            bouton_afficher_plus.display = False
        else:
            bouton_afficher_plus.display = True

    def charger_messages(self):
        liste_messages = self.query_one("#liste_messages")
        liste_messages.remove_children("Message")   # on n'enlève pas le bouton afficher plus

        self.nb_messages_affiches = 0

        # on récupère les messages
        messages_recup = reversed(database.get_messages(meshcore_manager.meshcore.self_info["public_key"], self.infos["public_key"]))
        self.messages = []
        self.auteurs = []
        for element in messages_recup:
            self.messages.append(element[2])
            self.auteurs.append(element[0])

        self.display_messages()

        # on met le scroll en bas
        liste_messages.scroll_end(animate=False)

    def display_messages_canaux(self):
        liste_messages = self.query_one("#liste_messages")
        bouton_afficher_plus = self.query_one("#afficher_plus")

        # on ajoute tous les messages
        compteur = 0
        for index_message in range(self.nb_messages_affiches, len(self.messages)):
            if self.auteurs[index_message] is not None:
                auteur = self.auteurs[index_message]
                couleur = "ghostwhite"
            else:
                auteur = meshcore_manager.meshcore.self_info["name"]
                couleur = "dodgerblue"

            widget_message = Message(self.messages[index_message], auteur)
            widget_message.color = couleur
            liste_messages.mount(widget_message, after=0)
            compteur += 1
            self.nb_messages_affiches += 1

            if compteur == self.max_messages_affiches:
                break
        if self.nb_messages_affiches == len(self.messages):
            bouton_afficher_plus.display = False
        else:
            bouton_afficher_plus.display = True

    def split_author_body(self, texte: str, is_self: bool):
        auteur = "Inconnu"
        body = texte
        if ": " in texte:
            element_split = texte.split(": ", 1)
            auteur = element_split[0]
            body = element_split[1]

        if is_self:
            # C'est nous l'auteur
            auteur = None

        return (auteur, body)

    def charger_messages_canaux(self):
        liste_messages = self.query_one("#liste_messages")
        liste_messages.remove_children("Message")  # on n'enlève pas le bouton afficher plus

        self.nb_messages_affiches = 0

        # on récupère les messages
        messages_recup = reversed(
            database.get_messages_canaux(meshcore_manager.meshcore.self_info["public_key"], self.infos["channel_secret"]))
        self.messages = []
        self.auteurs = []

        # les messages sont normalement de la forme "author: body"
        for element in messages_recup:

            auteur, body = self.split_author_body(element[0], element[1])
            self.messages.append(body)
            self.auteurs.append(auteur) # pas une clé publique, uniquement un nom non vérifié

        self.display_messages_canaux()

        # on met le scroll en bas
        liste_messages.scroll_end(animate=False)

    async def on_contact_message(self, event: ContactMessage):
        infos_message = event.infos
        infos_contact = event.contact

        # on ajoute le message à la liste
        widget_message = Message(infos_message["text"], infos_contact["adv_name"])
        widget_message.color = "ghostwhite"
        liste_messages = self.query_one("#liste_messages")

        # on check si le scroll est déjà en bas
        do_scroll = liste_messages.is_vertical_scroll_end
        await liste_messages.mount(widget_message)

        if do_scroll:
            liste_messages.scroll_end(animate=False)

    async def on_canal_message(self, event: CanalMessage):
        infos_message = event.infos

        # on ajoute le message à la liste
        auteur, body = self.split_author_body(infos_message["text"], False)

        widget_message = Message(body, auteur)

        widget_message.color = "ghostwhite"
        liste_messages = self.query_one("#liste_messages")

        # on check si le scroll est déjà en bas
        do_scroll = liste_messages.is_vertical_scroll_end
        await liste_messages.mount(widget_message)

        if do_scroll:
            liste_messages.scroll_end(animate=False)

    def on_mount(self): # appelé une seule fois
        pass

    def on_screen_resume(self): # appelé à chaque fois
        self.reset()
        if self.type == 0:
            # C'est un contact
            self.query_one("#titre").content = f"Conversation avec [bold]{self.infos["adv_name"]}[/bold]"
            if self.infos["public_key"] == "&AMBIGU&":
                if not self.query_one("#barre_message").disabled:
                    self.query_one("#barre_message").disabled = True
                    self.is_ambigu = True
            elif self.is_ambigu and self.query_one("#barre_message").disabled:
                self.query_one("#barre_message").disabled = False
                self.is_ambigu = False

            self.charger_messages()

        elif self.type == 1:
            # C'est un canal
            self.query_one("#titre").content = f"Canal [bold]{self.infos["channel_name"]}[/bold]"
            if self.is_ambigu and self.query_one("#barre_message").disabled:    # il n'y a pas d'histoire d'ambiguïté avec le canal, dans le sens où ne peut vérifier l'identité de personne
                self.query_one("#barre_message").disabled = False
                self.is_ambigu = False

            self.charger_messages_canaux()