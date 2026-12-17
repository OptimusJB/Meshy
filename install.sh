#!/usr/bin/env bash
# Installe (ou réinstalle) MeshyFlasher avec pipx.
# Usage, depuis le dossier du projet (clé USB comprise) :  bash install.sh
set -euo pipefail

SRC="$(cd "$(dirname "$0")" && pwd)"
OS="$(uname -s)"

say() { printf '\n==> %s\n' "$1"; }

say "Vérification de Python"
if ! command -v python3 >/dev/null; then
    echo "Python 3 est introuvable."
    [ "$OS" = "Linux" ] && echo "  sudo apt install python3" || echo "  brew install python"
    exit 1
fi
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
    echo "Python $(python3 -V | cut -d' ' -f2) est trop ancien : il faut 3.10 ou plus."
    echo "Sur Raspberry Pi, utilisez Raspberry Pi OS Bookworm (ou plus récent)."
    exit 1
fi
echo "    $(python3 -V)"

say "Vérification de pipx"
if ! command -v pipx >/dev/null; then
    if [ "$OS" = "Linux" ] && command -v apt-get >/dev/null; then
        echo "    Installation de pipx (mot de passe sudo demandé)..."
        sudo apt-get update -qq
        sudo apt-get install -y pipx
    elif [ "$OS" = "Darwin" ] && command -v brew >/dev/null; then
        brew install pipx
    else
        echo "Installez pipx : https://pipx.pypa.io/stable/installation/"
        exit 1
    fi
fi
pipx ensurepath >/dev/null 2>&1 || true
echo "    $(pipx --version 2>/dev/null | head -1)"

say "Installation de MeshyFlasher depuis $SRC"
# Copie des sources dans un dossier temporaire : évite d'écrire sur la clé USB
# et ignore un éventuel .venv / cache copié avec le projet.
BUILD="$(mktemp -d)"
trap 'rm -rf "$BUILD"' EXIT
cp -R "$SRC/meshyflasher" "$SRC/pyproject.toml" "$BUILD/"
find "$BUILD" -name '__pycache__' -prune -exec rm -rf {} +
pipx install --force "$BUILD"

if [ "$OS" = "Linux" ]; then
    say "Accès aux ports série"
    if id -nG "$USER" | grep -qw dialout; then
        echo "    $USER fait déjà partie du groupe dialout."
    else
        echo "    Ajout de $USER au groupe dialout (mot de passe sudo demandé)..."
        sudo usermod -aG dialout "$USER"
        NEED_RELOGIN=1
    fi
fi

cat <<'EOF'

Installation terminée. Pour lancer MeshyFlasher :

    meshyflasher
EOF
if [ "${NEED_RELOGIN:-0}" = 1 ]; then
    cat <<'EOF'

IMPORTANT : redémarrez le Raspberry Pi (ou déconnectez-vous puis reconnectez-vous)
pour que l'accès aux ports série soit pris en compte.
EOF
elif ! command -v meshyflasher >/dev/null; then
    echo
    echo "Si la commande est introuvable, ouvrez un nouveau terminal (le PATH vient d'être mis à jour)."
fi
