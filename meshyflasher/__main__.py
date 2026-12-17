import argparse
import os

import questionary
from questionary import Choice
from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, DownloadColumn, Progress, TransferSpeedColumn
from rich.table import Table

from . import __version__, cartes
from .catalog import download, load_catalog
from .config import (
    ERASE_WARNING, ESP32_BOOT_TIP, FIRMWARE_TYPES, MODE_FAILURE_TIP, MODE_FILES, MODE_SUMMARY,
    MODES, PERMISSION_HELP, RST_TIP, SUPPORTED_PLATFORMS, USAGES,
)

console = Console()


def human_size(n):
    if n < 1024 * 1024:
        return f"{n / 1024:.0f} Ko"
    return f"{n / 1024 / 1024:.2f} Mo"


def choose_port():
    ports = cartes.list_serial_ports()
    if not ports:
        console.print("[yellow]Aucune carte trouvée. Est-elle branchée avec un câble de données ?[/]")
        return None

    if len(ports) == 1:
        port = ports[0]
    else:
        choices = [Choice(f"{p.device}  ({p.description})", value=p) for p in ports]
        port = questionary.select("Quel port ?", choices=choices).ask()
        if port is None:
            return None

    console.print(f"Port : [bold]{port.device}[/] ({port.description})")
    if not port.accessible():
        console.print(f"[red]{PERMISSION_HELP}[/]")
        return None
    return port


def read_esp32(port):
    with console.status(f"Identification de la carte sur {port.device}..."):
        try:
            return cartes.read_chip_info(port.device)
        except RuntimeError as e:
            console.print(f"[red]Impossible de joindre la carte :[/]\n{e}\n{ESP32_BOOT_TIP}")
            return None


def select_build(platforms):
    """Fait choisir type, version, carte et variante."""
    with console.status("Chargement du catalogue MeshCore..."):
        try:
            catalog = load_catalog()
        except Exception as e:
            console.print(f"[red]Impossible de charger le catalogue :[/] {e}")
            return None

    choices = [Choice(label, value=key) for key, label in FIRMWARE_TYPES.items() if key in catalog]
    fw_type = questionary.select("Type de firmware ?", choices=choices).ask()
    if fw_type is None:
        return None

    choices = []
    for i, r in enumerate(catalog[fw_type]):
        label = f"v{r.version}  ({r.date})"
        if r.prerelease:
            label += "  [pré-version]"
        if i == 0:
            label += "  (dernière)"
        choices.append(Choice(label, value=r))
    release = questionary.select("Version ?", choices=choices).ask()
    if release is None:
        return None

    builds = release.builds_for(platforms)
    boards = sorted({b.board for b in builds}, key=str.lower)
    if not boards:
        console.print("[yellow]Aucune carte compatible dans cette version.[/]")
        return None
    board = questionary.select(
        f"Carte ? ({len(boards)} disponibles, tapez pour filtrer)",
        choices=boards,
        use_search_filter=True,
        use_jk_keys=False,
    ).ask()
    if board is None:
        return None

    variants = sorted([b for b in builds if b.board == board], key=lambda b: b.role)
    if len(variants) == 1:
        build = variants[0]
    else:
        choices = [Choice(b.role_label(), value=b) for b in variants]
        build = questionary.select("Variante ?", choices=choices).ask()
        if build is None:
            return None
    return release, build


def download_files(release, files):
    """Télécharge les fichiers (ou les reprend du cache). Renvoie None en cas d'échec."""
    paths = []
    try:
        for f in files:
            with Progress(
                "[progress.description]{task.description}", BarColumn(), DownloadColumn(),
                TransferSpeedColumn(), console=console, transient=True,
            ) as progress:
                task = progress.add_task(f.name, total=f.size)
                paths.append(download(f, release.tag, lambda n: progress.advance(task, n)))
            console.print(f"  [green]OK[/] {f.name} (SHA-256 vérifié)")
    except Exception as e:
        console.print(f"[red]Échec du téléchargement :[/] {e}")
        return None
    return paths


def confirm_flash(rows, warning=None):
    body = "\n".join(f"{key:<10} : {value}" for key, value in rows.items())
    console.print(Panel(body, title="Récapitulatif", border_style="red" if warning else "cyan"))
    if warning:
        console.print(f"[red]{warning}[/]")
    if questionary.confirm("Lancer le flashage ?", default=False).ask():
        console.print()
        return True
    console.print("Annulé.")
    return False


def run_flash(mode, port, paths):
    """Lance le flashage. Renvoie True si tout s'est bien passé."""
    if mode == "full":
        return cartes.flash_full(port.device, paths[0]) == 0
    if mode == "update":
        return cartes.flash_update(port.device, paths[1], paths[0]) == 0

    if mode == "dfu":
        with console.status("Redémarrage de la carte en mode bootloader..."):
            boot_port = cartes.enter_bootloader(port.device)
        if boot_port is None:
            console.print("[red]La carte n'est pas passée en mode bootloader.[/]")
            return False
        return cartes.flash_dfu(boot_port, paths[0]) == 0

    drive = cartes.find_uf2_drive()
    if drive is None:
        console.print(
            "[bold]Appuyez maintenant deux fois rapidement sur le bouton RESET de la carte.[/]\n"
            "Un lecteur USB doit apparaître (j'attends 60 secondes)."
        )
        with console.status("En attente du lecteur USB du bootloader..."):
            drive = cartes.find_uf2_drive(timeout=60)
    if drive is None:
        console.print("[red]Aucun lecteur UF2 trouvé.[/]")
        return False
    with console.status(f"Copie sur {drive}..."):
        cartes.flash_uf2(drive, paths[0])
    console.print(f"Fichier copié sur {drive} (le lecteur disparaît, c'est normal).")
    return True


def flash_firmware():
    port = choose_port()
    if port is None:
        return

    platform = "nrf52" if port.is_nrf52 else "esp32"
    info = None
    if platform == "esp32":
        info = read_esp32(port)
        if info is None:
            return
        board_desc = f"{info.chip} (MAC {info.mac})"
        console.print(f"Carte : [bold]{info.chip}[/], flash {info.flash_size}, MAC {info.mac}\n")
    else:
        board_desc = port.description
        console.print(f"Carte : [bold]{board_desc}[/]\n")

    selection = select_build({platform})
    if selection is None:
        return
    release, build = selection

    choices = [Choice(label, value=key) for key, label in MODES[platform]]
    mode = questionary.select("Comment flasher ?", choices=choices).ask()
    if mode is None:
        return

    files = build.by_kind()
    wanted = [files.get(kind) for kind in MODE_FILES[mode]]
    if None in wanted:
        console.print("[red]Le fichier nécessaire à ce mode est absent de la release.[/]")
        return
    paths = download_files(release, wanted)
    if paths is None:
        return
    image = paths[-1]

    if info is not None:
        target = cartes.image_chip(image)
        if target and info.family and target != info.family:
            console.print(
                f"[red]Ce firmware est prévu pour un {target}, mais la carte est un {info.family}. "
                "Flashage annulé.[/]"
            )
            return

    rows = {
        "Port": port.device,
        "Carte": board_desc,
        "Firmware": f"{build.board} / {build.role_label()} / v{release.version}",
        "Fichier": image.name,
        "Mode": MODE_SUMMARY[mode],
    }
    if not confirm_flash(rows, ERASE_WARNING if mode == "full" else None):
        return

    ok = run_flash(mode, port, paths)
    console.print()
    if ok:
        message = "Flashage terminé. La carte redémarre sur le nouveau firmware."
        if not port.is_nrf52:
            message += " " + RST_TIP
        console.print(f"[bold green]OK[/] {message}")
    else:
        console.print(f"[red]ERREUR : échec du flashage.\n{MODE_FAILURE_TIP[mode]}[/]")


def show_board_info():
    port = choose_port()
    if port is None:
        return

    rows = {"Nom USB": port.description}
    if port.is_nrf52:
        rows["Famille"] = "nRF52 (bootloader Adafruit)"
    else:
        info = read_esp32(port)
        if info is None:
            return
        rows["Puce"] = info.chip or "?"
        rows["Fonctions"] = info.features or "?"
        rows["MAC"] = info.mac or "?"
        rows["Flash"] = info.flash_size or "?"

    table = Table(title=f"Carte sur {port.device}", show_header=False)
    for key, value in rows.items():
        table.add_row(key, value)
    console.print(table)


def download_ahead():
    selection = select_build(SUPPORTED_PLATFORMS)
    if selection is None:
        return
    release, build = selection

    table = Table(title=f"{build.board} / {build.role_label()} / v{release.version} ({build.platform()})")
    table.add_column("Fichier")
    table.add_column("Usage")
    table.add_column("Taille", justify="right")
    for f in sorted(build.files, key=lambda f: f.name):
        table.add_row(f.name, USAGES.get(f.kind(), f.kind()), human_size(f.size))
    console.print(table)

    if questionary.confirm("Télécharger ces fichiers dans le cache ?", default=True).ask():
        download_files(release, build.files)


ACTIONS = {
    "Flasher un firmware": flash_firmware,
    "Infos sur la carte branchée": show_board_info,
    "Télécharger des firmwares à l'avance": download_ahead,
}


def main():
    parser = argparse.ArgumentParser(prog="meshyflasher", description="Flasheur de firmwares MeshCore")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.parse_args()

    # Évite l'avertissement "cursor position requests (CPR)" dans certains terminaux.
    os.environ.setdefault("PROMPT_TOOLKIT_NO_CPR", "1")

    console.print(f"[bold cyan]MeshyFlasher[/] v{__version__}\n")
    while True:
        choice = questionary.select("Que voulez-vous faire ?", choices=list(ACTIONS) + ["Quitter"]).ask()
        if choice is None or choice == "Quitter":
            break
        try:
            ACTIONS[choice]()
        except KeyboardInterrupt:
            console.print("\n[yellow]Interrompu.[/]")
        console.print()


if __name__ == "__main__":
    main()
