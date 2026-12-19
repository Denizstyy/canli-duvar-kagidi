#!/usr/bin/env bash
# Canlı Duvar Kağıdı — tek komutla kurulum (Ubuntu/Debian ve Fedora)
set -euo pipefail
URL="https://raw.githubusercontent.com/Denizstyy/canli-duvar-kagidi/main/canli_duvar_kagidi.py"
TEPSI_EKLENTISI="appindicatorsupport@rgcjonas.gmail.com"

# Dağıtımı tanı
KIMLIK=""
if [ -r /etc/os-release ]; then
  . /etc/os-release
  KIMLIK="${ID:-} ${ID_LIKE:-}"
fi
case "$KIMLIK" in
  *fedora*|*rhel*) DAGITIM=fedora ;;
  *debian*|*ubuntu*) DAGITIM=ubuntu ;;
  *) if command -v dnf >/dev/null; then DAGITIM=fedora
     elif command -v apt-get >/dev/null; then DAGITIM=ubuntu
     else DAGITIM=diger; fi ;;
esac
echo "→ Sistem: ${PRETTY_NAME:-$DAGITIM}"

python_var() { python3 -c "import gi; gi.require_version('$1','$2')" 2>/dev/null; }

echo "→ Gerekli paketler kontrol ediliyor…"
case "$DAGITIM" in
  ubuntu)
    if ! python_var Gtk 3.0 || ! python_var Gst 1.0; then
      sudo apt-get install -y python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-gstreamer-1.0 \
        gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-ugly \
        gstreamer1.0-libav libnotify-bin
    fi
    if ! python_var AyatanaAppIndicator3 0.1; then
      sudo apt-get install -y gir1.2-ayatanaappindicator3-0.1 || true
    fi
    ;;
  fedora)
    if ! python_var Gtk 3.0 || ! python_var Gst 1.0; then
      sudo dnf install -y python3-gobject gtk3 gstreamer1 gstreamer1-plugins-base \
        gstreamer1-plugins-good libnotify desktop-file-utils
    fi
    # MP4 (H.264) için: Fedora'nın Cisco OpenH264 deposu; tam destek RPM Fusion'da
    sudo dnf install -y gstreamer1-plugin-openh264 gstreamer1-plugin-libav 2>/dev/null || true
    if ! python_var AyatanaAppIndicator3 0.1; then
      sudo dnf install -y libayatana-appindicator-gtk3 || true
    fi
    # Fedora GNOME'da üst çubuk simgeleri için eklenti varsayılan olarak yok
    if [ ! -d "/usr/share/gnome-shell/extensions/$TEPSI_EKLENTISI" ] && \
       [ ! -d "$HOME/.local/share/gnome-shell/extensions/$TEPSI_EKLENTISI" ]; then
      sudo dnf install -y gnome-shell-extension-appindicator && TEPSI_YENI=1 || true
    fi
    ;;
  *)
    echo "! Bu dağıtımı tanımıyorum. Gerekenler: Python 3 + PyGObject, GTK 3, GStreamer 1.0,"
    echo "  isteğe bağlı olarak Ayatana AppIndicator. Kurulum yine de deneniyor."
    ;;
esac

# Eklenti kuruluysa açık olsun. Yeni kurulmuşsa GNOME onu oturum yeniden açılınca tanır,
# bu yüzden "gnome-extensions enable" yerine doğrudan ayara yazıyoruz.
eklenti_ac() {
  local acik
  acik="$(gsettings get org.gnome.shell enabled-extensions 2>/dev/null)" || return 0
  case "$acik" in *"$TEPSI_EKLENTISI"*) return 0 ;; esac
  case "$acik" in
    "@as []"|"[]") acik="['$TEPSI_EKLENTISI']" ;;
    *) acik="${acik%]}, '$TEPSI_EKLENTISI']" ;;
  esac
  gsettings set org.gnome.shell enabled-extensions "$acik" || true
}
for d in /usr/share/gnome-shell/extensions "$HOME/.local/share/gnome-shell/extensions"; do
  if [ -d "$d/$TEPSI_EKLENTISI" ]; then eklenti_ac; break; fi
done

GECICI="$(mktemp -d)"
trap 'rm -rf "$GECICI"' EXIT
echo "→ Program indiriliyor…"
curl -fsSL "$URL" -o "$GECICI/canli_duvar_kagidi.py"

echo "→ Simge, kısayol ve otomatik başlatma kuruluyor…"
python3 "$GECICI/canli_duvar_kagidi.py" --kur "$@"

nohup python3 "$HOME/.local/share/canli-duvar-kagidi/canli_duvar_kagidi.py" >/dev/null 2>&1 &
echo "✓ Bitti! Canlı duvar kağıdı başladı."

if [ "$DAGITIM" = fedora ]; then
  if [ "${TEPSI_YENI:-0}" = 1 ]; then
    echo
    echo "ℹ Üst çubuk simgesi için GNOME eklentisi kuruldu. Görünmesi için oturumu bir kez kapatıp açın."
  fi
  if ! gst-inspect-1.0 avdec_h264 >/dev/null 2>&1; then
    echo
    echo "ℹ WebM videolar hemen oynar. MP4 (H.264) videoların hepsi için RPM Fusion'ı açıp şunu kurun:"
    echo "    sudo dnf install gstreamer1-plugin-libav libavcodec-freeworld"
    echo "  (https://rpmfusion.org/Configuration)"
  fi
fi
