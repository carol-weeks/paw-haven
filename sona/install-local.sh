#!/usr/bin/env bash
# Install Paw Haven for just you on Sona. Run: sona/install-local.sh
# It appears in the menu under Games. To remove it: sona/install-local.sh remove
# Your pets, settings and saved game stay in ~/.local/share/SonaGroop/PawHaven.
set -euo pipefail
cd "$(dirname "$0")/.."
SHARE=${XDG_DATA_HOME:-$HOME/.local/share}
LINK=$SHARE/paw-haven/app
if [ "${1:-}" = remove ]; then
  rm -f "$LINK" "$SHARE/applications/paw-haven.desktop"
  echo "Paw Haven removed from the menu."
  exit 0
fi
mkdir -p "$SHARE/paw-haven" "$SHARE/applications"
nix-build default.nix -o "$LINK" >/dev/null
sed "s|^Exec=.*|Exec=$LINK/bin/paw-haven|" sona/paw-haven.desktop > "$SHARE/applications/paw-haven.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database "$SHARE/applications" 2>/dev/null || true
echo "Paw Haven installed. Find it in the menu under Games."
