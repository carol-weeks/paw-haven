#!/usr/bin/env bash
# Builds PawHaven.apk with NVGT on NixOS.
# Needs: the Android SDK from ~/open-world-android/android/sdk.nix, NVGT in
# ~/Downloads/nvgt, and the signing key ~/.nvgt_android.keystore (made by
# NVGT; keep it, or updates will not install over the old app).
# NVGT 0.90 passes empty arguments to aapt2, which aapt2 refuses, so the
# SDK is linked into a temporary folder with an aapt2 that drops them.
set -euo pipefail
cd "$(dirname "$0")/.."
SDKNIX=${SDKNIX:-$HOME/open-world-android/android/sdk.nix}
nix-shell "$SDKNIX" --run '
  set -euo pipefail
  REAL=$ANDROID_HOME
  S=$(mktemp -d /tmp/phsdk.XXXX)
  trap "rm -rf $S" EXIT
  for e in "$REAL"/*; do ln -s "$e" "$S/$(basename "$e")"; done
  rm "$S/build-tools"; mkdir -p "$S/build-tools/35.0.0"
  for e in "$REAL"/build-tools/35.0.0/*; do ln -s "$e" "$S/build-tools/35.0.0/$(basename "$e")"; done
  rm "$S/build-tools/35.0.0/aapt2"
  printf "#!/usr/bin/env bash\nargs=()\nfor a in \"\$@\"; do [ -n \"\$a\" ] && args+=(\"\$a\"); done\nexec %s \"\${args[@]}\"\n" "$REAL/build-tools/35.0.0/aapt2" > "$S/build-tools/35.0.0/aapt2"
  chmod +x "$S/build-tools/35.0.0/aapt2"
  export ANDROID_HOME=$S ANDROID_SDK_ROOT=$S
  export LD_LIBRARY_PATH=$(nix-build "<nixpkgs>" -A dbus.lib --no-out-link)/lib:$(nix-build "<nixpkgs>" -A libarchive.lib --no-out-link)/lib
  ~/Downloads/nvgt/nvgt -c -pandroid paw_haven.nvgt
'
ls -la PawHaven.apk
