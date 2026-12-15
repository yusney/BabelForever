#!/usr/bin/env bash
# BabelForever installer for Linux (phase 5 S2).
# Copies the addon into the game, installs the program for this user and creates the config file.
# Usage: ./instalar.sh [--juego <carpeta _forever_>] [--servicio]
set -eu

ROOT=$(cd "$(dirname "$0")" && pwd)
DATA="$HOME/.local/share/babelforever"
BIN="$HOME/.local/bin"
CONFIG_BASE=${XDG_CONFIG_HOME:-$HOME/.config}   # same base as the program and systemd use
CONFIG_DIR="$CONFIG_BASE/babelforever"
SYSTEMCTL=${SYSTEMCTL:-systemctl}
GAME=""
SERVICE=0

say() { printf '%s\n' "$*"; }
fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }

while [ $# -gt 0 ]; do
  case "$1" in
    --juego) [ $# -ge 2 ] || fail "falta la carpeta después de --juego."; GAME=$2; shift 2 ;;
    --servicio) SERVICE=1; shift ;;
    -h|--help|--ayuda)
      say "Uso: ./instalar.sh [--juego <carpeta _forever_>] [--servicio]"
      say "  --juego     carpeta del juego, la que termina en _forever_ (si no la encuentro sola)"
      say "  --servicio  abre BabelForever solo al iniciar sesión (servicio de systemd)"
      exit 0 ;;
    *) fail "opción desconocida: $1 (usa --ayuda)" ;;
  esac
done

say "== BabelForever: instalación =="

# 1. Requirements. Never runs sudo: it prints the command for the user.
missing=()
python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null \
  || fail "hace falta Python 3.11 o más nuevo (tienes: $(python3 --version 2>&1 || echo ninguno))."
python3 -c 'import PIL' 2>/dev/null || missing+=(python3-pil)
python3 -c 'import tkinter' 2>/dev/null || missing+=(python3-tk)
command -v xdotool >/dev/null 2>&1 || missing+=(xdotool)
command -v xclip >/dev/null 2>&1 || missing+=(xclip)
if [ ${#missing[@]} -gt 0 ]; then
  say "Faltan programas. Instálalos y vuelve a ejecutar ./instalar.sh:"
  say "  sudo apt install ${missing[*]}"
  exit 1
fi
if [ "${XDG_SESSION_TYPE:-}" = "wayland" ]; then
  say "Aviso: estás en una sesión Wayland, que no está admitida. Entra en la sesión «Xorg» o «X11»."
fi
say "✓ Requisitos: Python 3.11+, Pillow, Tkinter, xdotool y xclip."

# 2. Game folder: the one that ends in _forever_.
looks_like_game() { [ -d "$1" ] && { [ "$(basename "$1")" = "_forever_" ] || [ -d "$1/Interface" ]; }; }

if [ -z "$GAME" ]; then
  say "Buscando la carpeta del juego..."
  roots=${BABELFOREVER_BUSCAR_EN:-"$HOME/Games:$HOME/.wine:$HOME/.steam/steam/steamapps/compatdata:$HOME/.local/share/Steam/steamapps/compatdata:/media/$USER:/run/media/$USER:/mnt"}
  found=()
  IFS=':' read -r -a root_list <<<"$roots"
  for root in "${root_list[@]}"; do
    [ -d "$root" ] || continue
    while IFS= read -r dir; do
      found+=("$dir")
    done < <(find "$root" -maxdepth 7 -type d -name _forever_ -path '*World of Warcraft*' 2>/dev/null)
  done
  # The same install can be reached through two roots (e.g. ~/.steam/steam is a symlink): keep real paths once.
  if [ ${#found[@]} -gt 0 ]; then
    mapfile -t found < <(for dir in "${found[@]}"; do (cd "$dir" && pwd -P); done | sort -u)
  fi
  if [ ${#found[@]} -eq 0 ]; then
    fail "no encuentro la carpeta del juego. Dímela así: ./instalar.sh --juego \"/ruta/World of Warcraft/_forever_\""
  fi
  if [ ${#found[@]} -gt 1 ]; then
    say "Encontré varias carpetas del juego:"
    printf '  %s\n' "${found[@]}"
    fail "elige una así: ./instalar.sh --juego \"<carpeta>\""
  fi
  GAME=${found[0]}
fi
GAME=$(cd "$GAME" 2>/dev/null && pwd) || fail "no existe la carpeta $GAME."
looks_like_game "$GAME" || fail "$GAME no parece la carpeta del juego (debe terminar en _forever_)."
say "✓ Juego: $GAME"

# 3. Addon: replace the whole folder so files removed in a new version do not stay behind.
ADDONS="$GAME/Interface/AddOns"
mkdir -p "$ADDONS"
rm -rf "$ADDONS/BabelForever"
cp -r "$ROOT/addon/BabelForever" "$ADDONS/BabelForever"
say "✓ Addon copiado en $ADDONS/BabelForever"

# 4. Program for this user, without Python caches.
mkdir -p "$DATA" "$BIN" "$CONFIG_DIR" "$HOME/.local/share/applications"
chmod 700 "$CONFIG_DIR"
rm -rf "$DATA/babelforever"
cp -r "$ROOT/app/babelforever" "$DATA/babelforever"
find "$DATA" -name __pycache__ -prune -exec rm -rf {} +
cat >"$BIN/babelforever" <<EOF
#!/bin/sh
# BabelForever launcher (written by instalar.sh).
PYTHONPATH="$DATA" exec python3 -m babelforever "\$@"
EOF
chmod +x "$BIN/babelforever"
cat >"$HOME/.local/share/applications/babelforever.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=BabelForever
Comment=Traductor de chat para WoW Forever
Exec="$BIN/babelforever" ventana
Terminal=false
Categories=Game;Utility;
EOF
printf '%s\n' "$GAME" >"$CONFIG_DIR/juego"
say "✓ Programa instalado: orden babelforever y entrada en el menú de aplicaciones."
case ":$PATH:" in
  *":$BIN:"*) ;;
  *) say "Aviso: $BIN no está en tu PATH. Cierra y abre la terminal, o usa $BIN/babelforever." ;;
esac

# 5. Config file: created once, never overwritten (it holds the API key).
"$BIN/babelforever" crear-config

# 6. Optional: start with the graphical session.
if [ "$SERVICE" -eq 1 ]; then
  mkdir -p "$CONFIG_BASE/systemd/user"
  cat >"$CONFIG_BASE/systemd/user/babelforever.service" <<EOF
[Unit]
Description=BabelForever, traductor de chat para WoW Forever
PartOf=graphical-session.target
After=graphical-session.target

[Service]
ExecStart="$BIN/babelforever" ventana
Restart=on-failure

[Install]
WantedBy=graphical-session.target
EOF
  # Needs the desktop session (DISPLAY): without it, warn and keep everything else installed.
  if "$SYSTEMCTL" --user daemon-reload && "$SYSTEMCTL" --user enable --now babelforever.service; then
    say "✓ Servicio creado: BabelForever se abrirá solo al iniciar sesión."
  else
    say "Aviso: no pude activar el servicio (¿estás fuera del escritorio, por SSH?). El resto quedó instalado."
    say "  Actívalo desde el escritorio con: systemctl --user enable --now babelforever.service"
  fi
fi

say ""
say "Listo. Siguientes pasos:"
say "  1. Si no lo hiciste, pega tu clave de Groq en $CONFIG_DIR/config.toml (línea key = \"...\")."
say "  2. Comprueba que todo está bien con: babelforever diagnostico"
say "  3. Abre el programa (babelforever o desde el menú) y entra al juego."
