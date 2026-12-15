#!/usr/bin/env bash
# instalar.sh tests (phase 5 S2) in a throw-away HOME and game folder.
# Run from the repository root: bash tests/sh/test_instalar.sh
set -u
# Default-path checks expect ~/.config: drop any XDG_CONFIG_HOME from the caller (CI runners set one).
unset XDG_CONFIG_HOME

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
SCRATCH=$(mktemp -d)
trap 'rm -rf "$SCRATCH"' EXIT
failures=0
total=0

check() { # name, condition result (0 = pass)
  total=$((total + 1))
  if [ "$2" -ne 0 ]; then
    failures=$((failures + 1))
    echo "FAIL $1"
  fi
}

run_installer() { # HOME and search roots isolated; systemctl replaced by a recorder
  HOME="$SCRATCH/home" BABELFOREVER_BUSCAR_EN="$SCRATCH/media" SYSTEMCTL="$SCRATCH/systemctl" \
    XDG_SESSION_TYPE=x11 bash "$ROOT/instalar.sh" "$@" >"$SCRATCH/out.txt" 2>&1
}

mkdir -p "$SCRATCH/home" "$SCRATCH/media/disco/battle.net/World of Warcraft/_forever_/Interface"
GAME="$SCRATCH/media/disco/battle.net/World of Warcraft/_forever_"
printf '#!/bin/sh\necho "$@" >> "%s/systemctl.log"\n' "$SCRATCH" >"$SCRATCH/systemctl"
chmod +x "$SCRATCH/systemctl"
H="$SCRATCH/home"

# 1. Fresh install with the game found automatically.
run_installer; code=$?
check "fresh install exits 0" $code
test -f "$GAME/Interface/AddOns/BabelForever/BabelForever.toc"; check "addon copied into the game" $?
test -f "$GAME/Interface/AddOns/BabelForever/Bar.lua"; check "all addon files copied" $?
test -f "$H/.local/share/babelforever/babelforever/__main__.py"; check "program installed" $?
test -x "$H/.local/bin/babelforever"; check "launcher installed" $?
HOME="$H" "$H/.local/bin/babelforever" --help >/dev/null 2>&1; check "launcher runs the program" $?
test -f "$H/.local/share/applications/babelforever.desktop"; check "menu entry created" $?
test "$(stat -c %a "$H/.config/babelforever/config.toml" 2>/dev/null)" = "600"; check "private config created" $?
test "$(cat "$H/.config/babelforever/juego" 2>/dev/null)" = "$GAME"; check "game folder recorded" $?
grep -q "babelforever crear-config\|clave" "$SCRATCH/out.txt"; check "explains the API key step" $?
test ! -e "$SCRATCH/systemctl.log"; check "no service without --servicio" $?

# 2. Running again updates and keeps the user's config.
sed -i 's/^key = ""/key = "mine"/' "$H/.config/babelforever/config.toml"
echo "-- stale --" >"$GAME/Interface/AddOns/BabelForever/Old.lua"
run_installer; code=$?
check "second run exits 0" $code
grep -q 'key = "mine"' "$H/.config/babelforever/config.toml"; check "existing config untouched" $?
test ! -e "$GAME/Interface/AddOns/BabelForever/Old.lua"; check "old addon files replaced" $?

# 2b. A broken config file does not stop the installer (crear-config does not read it).
cp "$H/.config/babelforever/config.toml" "$SCRATCH/config.bak"
echo "not = [toml" >>"$H/.config/babelforever/config.toml"
run_installer; code=$?
check "broken config: installer still exits 0" $code
cp "$SCRATCH/config.bak" "$H/.config/babelforever/config.toml"

# 3. --juego with an explicit folder, and --servicio.
OTHER="$SCRATCH/otro/_forever_"
mkdir -p "$OTHER"
run_installer --juego "$OTHER" --servicio; code=$?
check "--juego --servicio exits 0" $code
test -f "$OTHER/Interface/AddOns/BabelForever/BabelForever.toc"; check "--juego folder used" $?
test -f "$H/.config/systemd/user/babelforever.service"; check "service unit written" $?
grep -q "enable --now babelforever.service" "$SCRATCH/systemctl.log" 2>/dev/null; check "service enabled" $?

# 4. A folder that is not the game is refused, in Spanish.
mkdir -p "$SCRATCH/nada"
run_installer --juego "$SCRATCH/nada"; code=$?
test $code -ne 0; check "wrong --juego fails" $?
grep -q "_forever_" "$SCRATCH/out.txt"; check "wrong --juego explains" $?

# 5. No game found and none given: explains --juego.
rm -rf "$SCRATCH/media/disco"
rm -f "$H/.config/babelforever/juego"
run_installer; code=$?
test $code -ne 0; check "no game found fails" $?
grep -q -- "--juego" "$SCRATCH/out.txt"; check "no game found explains --juego" $?

# 6. Verifier phase 5: XDG_CONFIG_HOME, the same game seen through two roots, systemctl failing.
rm -rf "$H"; mkdir -p "$H" "$SCRATCH/real/World of Warcraft/_forever_"
ln -s "$SCRATCH/real" "$SCRATCH/link"
HOME="$H" XDG_CONFIG_HOME="$SCRATCH/xdg" BABELFOREVER_BUSCAR_EN="$SCRATCH/real:$SCRATCH/link" \
  SYSTEMCTL=false XDG_SESSION_TYPE=x11 bash "$ROOT/instalar.sh" --servicio >"$SCRATCH/out.txt" 2>&1; code=$?
check "same game through a symlinked root: found once" $code
test -f "$SCRATCH/xdg/babelforever/juego" && test -f "$SCRATCH/xdg/babelforever/config.toml"
check "XDG_CONFIG_HOME: game record next to config" $?
test -f "$SCRATCH/xdg/systemd/user/babelforever.service"; check "XDG_CONFIG_HOME: unit in the user systemd folder" $?
grep -q "Aviso: no pude activar el servicio" "$SCRATCH/out.txt"; check "systemctl failure: warning, install kept" $?
grep -q 'ExecStart="' "$SCRATCH/xdg/systemd/user/babelforever.service"; check "unit command quoted" $?
grep -q 'Exec="' "$H/.local/share/applications/babelforever.desktop"; check "menu entry command quoted" $?

echo "$((total - failures))/$total installer checks passed"
[ "$failures" -eq 0 ]
