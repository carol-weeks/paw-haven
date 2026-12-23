#!/usr/bin/env bash
# Plays the start of a real Paw Haven game in a private test setup: its own
# runtime folder, home, D-Bus session, hidden display (Xvfb :86), silent
# sound server and a stand-in for Linda. Nothing reaches your screen,
# speakers or the screen reader you are using.
# It starts a new game, makes an avatar on both avatar screens, opens the daily gift, waits for the egg to ask for
# something, walks to Town Square, clicks with the mouse, and saves pictures
# in tests/shots/.
# Run: nix-shell -p 'python3.withPackages(p:[p.pygobject3])' dbus xvfb pulseaudio xdotool imagemagick --run tests/linux_check.sh
# It tests result/bin/paw-haven, so run nix-build first.
set -u
HERE=$(cd "$(dirname "$0")/.." && pwd)
GAME=${GAME:-$HERE/result/bin/paw-haven}
if [ -z "${PAW_PRIVATE:-}" ]; then
  T=$(mktemp -d /tmp/pawtest.XXXX); mkdir -p "$T/run" "$T/home"; chmod 700 "$T/run"
  unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS
  PAW_PRIVATE=1 XDG_RUNTIME_DIR="$T/run" HOME="$T/home" XDG_CONFIG_HOME="$T/home/.config" XDG_DATA_HOME="$T/home/.local/share" \
    GAME="$GAME" T="$T" HERE="$HERE" dbus-run-session -- "$0"; rc=$?
  rm -rf "$T"; exit $rc
fi
case "$XDG_RUNTIME_DIR" in /tmp/pawtest.*) ;; *) echo "Not in the private setup, stopping."; exit 1;; esac
SHOTS=$HERE/tests/shots; mkdir -p "$SHOTS"
LOG=$T/spoken.txt; : > "$LOG"
printf 'pcm.!default { type null }\n' > "$T/asound.conf"; export ALSA_CONFIG_PATH=$T/asound.conf
G=""; FL=""; SPD=""; XVFB=""; PA=""
# Stops only the process numbers this test started, even if it ends early.
cleanup() { kill $G $FL $SPD $XVFB $PA 2>/dev/null; sleep 1; kill -9 $G 2>/dev/null; }
trap cleanup EXIT
pulseaudio -n --daemonize=no --exit-idle-time=-1 -L module-null-sink -L module-native-protocol-unix >/dev/null 2>&1 & PA=$!
python3 "$HERE/tests/fake_linda.py" "$LOG" & FL=$!
Xvfb :86 -screen 0 1280x1000x24 -nolisten tcp >/dev/null 2>&1 & XVFB=$!
# No real speech-dispatcher: a silent stand-in answers on a private socket
# (tests/fake_speechd.py), and do-nothing stand-ins come first on PATH, so
# nothing can talk over the screen reader. The game speaks to the stand-in
# for Linda.
mkdir -p "$T/bin"
for b in speech-dispatcher spd-say; do printf '#!/bin/sh\nexit 0\n' > "$T/bin/$b"; chmod +x "$T/bin/$b"; done
python3 "$HERE/tests/fake_speechd.py" "$T/run/speechd.sock" "$LOG" & SPD=$!
export PATH="$T/bin:$PATH" SPEECHD_ADDRESS="unix_socket:$T/run/speechd.sock"
[ "$(command -v speech-dispatcher)" = "$T/bin/speech-dispatcher" ] || { echo "Stand-in not found first, stopping."; exit 1; }
sleep 2
export DISPLAY=:86
"$GAME" >"$T/game.log" 2>&1 & G=$!
sleep 4
import -window root "$SHOTS/1-title.png"
xdotool key Return; sleep 3                      # New game
xdotool key Return; sleep 3                      # Yes, make my avatar now (Accessible screen)
import -window root "$SHOTS/2a-avatar-accessible.png"
xdotool key Down; sleep 0.4; xdotool key Return; sleep 2   # Hair style
xdotool key Down; sleep 0.4; xdotool key Down; sleep 0.4; xdotool key Down; sleep 1   # focus Ponytail
import -window root "$SHOTS/2b-hair-accessible.png"
xdotool key Return; sleep 3                      # choose Ponytail
for i in 1 2 3 4 5 6 7 8 9 10; do xdotool key Down; sleep 0.3; done
xdotool key Return; sleep 3                      # switch to the Picture screen
import -window root "$SHOTS/2c-avatar-picture.png"
for i in 1 2 3 4 5; do xdotool key Up; sleep 0.3; done
xdotool key Return; sleep 2                      # Hat
xdotool key Down; sleep 0.4; xdotool key Down; sleep 1     # focus Sun hat
import -window root "$SHOTS/2d-hats-picture.png"
xdotool key Return; sleep 2                      # choose Sun hat
xdotool key Escape; sleep 3                      # done with the avatar
xdotool key Escape; sleep 3                      # your name: not now
import -window root "$SHOTS/2-home.png"
xdotool key Down; sleep 0.5; xdotool key Return; sleep 2   # daily gift
sleep 6                                          # the egg asks for something
import -window root "$SHOTS/3-need.png"
xdotool key s; sleep 1.5
xdotool key Escape; sleep 1.5                    # game menu
import -window root "$SHOTS/4-game-menu.png"
xdotool key Return; sleep 1.5                    # back to the game
xdotool key Up; sleep 0.4; xdotool key Up; sleep 0.4; xdotool key Return; sleep 1.5   # Go somewhere
xdotool key Return; sleep 3.5                    # Town Square
import -window root "$SHOTS/5-town.png"
# Mouse: move clearly, then click the first choice (the status line).
WID=$(xdotool search --name "Paw Haven" | head -1)
WIN_X=0; WIN_Y=0; WIN_WIDTH=960
[ -n "$WID" ] && eval "$(xdotool getwindowgeometry --shell "$WID" | sed 's/^/WIN_/')"
xdotool mousemove $((WIN_X + WIN_WIDTH / 2)) $((WIN_Y + 300)); sleep 0.3
xdotool mousemove $((WIN_X + WIN_WIDTH / 2)) $((WIN_Y + 420)); sleep 0.5
import -window root "$SHOTS/6-mouse.png"
# Game Arcade (new in 1.1.0): go there, play Rock Paper Scissors, stop.
xdotool mousemove $((WIN_X + 5)) $((WIN_Y + 5)); sleep 0.3
# Pet Boutique (new in 1.1.0): go there and buy a Party Hat.
xdotool key Up; sleep 0.4; xdotool key Up; sleep 0.4; xdotool key Return; sleep 1.5   # Go somewhere
for i in 1 2 3 4 5 6; do xdotool key Up; sleep 0.4; done; xdotool key Return; sleep 3.5   # Pet Boutique
for i in 1 2 3 4 5 6 7; do xdotool key Up; sleep 0.4; done; xdotool key Return; sleep 2   # Shop for pet clothes
xdotool key Down; sleep 0.4; xdotool key Return; sleep 2                             # Party Hat
import -window root "$SHOTS/7a-boutique.png"
xdotool key Escape; sleep 1.5
xdotool key Up; sleep 0.4; xdotool key Up; sleep 0.4; xdotool key Return; sleep 1.5   # Go somewhere
for i in 1 2 3 4 5 6; do xdotool key Up; sleep 0.4; done; xdotool key Return; sleep 3.5   # Game Arcade (the Boutique is not in the list while you are there)
import -window root "$SHOTS/7-arcade.png"
for i in 1 2 3 4; do xdotool key Up; sleep 0.4; done; xdotool key Return; sleep 2     # Play a game
for i in 1 2 3 4; do xdotool key Down; sleep 0.3; done; xdotool key Return; sleep 2   # Rock Paper Scissors
xdotool key Return; sleep 2; xdotool key Return; sleep 2                             # Rock, twice
import -window root "$SHOTS/8-rps.png"
xdotool key Escape; sleep 1.5; xdotool key Escape; sleep 2                           # stop, leave the arcade
# Play with your pet: cuddle the egg.
xdotool key Down; sleep 0.4; xdotool key Return; sleep 1.5; xdotool key Return; sleep 2
xdotool key Escape; sleep 1.5
sleep 1; cleanup; trap - EXIT
fail=0
for want in "Welcome to Paw Haven" "make your avatar" "You look like this: Medium skin" "Hair style is now Ponytail" "Avatar screen: Picture" "Sun hat" "Here is your Welcome Egg" "Day 1 gift" "Welcome Egg is" "Game menu" "Walking to the Town Square" "You are at the Town Square" "coins" "You are at the Pet Boutique" "You bought the Party Hat" "You are at the Game Arcade" "Best of five" "You chose Rock" "You hug your Welcome Egg"; do
  grep -q "SAY: .*$want" "$LOG" && echo "ok: $want" || { echo "MISSING: $want"; fail=1; }
done
[ $fail = 0 ] && echo "Paw Haven check passed. Pictures are in tests/shots." || { echo "Paw Haven check failed. Heard:"; cat "$LOG"; echo "Game output:"; tail -20 "$T/game.log"; }
exit $fail
