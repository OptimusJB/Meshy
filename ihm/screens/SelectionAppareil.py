from enum import auto

from textual.worker import Worker
from textual.app import ComposeResult
from textual.screen import Screen
import textual.widgets as widgets
import textual.containers as containers
from Log import log

from Log import Log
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
                        yield widgets.Input(placeholder="Code pin")
                    yield widgets.ListView(classes="bluetooth")
            with widgets.TabPane("Usb", id="tab_usb", classes="usb"):
                yield widgets.Button("Scanner", classes="usb")
                yield widgets.ListView(classes="usb")
        yield widgets.Footer()

    def lancer_scan_ble(self):
        # on désactive le bouton de scan et on met le loading
        self.query_one("Button.bluetooth").disabled = True
        self.query_one("ListView.bluetooth").loading = True
        # on lance le scan
        self.run_worker(work=meshcore_manager.scan_ble(), name="scan_ble")

    def lancer_scan_usb(self):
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
        liste_appareils_propre = [x for x in liste_appareils if x is not None]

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
                element.adresse = liste_adresses[i]
                liste.append(element)

        liste.loading = False

    def on_worker_state_changed(self, event: Worker.StateChanged):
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

            if tache.name == "scan_ble":
                # on ajoute un message d'erreur
                liste = self.query_one("ListView.usb")
                liste.clear()
                message_erreur = widgets.ListItem(widgets.Static("Une erreur est survenue"))
                message_erreur.disabled = True
                liste.append(message_erreur)

                liste.loading = False
                self.query_one("Button.usb").disabled = False

    def on_button_pressed(self, event:widgets.Button.Pressed):
        # on détermine quel bouton a été cliqué (scan usb ou bluetooth)
        if event.button.has_class("bluetooth"):
            self.lancer_scan_ble()
        elif event.button.has_class("usb"):
            self.lancer_scan_usb()

    def on_mount(self) -> None:
        # on lance la recherche des appareils bluetooth et usb
        self.lancer_scan_ble()
        self.lancer_scan_usb()