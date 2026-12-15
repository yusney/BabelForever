#!/usr/bin/env bash
# Phase 0 (Linux/X11): pastes UTF-8 text through the clipboard into the BabelProbe receiver.
# Usage: ./pegar.sh                       -> paste test text with accents
#        ./pegar.sh WHISPER <name>         -> also ask the addon to SendChatMessage to <name>
set -euo pipefail

for t in xdotool xclip; do command -v "$t" >/dev/null || { echo "Falta $t: sudo apt install $t"; exit 1; }; done

TEXT="Hola ñ áéíóú ¿¡ pegado 123"
if [ $# -ge 2 ]; then
  TEXT="SEND|$1|$2|prueba BabelForever ñ á"
fi

WIN="$(xdotool search --onlyvisible --name '^World of Warcraft$' | tail -1)"
[ -n "$WIN" ] || { echo "No encuentro la ventana del juego."; exit 1; }

printf '%s' "$TEXT" | xclip -selection clipboard >/dev/null 2>&1
echo "Portapapeles: $TEXT"
echo "Activando el juego y abriendo el receptor..."
xdotool windowactivate --sync "$WIN"
sleep 0.5
xdotool key --clearmodifiers Return
sleep 0.3
xdotool type --clearmodifiers --delay 30 "/probe recv"
xdotool key --clearmodifiers Return
sleep 0.5
xdotool key --clearmodifiers ctrl+v
sleep 0.3
xdotool key --clearmodifiers Return
echo "Listo. Revisa en el chat las líneas RECIBIDO (receptor) y BYTES."
