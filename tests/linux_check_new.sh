#!/usr/bin/env bash
# Plays the Paw Haven 1.2.0 things in a real game, in a private test setup: its own
# runtime folder, home, D-Bus session, hidden display (Xvfb :87), silent
# sound server and a stand-in for Linda. Nothing reaches your screen,
# speakers or the screen reader you are using.
# It loads a saved game with a Lion (dressed up, in a stroller), a Unicorn and
# a Phoenix, then visits the Beach, goes for a walk, plays with another pet,
# hunts for eggs, goes to the Pet Salon, the Pet Show, the Campground and the
# Pet Boutique, and saves pictures in tests/shots/new-*.png.
# Run: nix-shell -p 'python3.withPackages(p:[p.pygobject3])' dbus xvfb pulseaudio xdotool imagemagick --run tests/linux_check.sh
# It tests result/bin/paw-haven, so run nix-build first.
set -u
HERE=$(cd "$(dirname "$0")/.." && pwd)
GAME=${GAME:-$HERE/result/bin/paw-haven}
if [ -z "${PAW_PRIVATE:-}" ]; then
  T=$(mktemp -d /tmp/pawnew.XXXX); mkdir -p "$T/run" "$T/home"; chmod 700 "$T/run"
  unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS
  PAW_PRIVATE=1 XDG_RUNTIME_DIR="$T/run" HOME="$T/home" XDG_CONFIG_HOME="$T/home/.config" XDG_DATA_HOME="$T/home/.local/share" \
    GAME="$GAME" T="$T" HERE="$HERE" dbus-run-session -- "$0"; rc=$?
  rm -rf "$T"; exit $rc
fi
case "$XDG_RUNTIME_DIR" in /tmp/pawnew.*) ;; *) echo "Not in the private setup, stopping."; exit 1;; esac
SHOTS=$HERE/tests/shots; mkdir -p "$SHOTS"
LOG=$T/spoken.txt; : > "$LOG"
printf 'pcm.!default { type null }\n' > "$T/asound.conf"; export ALSA_CONFIG_PATH=$T/asound.conf
G=""; FL=""; SPD=""; XVFB=""; PA=""
# Stops only the process numbers this test started, even if it ends early.
cleanup() { kill $G $FL $SPD $XVFB $PA 2>/dev/null; sleep 1; kill -9 $G 2>/dev/null; }
trap cleanup EXIT
pulseaudio -n --daemonize=no --exit-idle-time=-1 -L module-null-sink -L module-native-protocol-unix >/dev/null 2>&1 & PA=$!
python3 "$HERE/tests/fake_linda.py" "$LOG" & FL=$!
Xvfb :87 -screen 0 1280x1000x24 -nolisten tcp >/dev/null 2>&1 & XVFB=$!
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
export DISPLAY=:87
"$GAME" >"$T/game.log" 2>&1 & G=$!
sleep 4
import -window root "$SHOTS/1-title.png"
xdotool key Return; sleep 3                      # New game
SAVE="$XDG_DATA_HOME/SonaGroop/PawHaven"; mkdir -p "$SAVE"
cat > "$SAVE/save.txt" <<'SAVEFILE'
version=4
money=20000
place=0
companion=1
next_id=5
starter_given=1
gift_day=99999
gift_streak=0
tasks_done=10
player_name=Josh
stroller=45
riding=1
pet=1,46,7,2,0,0,0,Leo,2,3,1,1;6;8;-1;-1;82,25,3,1,2,1,2
pet=2,28,4,4,0,1,0,Sparkle,1,0,1,22;-1;-1;-1;-1;-1,45,-1,-1,-1,0,0
pet=3,53,8,3,0,0,0,~,0,0,0,-1;-1;-1;-1;-1;-1,35,-1,-1,-1,0,0
pet=4,-1,8,0,1,0,0,~,0,0,0,-1;-1;-1;-1;-1;-1,1,-1,-1,-1,0,0
item=45,1
clothes=1
clothes=6
clothes=8
clothes=22
clothes=82
SAVEFILE
k() { for x in "$@"; do xdotool key "$x"; sleep 0.35; done; }
up() { for i in $(seq 1 "$1"); do xdotool key Up; sleep 0.3; done; }
shot() { import -window root "$SHOTS/new-$1.png"; }
"$GAME" >"$T/game.log" 2>&1 & G=$!
sleep 5; shot 1-title
k Return; sleep 3; shot 2-home                     # Continue: Leo the Lion in the stroller
sleep 1
up 2; k Return; sleep 1; up 3; k Return; sleep 4   # Go somewhere: Beach
shot 3-beach
up 4; k Return; sleep 1; k Return; sleep 2; k Escape; sleep 1    # Beach fun: seashells
up 9; k Return; sleep 2                            # walk (a stroll)
for i in 1 2 3 4 5 6 7 8; do k Return; sleep 0.8; done
sleep 2; shot 4-walk
up 8; k Return; sleep 1; k Return; sleep 1.5; k Return; sleep 1   # play with another pet: Tag
k Return; sleep 1; k Return; sleep 1; k Return; sleep 2
up 2; k Return; sleep 1; up 2; k Return; sleep 4   # Egg Hunt Woods
up 4; k Return; sleep 2                            # start the egg hunt
k Return; sleep 1.5; for i in 1 2 3 4 5; do k Down Return; sleep 1.5; done
shot 5-hunt
up 2; k Return; sleep 1; up 4; k Return; sleep 4   # Pet Salon
up 4; k Return; sleep 1.5; k Return; sleep 2       # bubble bath
shot 6-salon
k Escape; sleep 1
up 2; k Return; sleep 1; k Down Down Down Down Down Down Down Down Return; sleep 4   # Pet Show Ring
up 4; k Return; sleep 1; k Return; sleep 1.5; for i in 1 2 3; do k Return; sleep 1.5; done   # Cutest Pet: three questions
shot 7-show
k Escape; sleep 1; k Escape; sleep 1
up 2; k Return; sleep 1; up 4; k Return; sleep 4   # Campground
shot 8-camp
up 4; k Return; sleep 1; k Return; sleep 1; for i in 1 2 3; do k Return; sleep 2; done   # fishing
k Escape; sleep 1
up 2; k Return; sleep 1; up 5; k Return; sleep 4   # Pet Boutique
up 6; k Return; sleep 1; k Return; sleep 1.5       # costumes for Leo
shot 9-costumes
k Escape; sleep 1; k Escape; sleep 1
# Paw Haven 1.3.0: Memory Match at the Game Arcade (the other new games are checked by tests/test_world.nvgt).
up 2; k Return; sleep 1; up 6; k Return; sleep 4   # Game Arcade
up 4; k Return; sleep 1.5                          # Play a game
for i in 1 2 3 4 5 6 7; do xdotool key Down; sleep 0.2; done; k Return; sleep 1.5   # Memory Match
k Return; sleep 1; k Down Return; sleep 1.5          # turn over cards 1 and 2
shot 11-memory
sleep 1; cleanup; trap - EXIT
fail=0
for want in "Welcome back, Josh" "Leo" "You are at the Beach" "kinds" "Home from your walk" "Tag" "You are at the Egg Hunt Woods" "The egg hunt begins" "You are at the Pet Salon" "squeaky clean" "walk into the ring for Cutest Pet" "You are at the Campground" "Fishing at the lake" "You are at the Pet Boutique" "Costumes for a Lion" "Royal King Robe" "Memory Match with" "Card 1 is a"; do
  grep -q "SAY: .*$want" "$LOG" && echo "ok: $want" || { echo "MISSING: $want"; fail=1; }
done
[ $fail = 0 ] && echo "Paw Haven new-features check passed. Pictures are in tests/shots." || { echo "Paw Haven new-features check failed. Heard:"; cat "$LOG"; echo "Game output:"; tail -20 "$T/game.log"; }
exit $fail
