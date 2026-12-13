#!/usr/bin/env bash
# Canlı Duvar Kağıdı — tek komutla kurulum
set -euo pipefail
URL="https://raw.githubusercontent.com/Denizstyy/canli-duvar-kagidi/main/canli_duvar_kagidi.py"

echo "→ Gerekli paketler kontrol ediliyor…"
if ! python3 -c "import gi; gi.require_version('Gtk','3.0'); gi.require_version('Gst','1.0')" 2>/dev/null; then
  sudo apt-get install -y python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-gstreamer-1.0 \
    gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-libav \
    gir1.2-ayatanaappindicator3-0.1
fi
if ! python3 -c "import gi; gi.require_version('AyatanaAppIndicator3','0.1')" 2>/dev/null; then
  sudo apt-get install -y gir1.2-ayatanaappindicator3-0.1 || true
fi

GECICI="$(mktemp -d)"
trap 'rm -rf "$GECICI"' EXIT
echo "→ Program indiriliyor…"
curl -fsSL "$URL" -o "$GECICI/canli_duvar_kagidi.py"

echo "→ Simge, kısayol ve otomatik başlatma kuruluyor…"
python3 "$GECICI/canli_duvar_kagidi.py" --kur "$@"

nohup python3 "$HOME/.local/share/canli-duvar-kagidi/canli_duvar_kagidi.py" >/dev/null 2>&1 &
echo "✓ Bitti! Canlı duvar kağıdı başladı."
