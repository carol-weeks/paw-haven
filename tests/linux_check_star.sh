#!/usr/bin/env bash
# Plays Pet Show Star (Paw Haven 1.4.0) in a real game, in a private test
# setup: its own runtime folder, home, D-Bus session, hidden display (Xvfb
# :88 to :91), silent sound server and a stand-in for Linda. Nothing reaches your
# screen, speakers or the screen reader you are using.
# It loads a saved game made by 1.3.0 with a Tiny Lion, then plays a training
# game, a race and a sled pull, enters the Pet Show, looks at the show card,
# ribbons, goals and achievements, gives treats, adopts a Pony, and buys
# clothes. Pictures go to tests/shots/star-*.png.
# Run: nix-shell -p 'python3.withPackages(p:[p.pygobject3])' dbus xvfb pulseaudio xdotool imagemagick --run tests/linux_check_star.sh
# PART=1 (default) is the games and a race, PART=2 the show, PART=3 adopting and
# the Shopping Center, PART=4 ten pets and saying goodbye to an old one, PART=5 signing in. The parts can run side by side.
# It tests result/bin/paw-haven, so run nix-build first.
set -u
HERE=$(cd "$(dirname "$0")/.." && pwd)
GAME=${GAME:-$HERE/result/bin/paw-haven}
if [ -z "${PAW_PRIVATE:-}" ]; then
  T=$(mktemp -d /tmp/pawstar.XXXX); mkdir -p "$T/run" "$T/home"; chmod 700 "$T/run"
  unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS
  PAW_PRIVATE=1 XDG_RUNTIME_DIR="$T/run" HOME="$T/home" XDG_CONFIG_HOME="$T/home/.config" XDG_DATA_HOME="$T/home/.local/share" \
    GAME="$GAME" T="$T" HERE="$HERE" dbus-run-session -- "$0"; rc=$?
  rm -rf "$T"; exit $rc
fi
case "$XDG_RUNTIME_DIR" in /tmp/pawstar.*) ;; *) echo "Not in the private setup, stopping."; exit 1;; esac
SHOTS=$HERE/tests/shots; mkdir -p "$SHOTS"
LOG=$T/spoken.txt; : > "$LOG"
printf 'pcm.!default { type null }\n' > "$T/asound.conf"; export ALSA_CONFIG_PATH=$T/asound.conf
G=""; FL=""; SPD=""; XVFB=""; PA=""
# Stops only the process numbers this test started, even if it ends early.
cleanup() { kill $G $FL $SPD $XVFB $PA 2>/dev/null; sleep 1; kill -9 $G 2>/dev/null; }
trap cleanup EXIT
pulseaudio -n --daemonize=no --exit-idle-time=-1 -L module-null-sink -L module-native-protocol-unix >/dev/null 2>&1 & PA=$!
python3 "$HERE/tests/fake_linda.py" "$LOG" & FL=$!
Xvfb :$((87 + ${PART:-1})) -screen 0 1280x1000x24 -nolisten tcp >/dev/null 2>&1 & XVFB=$!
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
export DISPLAY=:$((87 + ${PART:-1}))
SAVE="$XDG_DATA_HOME/SonaGroop/PawHaven"; mkdir -p "$SAVE"
cat > "$SAVE/save.txt" <<'SAVEFILE'
version=4
money=20000
place=0
companion=1
next_id=2
starter_given=1
gift_day=99999
gift_streak=0
tasks_done=10
player_name=Josh
pet=1,46,1,2,0,0,0,Leo,2,3,1,-1;-1;-1;-1;-1;-1,25,-1,-1,-1,0,0
SAVEFILE
shot() { import -window root "$SHOTS/star-$1.png"; }
key() { xdotool key "$1"; sleep "${2:-0.25}"; }
said() { grep "^SAY: " "$LOG" | tail -1 | cut -c6-; }
bad=0
# Moves down until the game says a choice that starts with these words, then
# chooses it. Counts a problem if the words never come.
pick() {
  local n
  for n in $(seq 1 "${2:-30}"); do
    case "$(said)" in "$1"*) key Return 0.9; return 0;; esac
    key Down
  done
  echo "NOT FOUND: $1 (last heard: $(said))"; bad=1; return 1
}
# Keeps pressing Enter until the game has said something with these words.
play_until() {
  local n from; from=$(wc -l < "$LOG")
  for n in $(seq 1 "$2"); do
    tail -n +$((from + 1)) "$LOG" | grep -q "$1" && return 0
    key Return 0.7
  done
  echo "NEVER HEARD: $1"; bad=1; return 1
}
# Spells a password: the number that is this many steps up from Done, four times.
secret() { local n; sleep 0.5; for n in $(seq 1 "$1"); do key Up; done; key Return 0.6; enter 3; pick "Done"; }
enter() { local n; for n in $(seq 1 "$1"); do key Return 0.45; done; }
if [ "${PART:-1}" = 4 ]; then
  # Leo is at the end of a long life (one need left), in a home with ten pets.
  sed -i 's/^pet=1,.*/pet=1,46,1,5,0,2,320,Leo,2,3,1,-1;-1;-1;-1;-1;-1,60,-1,-1,-1,0,0/; s/^next_id=.*/next_id=11/' "$SAVE/save.txt"
  for i in 2 3 4 5 6 7 8 9 10; do echo "pet=$i,$i,1,0,0,0,0,~,0,0,1,-1;-1;-1;-1;-1;-1,5,-1,-1,-1,0,0"; done >> "$SAVE/save.txt"
  echo "golden=1,299" >> "$SAVE/save.txt";
  for i in 0 1 2 3; do echo "item=$i,5"; done >> "$SAVE/save.txt"
fi
"$GAME" >"$T/game.log" 2>&1 & G=$!
sleep 5
key Return 2; shot 01-home
case "${PART:-1}" in
1)
  pick "Pet Show Star"; shot 02-menu
  pick "Training games"; shot 03-training
  pick "Spelling Bee"; shot 04-spelling
  key Down; key Down; shot 05-spelling-choice; play_until "of 5 right" 12; shot 06-result
  key Escape 0.8; key Escape 0.8
  pick "Training games"; pick "Sled Pull"; shot 07-sled; key Down; play_until "Sled Pull: " 25; shot 08-sled-end
  key Escape 0.8; key Escape 0.8
  pick "Races"; shot 09-races; enter 1; shot 10-race; key Down; play_until "Race again" 30; shot 11-race-end
  ;;
2)
  pick "Pet Show Star"
  pick "Enter the Pet Show"; shot 12-show
  pick "Best Dressed"; shot 13-ring; play_until "Enter Best Dressed again" 9; shot 14-show-result
  key Escape 0.8; key Escape 0.8
  pick "Hear Leo's show card"; shot 15-card; key Escape 0.8
  pick "Ribbon wall"; shot 16-ribbons; key Escape 0.8
  pick "Daily goals"; shot 17-goals; key Escape 0.8
  pick "Achievements"; shot 18-achievements; key Escape 0.8
  pick "Treat jar"; enter 2; shot 19-treats; key Escape 0.8
  ;;
3)
  pick "Pet Show Star"
  pick "Adopt a pet"; pick "Pony"; shot 20-adopted; key Escape 0.8
  pick "Go to the Pet Shopping Center"; sleep 3; shot 21-mall
  pick "Shop for jackets"; shot 22-shops
  pick "Cozy Sweaters"; pick "Rainbow Sweater"; shot 23-bought
  pick "Put it on"; shot 24-wearing; key Escape 0.8; key Escape 0.8
  key Escape 1; shot 25-mall-dressed
  ;;
4)
  pick "Pet Show Star"; pick "Adopt a pet"; sleep 1   # full: ten pets
  key Escape 1
  # Wait for Leo to need something, then go where it is met.
  for n in $(seq 1 20); do grep -q "Leo \(is\|wants\)" "$LOG" && break; sleep 1; done
  sleep 1; line=$(grep "SAY: Leo \(is\|wants\)" "$LOG" | tail -1); echo "Heard: $line"
  case "$line" in
    *hungry*) pick "Feed your pet"; key Return 1; grep -q "long and happy life" "$LOG" || key Escape 0.8;;
    *thirsty*) pick "Give your pet a drink"; key Return 1; grep -q "long and happy life" "$LOG" || key Escape 0.8;;
    *story*) pick "Go somewhere"; pick "Library"; sleep 3; pick "Storytime" ;;
    *sick*) pick "Go somewhere"; pick "Vet Clinic"; sleep 3; key Up; key Down;;
    *stars*) pick "Go somewhere"; pick "Lighthouse"; sleep 3;;
    *bored*) pick "Go somewhere"; pick "Park"; sleep 3;;
  esac
  # At the right place, the task is the line that ends with "for your Leo".
  if ! grep -q "long and happy life" "$LOG"; then
    for n in $(seq 1 20); do case "$(said)" in *"for your Leo") key Return 8; break;; esac; key Down; done
  fi
  sleep 1; shot 26-goodbye
  pick "Say goodbye to Leo"; shot 27-next
  pick "Adopt a new pet"; pick "Goat"; key Escape 0.8
  pick "Backpack"; shot 28-backpack; pick "Memory book"; shot 29-memories
  ;;
5)
  key Escape 1; pick "Sign in and save"; pick "Make a new player"
  case "$(said)" in *"Use the name"*) pick "Spell a name";; esac
  pick "L"; pick "E"; pick "O"; pick "Done" 45; pick "Yes, it is my game"
  pick "Yes, make a password"; secret 3; secret 3; sleep 1; shot 30-signed-in
  pick "Save my progress now"; pick "Copy a backup code"; pick "Sign out"; sleep 1; key Escape 1; shot 30-guest-title
  pick "Sign in and save"; pick "Sign in"; pick "Leo"; secret 4; sleep 1
  pick "Sign in"; pick "Leo"; secret 3; sleep 1; key Escape 1
  pick "Continue your game"; sleep 1; shot 30-continued
  ;;
esac
sleep 0.5; cleanup; trap - EXIT
fail=$bad
case "${PART:-1}" in
1) W=("Pet Show Star. Leo, show level 1 of 2000" "Training games for Leo" "Spelling Bee, show level" "Sled Pull");;
2) W=("walk into the ring for Best Dressed" "ribbon" "Daily goals" "never empty");;
3) W=("Adopt a pet. Choose any animal" "Pet Shopping Center" "You bought the Rainbow Sweater" "Wearing Rainbow Sweater");;
4) W=("there is room for 10 at a time" "Leo lived a long and happy life" "You have room for 1 new pet" "You adopted a Goat" "Memory book. 1 pet you loved" "Leo the Lion, boy");;
5) W=("Welcome, Leo! You are signed in, and all your progress is kept" "Your password is set" "You are signed in as Leo" "Your progress is saved" "Your backup code is copied" "You are signed out" "Who is playing" "That is not the right password" "Welcome back, Leo! You are signed in" "With you: Leo, level 25");;
esac
for want in "${W[@]}"; do
  grep -qi "SAY: .*$want" "$LOG" && echo "ok: $want" || { echo "MISSING: $want"; fail=1; }
done
if [ "${PART:-1}" = 5 ]; then # the files: one player, their game, no guest game, and never the password
  grep -q "^player=1,Leo,[0-9a-f]\{32\},[0-9a-f]\{64\}$" "$SAVE/players.txt" && [ -s "$SAVE/player-1.txt" ] && [ ! -e "$SAVE/save.txt" ] && echo "ok: the files" || { echo "The files are not right:"; ls "$SAVE"; fail=1; }
fi
[ -n "${SPOKEN_COPY:-}" ] && cp "$LOG" "$SPOKEN_COPY"
[ $fail = 0 ] && echo "Pet Show Star check, part ${PART:-1}, passed. Pictures are in tests/shots." || { echo "Pet Show Star check, part ${PART:-1}, failed. Game output:"; tail -20 "$T/game.log"; }
exit $fail
