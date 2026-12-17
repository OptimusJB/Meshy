"""Réglages et textes de MeshyFlasher."""

# --- Catalogue MeshCore

API_URL = "https://api.github.com/repos/meshcore-dev/MeshCore/releases"
RELEASES_TTL = 3600  # secondes avant de redemander la liste des releases à GitHub

FIRMWARE_TYPES = {"companion": "Companion", "repeater": "Repeater", "room-server": "Room server"}
SUPPORTED_PLATFORMS = {"esp32", "nrf52"}
ROLE_LABELS = {
    "companion_radio_ble": "Companion Bluetooth (BLE)",
    "companion_radio_usb": "Companion USB",
    "companion_radio_wifi": "Companion WiFi",
    "repeater": "Repeater",
    "room_server": "Room server",
}

# --- Cartes

# Vendor IDs USB des cartes nRF52 : Adafruit, Nordic, Seeed (les XIAO ESP32 ont le VID Espressif)
NRF52_VIDS = {0x239A, 0x1915, 0x2886}

# Identifiant de puce dans l'en-tête des images ESP (octets 12 et 13)
CHIP_IDS = {0: "ESP32", 2: "ESP32-S2", 5: "ESP32-C3", 9: "ESP32-S3", 12: "ESP32-C2", 13: "ESP32-C6", 16: "ESP32-H2"}
PARTITION_TABLE_OFFSET = 0x8000
DEFAULT_APP_OFFSET = 0x10000

# --- Modes de flashage

# Modes proposés pour chaque famille : (clé, libellé du menu)
MODES = {
    "esp32": [
        ("update", "Mise à jour : garde les réglages, les contacts et l'identité du nœud"),
        ("full", "Installation complète : EFFACE toute la carte (première installation, "
                 "changement de type de firmware, carte qui ne démarre plus)"),
    ],
    "nrf52": [
        ("dfu", "Port série (DFU) : automatique, recommandé"),
        ("uf2", "Lecteur USB (UF2) : secours si le DFU échoue"),
    ],
}
# Fichiers nécessaires à chaque mode. Le fichier merged sert aussi pour la mise à jour :
# on y lit la table de partitions.
MODE_FILES = {
    "full": ["esp32-complet"],
    "update": ["esp32-complet", "esp32-mise-a-jour"],
    "dfu": ["nrf52-dfu"],
    "uf2": ["uf2"],
}
MODE_SUMMARY = {
    "full": "[bold red]INSTALLATION COMPLÈTE (effacement total)[/]",
    "update": "Mise à jour",
    "dfu": "DFU série (les réglages sont conservés)",
    "uf2": "Copie UF2 (les réglages sont conservés)",
}
USAGES = {
    "esp32-complet": "Installation complète (effacement, à 0x0)",
    "esp32-mise-a-jour": "Mise à jour (garde les réglages)",
    "nrf52-dfu": "Paquet DFU série (garde les réglages)",
    "uf2": "Copie sur le lecteur USB du bootloader (secours)",
}

# --- Messages

ESP32_BOOT_TIP = (
    "Astuce : passez la carte en mode bootloader (maintenez BOOT/PRG, appuyez sur RST, "
    "relâchez BOOT), puis réessayez."
)
NRF52_BOOT_TIP = (
    "Astuce : appuyez deux fois rapidement sur RESET. La LED se met à clignoter doucement et "
    "un lecteur USB apparaît : la carte est alors en bootloader. Réessayez."
)
MODE_FAILURE_TIP = {
    "full": ESP32_BOOT_TIP,
    "update": ESP32_BOOT_TIP + "\nSi la carte ne démarre plus, refaites une installation complète.",
    "dfu": NRF52_BOOT_TIP + "\nVous pouvez aussi réessayer avec la méthode Lecteur USB (UF2).",
    "uf2": NRF52_BOOT_TIP,
}
ERASE_WARNING = "Tout le contenu de la carte sera effacé : réglages, contacts, messages et clé d'identité du nœud."
RST_TIP = "Si l'écran reste éteint, appuyez une fois sur RST."
PERMISSION_HELP = (
    "Vous n'avez pas le droit d'accéder à ce port série.\n"
    "Sous Linux / Raspberry Pi OS, ajoutez votre utilisateur au groupe dialout :\n"
    "    sudo usermod -aG dialout $USER\n"
    "puis déconnectez-vous et reconnectez-vous (ou redémarrez)."
)
