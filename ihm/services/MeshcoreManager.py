import json
import math

from meshcore import MeshCore, EventType
from bleak import BleakScanner
import asyncio
from Log import log
import serial.tools.list_ports

from messages.CanalMessage import CanalMessage
from messages.ContactsMaj import ContactsMaj
from messages.PendingMaj import PendingMaj
from messages.ContactMessage import ContactMessage
from messages.Ack import Ack
import pexpect

MAX_TEXT_LEN = 160  # constante du firmware
PUBLIC_CHANNEL_KEY = bytes.fromhex("8b3387e9c5cdea6ac9e5edbaa115cd72")

class MeshcoreManager:
    def __init__(self):
        self.connexions = {0:"ble", 1:"usb"}
        self.type_connexion = 0
        self.meshcore = None
        self.adresse_appareil = None
        self.pin_appareil = None
        self.handle_screen = None
        self.lastmod = 0
        self.radio_lock = asyncio.Lock()

        # on charge le fichier config
        fichier = open("services/config.json", "r", encoding="utf-8")
        fichier_read = fichier.read()
        fichier.close()
        self.config = json.loads(fichier_read)

        self.subscribe_contact = False
        self.subscribe_contact_message = False
        self.subscribe_canal_message = False
        self.start_receive = False
        self.subscribe_deco = False

    def get_freq_presets(self):
        return self.config["config"]["suggested_radio_settings"]["entries"]

    def reset_subscribes(self):
        self.subscribe_contact = False
        self.subscribe_contact_message = False
        self.subscribe_canal_message = False
        self.start_receive = False
        self.subscribe_deco = False

    async def commande(self, fonction):
        """
        Exécute une commande radio en exclusivité.
        fonction : reçoit meshcore.commands et renvoie la coroutine à attendre.
        """
        async with self.radio_lock:
            if self.meshcore is None or not self.meshcore.is_connected:
                raise ConnectionError("Meshcore not connected")

            return await fonction(self.meshcore.commands)

    async def get_canaux(self):
        log.log("lancement get_canaux")
        resultat = await self.commande(lambda c: c.send_device_query())
        if resultat.type == EventType.ERROR:
            log.log("Erreur get_canaux : " + str(resultat.payload))
            raise RuntimeError(str(resultat.payload))

        max_canaux = resultat.payload.get("max_channels")
        if max_canaux is None:
            log.log("Le nombre maximum de canaux est indisponible")
            raise RuntimeError("nombre maximum de canaux indisponible")

        canaux = {}
        secret_empty = b'\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'

        for index_canal in range(max_canaux):
            resultat = await self.commande(lambda c: c.get_channel(index_canal))
            if resultat.type == EventType.ERROR:
                log.log("Erreur get_canaux : " + str(resultat.payload))
                raise RuntimeError(str(resultat.payload))
            #log.log(f"canal : {resultat}")
            if resultat.type != EventType.CHANNEL_INFO:
                continue

            canal = resultat.payload
            """
            exemple :
            'channel_idx': 0, 'channel_name': 'Public', 'channel_secret': b'\x8b3\x87\xe9\xc5\xcd\xeaj\xc9\xe5\xed\xba\xa1\x15\xcdr', 'channel_hash': '11'}
            """
            if canal["channel_secret"] == secret_empty:
                continue
            canal["channel_secret"] = canal["channel_secret"].hex()
            canaux[canal["channel_idx"]] = canal

        return canaux, max_canaux

    async def get_contacts(self, complet=False):
        log.log("lancement get_contacts")
        if complet:
            self.lastmod = 0

        resultat = await self.commande(lambda c: c.get_contacts(lastmod=self.lastmod))
        if resultat.type == EventType.ERROR:
            log.log("Erreur get_contacts : " + str(resultat.payload))
            raise RuntimeError(str(resultat.payload))
        self.lastmod = resultat.attributes["lastmod"]
        log.log(f"lastmod : {self.lastmod}")
        contacts = resultat.payload
        log.log(f"{len(contacts)} contacts trouvés")
        return contacts

    async def annoncer(self, est_tout_le_monde=True):
        log.log(f"lancement annoncer. Tout le monde : {est_tout_le_monde}")
        resultat = await self.commande(lambda c: c.send_advert(flood=est_tout_le_monde))
        if resultat.type == EventType.ERROR:
            log.log(f"Erreur annoncer : {resultat.payload}")
            raise RuntimeError(str(resultat.payload))
        return

    async def set_name(self, nom):
        log.log("lancement set_name")
        resultat = await self.commande(lambda c: c.set_name(nom))
        if resultat.type == EventType.ERROR:
            log.log("Erreur set_name : " + str(resultat.payload))
            raise RuntimeError(str(resultat.payload))
        contacts = resultat.payload
        log.log("nom changé")
        return

    async def set_freq(self, frequency, spreading_factor, bandwidth, coding_rate):
        log.log("lancement set_freq")
        resultat = await self.commande(lambda c: c.set_radio(frequency, bandwidth, spreading_factor, coding_rate))
        if resultat.type == EventType.ERROR:
            log.log("Erreur set_freq : " + str(resultat.payload))
            raise RuntimeError(str(resultat.payload))
        log.log("fréquence changée")
        return

    async def supprimer_contact(self, public_key):
        log.log("lancement supprimer_contact")
        resultat = await self.commande(lambda c: c.remove_contact(public_key))
        if resultat.type == EventType.ERROR:
            log.log("Erreur supprimer_contact : " + str(resultat.payload))
            raise RuntimeError(str(resultat.payload))
        log.log("contact supprimé")
        return

    async def set_manual_add_contacts(self, valeur:bool):
        log.log("lancement set_manual_add_contacts")
        resultat = await self.commande(lambda c: c.set_manual_add_contacts(valeur))
        if resultat.type == EventType.ERROR:
            log.log("Erreur set_manual_add_contacts : " + str(resultat.payload))
            raise RuntimeError(str(resultat.payload))
        log.log("valeur ajout contacts auto changée")
        return

    async def add_contact(self, contact_full_infos):
        log.log("lancement add_contact")
        resultat = await self.commande(lambda c: c.add_contact(contact_full_infos))
        if resultat.type == EventType.ERROR:
            log.log("Erreur add_contact : " + str(resultat.payload))
            raise RuntimeError(str(resultat.payload))
        log.log("contact ajouté")
        return

    async def creer_canal(self, nom:str, secret:bytes | None = None):
        log.log("lancement creer_canal")
        resultat = await self.commande(lambda c: c.send_device_query())
        if resultat.type == EventType.ERROR:
            log.log("Erreur get_canaux : " + str(resultat.payload))
            raise RuntimeError(str(resultat.payload))

        max_canaux = resultat.payload.get("max_channels")
        if max_canaux is None:
            log.log("Le nombre maximum de canaux est indisponible")
            raise RuntimeError("nombre maximum de canaux indisponible")

        secret_empty = b'\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'
        index_choisi = -1

        for index_canal in range(max_canaux):
            resultat = await self.commande(lambda c: c.get_channel(index_canal))
            if resultat.type == EventType.ERROR:
                log.log("Erreur creer_canal: " + str(resultat.payload))
                raise RuntimeError(str(resultat.payload))

            if resultat.type != EventType.CHANNEL_INFO:
                continue

            canal = resultat.payload
            # on vérifie les doublons
            if canal["channel_secret"] == secret or (len(canal["channel_name"]) > 0 and canal["channel_name"][0] == "#" and canal["channel_name"] == nom):
                raise RuntimeError("Doublon")

            if canal["channel_secret"] == secret_empty and index_choisi == -1:
                index_choisi = canal["channel_idx"]

        if index_choisi == -1:
            log.log("creer_canal : pas assez de place pour créer le canal")
            raise MemoryError("Pas assez de place")

        resultat = await self.commande(lambda c: c.set_channel(index_choisi, nom, secret))
        if resultat.type == EventType.ERROR:
            log.log("Erreur get_canaux : " + str(resultat.payload))
            raise RuntimeError(str(resultat.payload))

        log.log("canal ajouté")

        # on refait une requête pour récupérer les infos (surtout le secret dans le cas d'un canal hashtag
        resultat = await self.commande(lambda c: c.get_channel(index_choisi))
        if resultat.type == EventType.ERROR:
            log.log("Erreur creer_canal: " + str(resultat.payload))
            raise ValueError(str(resultat.payload))

        if resultat.type != EventType.CHANNEL_INFO:
            raise RuntimeError(str(resultat.payload))

        canal = resultat.payload
        nom = canal["channel_name"]
        secret = canal["channel_secret"]
        return {index_choisi: {"channel_idx": index_choisi, "channel_name": nom, "channel_secret": secret.hex()}}


    async def supprimer_canal(self, index_canal):
        log.log("lancement supprimer_canal")

        # on vérifie d'abord qu'on ne modifie pas public
        if index_canal == 0:
            raise ValueError("Tentative de suppression de Public")

        secret_empty = b'\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'
        resultat = await self.commande(lambda c: c.set_channel(index_canal, "", secret_empty))
        if resultat.type == EventType.ERROR:
            log.log("Erreur supprimer_canal : " + str(resultat.payload))
            raise RuntimeError(str(resultat.payload))

        log.log("canal supprimé")
        return

    async def send_contact_message(self, contact_full_infos, message):
        log.log("lancement send_contact_message")
        if self.trop_grand(message, self.limite_dm()):
            log.log("message trop grand")
            raise BufferError("Message trop grand")

        resultat = await self.commande(lambda c: c.send_msg(contact_full_infos["public_key"], message))
        if resultat.type == EventType.ERROR:
            log.log("Erreur send_contact_message : " + str(resultat.payload))
            raise RuntimeError(str(resultat.payload))
        log.log(f"message envoyé : {resultat.payload["expected_ack"]}")
        return resultat.payload["expected_ack"].hex()   # .hex() obligatoire pour se baser sur le code de on_ack (déjà sous forme de string)

    async def send_canal_message(self, full_infos, message):
        log.log("lancement send_canal_message")
        if self.trop_grand(message, self.limite_canal()):
            log.log("message trop grand")
            raise BufferError("Message trop grand")

        resultat = await self.commande(lambda c: c.send_chan_msg(full_infos["channel_idx"], message))
        if resultat.type == EventType.ERROR:
            log.log("Erreur send_canal_message : " + str(resultat.payload))
            raise RuntimeError(str(resultat.payload))

        log.log("message envoyé")

    def limite_dm(self):
        return MAX_TEXT_LEN

    def limite_canal(self):
        nom = self.meshcore.self_info["name"]
        return MAX_TEXT_LEN - len(nom.encode("utf-8")) - 2

    def trop_grand(self, texte, limite):
        return len(texte.encode("utf-8")) > limite

    def get_current_manual_contacts_option(self):
        if self.meshcore is None:
            return False
        return self.meshcore.self_info.get("manual_add_contacts")

    def get_current_name(self):
        if self.meshcore is None:
            return False
        return self.meshcore.self_info.get("name")

    def get_current_freq(self):
        if self.meshcore is None:
            return {"frequency":None, "spreading_factor":None, "bandwidth":None, "coding_rate":None}
        infos = self.meshcore.self_info
        return {"frequency":infos["radio_freq"], "spreading_factor":infos["radio_sf"], "bandwidth":infos["radio_bw"], "coding_rate":infos["radio_cr"]}

    def get_current_preset_index(self):
        current_freq = self.get_current_freq()
        if current_freq["frequency"] == None:
            return -1

        radio_presets = self.config["config"]["suggested_radio_settings"]["entries"]
        for index_preset in range(len(radio_presets)):
            preset = radio_presets[index_preset]

            if (math.isclose(float(preset["frequency"]), current_freq["frequency"])
            and math.isclose(int(preset["spreading_factor"]), current_freq["spreading_factor"])
            and math.isclose(float(preset["bandwidth"]), current_freq["bandwidth"])
            and math.isclose(int(preset["coding_rate"]), current_freq["coding_rate"])):
                return index_preset
        return -1

    async def scan_ble(self):
        log.log("Recherche d'appareils BLE...")
        try:
            appareils = await BleakScanner.discover()
        except:
            appareils = ["Une erreur est survenue"]
            resultat = ["Une erreur est survenue"]
            adresses = []


        if appareils != ["Une erreur est survenue"]:
            resultat = []
            adresses = []
            for appareil in appareils:
                resultat.append(appareil.name)
                adresses.append(appareil.address)
            log.log(f"{len(resultat)} appareils BLE trouvés")
        return {"type":"bluetooth", "appareils":resultat, "adresses":adresses}

    async def scan_usb(self):
        log.log("Recherche d'appareils USB...")
        ports = await asyncio.to_thread(serial.tools.list_ports.comports)
        resultat = []
        for port in ports:
            resultat.append(port.device)
        log.log(f"{len(resultat)} appareils USB trouvés")
        return {"type":"usb", "appareils":resultat, "adresses":resultat}

    async def on_new_contact(self, event):
        # exécuté seulement lorsqu'un nouvel appareil est découvert (mais pas ajouté automatiquement)
        log.log("new contact : " + str(event.payload))
        contact = event.payload

        if self.handle_screen is None:
            return
        self.handle_screen.post_message(PendingMaj([contact]))


    async def on_advertisement(self, event):
        # exécuté seulement lorsqu'un contact (ajouté maintenant ou avant) émet une annonce
        log.log(f"advertisement par : {event.payload["public_key"]}")
        try:
            contacts = await self.get_contacts()  # nouveaux contacts depuis le dernier get_contacts
            #log.log("contacts : " + str(contacts))
        except (ConnectionError, RuntimeError):
            log.log("Erreur lors de la récupération des contacts")
            if self.handle_screen is None:
                return
            self.handle_screen.app.notify(
                "Une erreur est survenue lors de la récupération des contacts.",
                title="Meshcore", severity="error", timeout=5)
            return

        if self.handle_screen is None:
            return
        self.handle_screen.post_message(ContactsMaj(contacts))

    def get_contact_by_key_prefix(self, prefix):
        # fonction personnalisée qui fait pareil que la fonction meshcore du même nom,
        # mais qui vérifie aussi les ambiguités
        liste_contacts = []
        for contact in self.meshcore.contacts.keys():
            if contact.startswith(prefix):
                liste_contacts.append(self.meshcore.contacts[contact])
        return liste_contacts

    async def on_contact_message(self, event):
        log.log(f"contact_message par : {event.payload["pubkey_prefix"]} (public_key incomplète):")
        prefixe_key = event.payload["pubkey_prefix"]    # la clé publique n'est pas entière
        contact = self.get_contact_by_key_prefix(prefixe_key)
        log.log(f"contact : {contact}")
        if not contact:
            # contacts pas encore chargés ou contact récent : on recharge la liste
            try:
                await self.commande(lambda c: c.get_contacts())
            except ConnectionError:
                pass
            contact = self.get_contact_by_key_prefix(prefixe_key)
            if not contact:
                log.log("Erreur on_contact_message : le contact n'a pas été identifié")

        #nom = contact["adv_name"]
        #log.log(f"message de {nom} : {event.payload['text']}")
        if self.handle_screen is None:
            return
        self.handle_screen.post_message(ContactMessage(event.payload, contact))

    async def on_ack(self, event):
        code = event.payload.get("code")

        if code and self.handle_screen is not None:
            self.handle_screen.post_message(Ack(code))

    async def on_channel_message(self, event):
        log.log(f"channel_message")
        index_channel = event.payload.get("channel_idx")  # la clé publique n'est pas entière
        type_message = event.payload.get("txt_type")
        if type_message not in [0, 2]:  # plain text = 0 et signed plain text = 2
            # on ne fait rien, car on ne gère pas les messages de type cli
            return

        if self.handle_screen is None:
            return
        self.handle_screen.post_message(CanalMessage(event.payload))

    async def init_subscribers_contact(self):
        """
        await self.meshcore.ensure_contacts()   # premier chargement des contacts
        self.current_contacts = set(self.meshcore.contacts.keys())
        self.meshcore.auto_update_contacts = True   # activation de la mise à jour automatique des contacts
        self.new_contact = self.meshcore.subscribe(EventType.NEW_CONTACT, self.on_new_contact)
        """
        if self.subscribe_contact:
            return
        self.subscribe_contact = True

        self.subscribe_contact = self.meshcore.subscribe(EventType.NEW_CONTACT, self.on_new_contact)
        self.subscribe_advertisement = self.meshcore.subscribe(EventType.ADVERTISEMENT, self.on_advertisement)

    async def init_subscribers_contact_message(self):
        if self.subscribe_contact_message:
            return
        self.subscribe_contact_message = True

        self.subscribe_contact_message = self.meshcore.subscribe(EventType.CONTACT_MSG_RECV, self.on_contact_message)
        self.subscribe_ack = self.meshcore.subscribe(EventType.ACK, self.on_ack)

    async def init_subscribers_canal_message(self):
        if self.subscribe_canal_message:
            return
        self.subscribe_canal_message = True

        self.subscribe_channel_message = self.meshcore.subscribe(EventType.CHANNEL_MSG_RECV, self.on_channel_message)

    async def start_receive_messages(self):
        if self.start_receive:
            return
        self.start_receive = True
        await self.meshcore.start_auto_message_fetching()

    # TODO mettre un return None si déjà connecté (à faire après fonction déconnexion (qui doit mettre self.meshcore = None))
    async def se_connecter_usb(self, nom_appareil):
        try:
            self.meshcore = await MeshCore.create_serial(nom_appareil)
            if self.meshcore is not None:
                self.adresse_appareil = nom_appareil
                self.pin_appareil = None
                self.type_connexion = 1
                self.lastmod = 0
                self.reset_subscribes()
                await self.init_subscribers_connexion()
        except Exception as e:
            log.log(f"{e}")
            raise
        return self.meshcore

    async def se_connecter_ble(self, nom_appareil, pin_appareil):
        if pin_appareil == "":
            pin_appareil = None
        #await asyncio.to_thread(self.appairer_ble, nom_appareil, pin_appareil)
        try:
            self.meshcore = await MeshCore.create_ble(address=nom_appareil, pin=pin_appareil)
            if self.meshcore is not None:
                self.adresse_appareil = nom_appareil
                self.pin_appareil = pin_appareil
                self.type_connexion = 0
                self.lastmod = 0
                self.reset_subscribes()
                await self.init_subscribers_connexion()
        except Exception as e:
            log.log(f"{e}")
            raise
        return self.meshcore


    async def init_subscribers_connexion(self):
        if self.subscribe_deco:
            return
        self.subscribe_deco = True
        self.subscribe_deconnexion = self.meshcore.subscribe(EventType.DISCONNECTED, self.on_deconnexion)

    async def on_deconnexion(self, event):
        if event.payload.get("reason") == "manual_disconnect":
            return
        mc, self.meshcore = self.meshcore, None
        if self.handle_screen is not None:
            app = self.handle_screen.app
            await app.switch_mode("SelectionAppareil")
            app.notify("Compagnon déconnecté", title="Meshcore", severity="error", timeout=3)

    async def se_deconnecter(self):
        mc, self.meshcore = self.meshcore, None
        if mc is not None:
            await mc.disconnect()

    def appairer_ble(self, adresse, pin):
        PROMPT = r"\[[^\]\r\n]+\][>#]"
        bt = pexpect.spawn(
            "bluetoothctl",
            encoding="utf-8",
            timeout=20
        )

        log.log("lancement de l'appairage")

        try:
            bt.expect(PROMPT)

            # Activation Bluetooth
            log.log("power on")
            bt.sendline("power on")
            bt.expect("(?i)succeeded")

            # Configuration de l'agent
            log.log("agent KeyboardDisplay")
            bt.sendline("agent KeyboardDisplay")
            bt.expect("(?i)registered")

            log.log("default-agent")
            bt.sendline("default-agent")
            bt.expect("(?i)successful")

            # Vérification de l'appairage existant
            log.log(f"info {adresse}")
            bt.sendline(f"info {adresse}")
            bt.expect("(?i)AdvertisingFlags")

            log.log("bt.before : " + str(bt.before))
            if "Paired: yes" in bt.before:
                # Appareil déjà appairé
                log.log("Appareil déjà appairé")
            else:
                # Appairage
                log.log(f"pair {adresse}")
                bt.sendline(f"pair {adresse}")

                while True:
                    resultat = bt.expect([
                        r"(?i)enter pin code",
                        r"(?i)enter passkey",
                        r"(?i)pairing successful",
                        r"(?i)failed to pair",
                    ])

                    if resultat in (0, 1):
                        # Envoi du PIN
                        log.log("Envoi du pin")
                        if pin == None:
                            bt.sendline("")
                        else:
                            bt.sendline(str(pin))

                    elif resultat == 2:
                        # Appairage réussi
                        log.log("Appairage réussi")
                        break

            # Autorisation permanente
            log.log(f"trust {adresse}")
            bt.sendline(f"trust {adresse}")
            bt.expect(PROMPT)
        except:
            pass
        finally:
            log.log("Fermeture")
            bt.sendline(f"disconnect {adresse}")
            bt.expect(r"(?i)Successful")
            bt.sendline("quit")
            bt.close()


meshcore_manager = MeshcoreManager()

async def test():
    """
    manager = MeshcoreManager()
    liste = await manager.scan_ble()
    liste_appareils = liste["appareils"]
    liste_adresses = liste["adresses"]
    i = -1
    for appareil in liste_appareils:
        i+=1
        if "IG2I" in str(appareil):
            time.sleep(5)
            print(liste_adresses[i])
            await MeshCore.create_ble(address=liste_adresses[i], pin="123456")
    """
    manager = MeshcoreManager()
    await MeshCore.create_serial("/dev/ttyACM0")


if __name__ == '__main__':
    # tests zone
    #MeshcoreManager().appairer_ble("E7:08:A7:5D:47:28", "123456")
    #truc = asyncio.run(MeshcoreManager().scan_ble())
    #print(truc)
    asyncio.run(test())