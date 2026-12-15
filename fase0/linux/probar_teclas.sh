#!/usr/bin/env bash
# Phase 0 (Linux/X11): checks that xdotool can type into the WoW chat box.
# Requires the BabelProbe addon enabled in the game.
set -euo pipefail

command -v xdotool >/dev/null || { echo "Falta xdotool: sudo apt install xdotool"; exit 1; }
echo "Sesion: ${XDG_SESSION_TYPE:-desconocida}"
echo "Tienes 5 segundos para hacer clic en la ventana del juego (sin abrir el chat)..."
sleep 5

WIN_NAME="$(xdotool getactivewindow getwindowname 2>/dev/null || echo '?')"
echo "Ventana activa: $WIN_NAME"

type_line() {
  xdotool key --clearmodifiers Return
  sleep 0.3
  xdotool type --clearmodifiers --delay 40 "$1"
  sleep 0.2
  xdotool key --clearmodifiers Return
  sleep 0.8
}

type_line "/probe xdotool ascii ok 123"
type_line "/probe xdotool no ascii: ñ á é ¿ ¡"
echo "Listo. Revisa en el chat las lineas RECIBIDO y BYTES de BabelProbe."
