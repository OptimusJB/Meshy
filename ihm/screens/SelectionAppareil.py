import asyncio

import serial
from meshcore.ble_cx import BleConnectAfterPairingError
from meshcore.ble_pairing import BlePairingError
from textual.worker import Worker
from textual.app import ComposeResult
from textual.screen import Screen
import textual.widgets as widgets
import textual.containers as containers
from Log import log

from screens.Accueil import Accueil
from services.MeshcoreManager import meshcore_manager

class SelectionAppareil(Screen):
    CSS_PATH = "../style.tcss"
    def __init__(self):
        super().__init__()

    def compose(self) -> ComposeResult:
        yield widgets.Header()
        with widgets.TabbedContent(initial="tab_bluetooth"):
            with widgets.TabPane("Bluetooth", id="tab_bluetooth", classes="bluetooth"):
                with containers.Vertical():
                    barre_haute = containers.Horizontal()
                    barre_haute.styles.height = "auto"
                    with barre_haute:
                        yield widgets.Button("Scanner", classes="bluetooth")
                        code_pin = widgets.Input(id="code_pin", placeholder="Code pin")
                        code_pin.type = "integer"
                        code_pin.max_length = 6
                        yield code_pin
                    yield widgets.ListView(classes="bluetooth")
            with widgets.TabPane("Usb", id="tab_usb", classes="usb"):
                yield widgets.Button("Scanner", classes="usb")
                yield widgets.ListView(classes="usb")
        yield widgets.Footer()

    def lancer_scan_ble(self):
        if self.query_one("Button.bluetooth").disabled:
            return

        # on désactive le bouton de scan et on met le loading
        self.query_one("Button.bluetooth").disabled = True
        self.query_one("ListView.bluetooth").loading = True
        # on lance le scan
        self.run_worker(work=meshcore_manager.scan_ble(), name="scan_ble", exit_on_error=False)

    def lancer_scan_usb(self):
        if self.query_one("Button.usb").disabled:
            return

        # on désactive le bouton de scan et on met le loading
        self.query_one("ListView.usb").loading = True
        self.query_one("Button.usb").disabled = True
        # on lance le scan
        self.run_worker(work=meshcore_manager.scan_usb(), name="scan_usb", exit_on_error=False)

    def add_to_list(self, liste_appareils, liste_adresses, liste):
        # ajoute dans la liste fournie en paramètre les appareils présents dans la tache
        # on change les éléments dans le listView ble
        liste.clear()

        # on filtre les none
        liste_appareils_propre = []
        liste_adresses_propre = []
        for i in range(len(liste_appareils)):
            if liste_appareils[i] is not None:
                liste_appareils_propre.append(liste_appareils[i])
                liste_adresses_propre.append(liste_adresses[i])

        if len(liste_appareils_propre) == 0:
            # on ajoute un seul élément pour dire qu'aucun appareil n'a été trouvé
            element = widgets.ListItem(widgets.Static("Aucun appareil n'a été trouvé"))
            element.disabled = True
            liste.append(element)

        elif liste_appareils_propre[0] == "Une erreur est survenue":
            # on ajoute un seul élément pour dire qu'une erreur est survenue
            element = widgets.ListItem(widgets.Static("Une erreur est survenue"))
            element.disabled = True
            liste.append(element)

        else:
            i = -1
            for appareil in liste_appareils_propre:
                i += 1
                element = widgets.ListItem(widgets.Static(liste_appareils_propre[i]))
                element.adresse = liste_adresses_propre[i]
                liste.append(element)

        liste.loading = False

    async def on_worker_state_changed(self, event: Worker.StateChanged):
        tache = event.worker
        if tache.state == tache.state.SUCCESS:
            if tache.name == "scan_ble":

                resultat = tache.result
                liste_appareils = resultat["appareils"]
                liste_adresses = resultat["adresses"]
                self.add_to_list(liste_appareils, liste_adresses, self.query_one("ListView.bluetooth"))
                self.query_one("Button.bluetooth").disabled = False

            elif tache.name == "scan_usb":
                resultat = tache.result
                liste_appareils = resultat["appareils"]
                liste_adresses = resultat["adresses"]
                self.add_to_list(liste_appareils, liste_adresses, self.query_one("ListView.usb"))
                self.query_one("Button.usb").disabled = False

            elif tache.name == "connexion_meshcore":
                # on vérifie que le résultat n'est pas à None
                resultat = tache.result
                if resultat is None:
                    self.app.notify("Liaison établie, mais pas de réponse du compagnon.\nVérifiez qu'il s'agit bien d'un compagnon meshcore", title="Meshcore", severity="error",timeout=3)

                else:
                    self.app.notify("Connexion réussie", title="Meshcore", severity="information",timeout=3)
                    # on recrée le mode
                    self.app.remove_mode("Accueil")
                    self.app.add_mode("Accueil", Accueil)
                    await self.app.switch_mode("Accueil")

                # on active les listView
                for element in self.query("ListView.bluetooth, ListView.usb"):
                    element.disabled = False

        elif tache.state == tache.state.ERROR:
            if tache.name == "scan_ble":
                # on ajoute un message d'erreur
                liste = self.query_one("ListView.bluetooth")
                liste.clear()
                message_erreur = widgets.ListItem(widgets.Static("Une erreur est survenue"))
                message_erreur.disabled = True
                liste.append(message_erreur)

                liste.loading = False
                self.query_one("Button.bluetooth").disabled = False

            if tache.name == "scan_usb":
                # on ajoute un message d'erreur
                liste = self.query_one("ListView.usb")
                liste.clear()
                message_erreur = widgets.ListItem(widgets.Static("Une erreur est survenue"))
                message_erreur.disabled = True
                liste.append(message_erreur)

                liste.loading = False
                self.query_one("Button.usb").disabled = False

            if tache.name == "connexion_meshcore":
                erreur = tache.error
                type_erreur = type(erreur)
                message = ""
                if type_erreur == serial.SerialException:
                    message = "Port usb déjà utilisé, ou droits insuffisants"
                elif type_erreur == asyncio.TimeoutError:
                    message = "Pas de réponse"

                elif type_erreur == ImportError:
                    message = "Le paquet bleak n'est pas installé"
                elif type_erreur == ValueError:
                    message = "Le pin n'est pas du bon format"
                elif type_erreur == BlePairingError:
                    message = "Mauvais pin"
                elif type_erreur == BleConnectAfterPairingError:
                    message = "Appairage réussi, mais la connexion a échoué deux fois de suite"

                self.app.notify(f"Impossible de se connecter au compagnon :\n{message}", title="Meshcore", severity="error", timeout=3)
                # on active les listView
                for element in self.query("ListView.bluetooth, ListView.usb"):
                    element.disabled = False

    def on_button_pressed(self, event:widgets.Button.Pressed):
        # on détermine quel bouton a été cliqué (scan usb ou bluetooth)
        if event.button.has_class("bluetooth"):
            self.lancer_scan_ble()
        elif event.button.has_class("usb"):
            self.lancer_scan_usb()

    def on_list_view_selected(self, event:widgets.ListView.Selected):
        # on s'arrête si les listes sont déjà désactivées (pour éviter double appui rapide)
        if event.list_view.disabled:
            return

        # on désactive les listview
        for element in self.query("ListView.bluetooth, ListView.usb"):
            element.disabled = True

        self.app.notify("Connexion en cours...", title="Meshcore", severity="information", timeout=3)

        adresse = event.item.adresse
        log.log("adresse : " + adresse)

        # on détermine quelle listview a été sélectionnée
        if event.list_view.has_class("bluetooth"):
            # on récupère la valeur du pin
            pin = self.query_one("#code_pin").value
            log.log("code pin : " + pin)

            async def connexion():
                return await meshcore_manager.se_connecter_ble(adresse, pin)

            self.run_worker(work=connexion, name="connexion_meshcore", group="connexion_meshcore", exit_on_error=False, exclusive=True)

        elif event.list_view.has_class("usb"):
            async def connexion():
                return await meshcore_manager.se_connecter_usb(adresse)

            self.run_worker(work=connexion, name="connexion_meshcore", group="connexion_meshcore", exit_on_error=False, exclusive=True)

    def on_mount(self) -> None:
        # on lance la recherche des appareils bluetooth et usb
        self.lancer_scan_ble()
        self.lancer_scan_usb()