#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Build this NVGT game for Android: tools/build-android.sh  ->  <output_basename>.apk
# Needs: NVGT (https://github.com/samtupy/nvgt, the Linux package, which has stub/nvgt_android.bin),
# the Android SDK build tools (ANDROID_HOME) and Java 17 (JAVA_HOME). On Sona and NixOS, run NVGT
# through steam-run or in a Debian container, since it is a ready-made Linux program.
#   NVGT=/path/to/nvgt ANDROID_HOME=... JAVA_HOME=... tools/build-android.sh
# The signing key is NVGT's own (.nvgt_android.keystore, password "android"), kept outside the
# repository in $NVGT_KEY_HOME (default ~/.local/share/android-keys/nvgt-<game>). Keep it: phones only
# accept updates signed with the same key.
set -euo pipefail
cd "$(dirname "$0")/.."
script=$(ls *.nvgt | head -1)
game=$(basename "$script" .nvgt | tr _ -)
: "${NVGT:?set NVGT to the nvgt program}" "${ANDROID_HOME:?set ANDROID_HOME}" "${JAVA_HOME:?set JAVA_HOME}"
KEYS=${NVGT_KEY_HOME:-$HOME/.local/share/android-keys/nvgt-$game}
mkdir -p "$KEYS"; chmod 700 "$KEYS"
# NVGT 0.90.0-dev passes aapt2 an empty word, which aapt2 takes as a missing file: give it an aapt2
# that drops empty words (everything else is the real SDK).
SDK=$(mktemp -d); trap 'rm -rf "$SDK"' EXIT
for x in "$ANDROID_HOME"/*; do ln -s "$x" "$SDK/$(basename "$x")"; done
rm "$SDK/build-tools"; mkdir "$SDK/build-tools"
for v in "$ANDROID_HOME"/build-tools/*; do
  mkdir "$SDK/build-tools/$(basename "$v")"
  for x in "$v"/*; do ln -s "$x" "$SDK/build-tools/$(basename "$v")/$(basename "$x")"; done
  rm "$SDK/build-tools/$(basename "$v")/aapt2"
  printf '#!/usr/bin/env bash\nargs=(); for a in "$@"; do [ -n "$a" ] && args+=("$a"); done\nexec "%s" "${args[@]}"\n' "$v/aapt2" \
    > "$SDK/build-tools/$(basename "$v")/aapt2"
  chmod +x "$SDK/build-tools/$(basename "$v")/aapt2"
done
HOME=$KEYS ANDROID_HOME=$SDK "$NVGT" -c -p android -s build.android_java_home="$JAVA_HOME" "$script"
ls -l ./*.apk
