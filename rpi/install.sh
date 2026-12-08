#!/bin/bash
# Installation / mise à jour de n3-rpi-post sur un Raspberry Pi (Debian / Raspberry Pi OS).
#   sudo bash install.sh            installe ou met à jour (ne touche jamais une config existante)
#   sudo bash install.sh --enable   + active et démarre le service
# Idempotent. Ne modifie ni ne supprime aucun autre service.
set -euo pipefail
cd "$(dirname "$0")"
[ "$(id -u)" = 0 ] || { echo "à lancer avec sudo"; exit 1; }

APP=/opt/n3-rpi
CONF=/etc/n3-rpi/config.env

echo "== paquets système"
apt-get install -y -q python3-venv i2c-tools >/dev/null

echo "== utilisateur n3rpi (non root, groupe i2c)"
getent group i2c >/dev/null || groupadd --system i2c
id n3rpi >/dev/null 2>&1 || useradd --system --no-create-home --home-dir /nonexistent \
  --shell /usr/sbin/nologin --user-group n3rpi
usermod -aG i2c n3rpi

echo "== environnement Python $APP/venv"
mkdir -p "$APP"
[ -x "$APP/venv/bin/python" ] || python3 -m venv "$APP/venv"
"$APP/venv/bin/pip" install -q --upgrade -r requirements.txt

echo "== code"
rm -rf "$APP/app.new"
mkdir -p "$APP/app.new"
cp -r n3_rpi "$APP/app.new/"
find "$APP/app.new" -name '__pycache__' -prune -exec rm -rf {} +
rm -rf "$APP/app"
mv "$APP/app.new" "$APP/app"
chown -R root:root "$APP"
chmod -R a+rX "$APP"

echo "== configuration"
mkdir -p /etc/n3-rpi
chmod 700 /etc/n3-rpi
if [ ! -f "$CONF" ]; then
  install -m 600 -o root -g root config.env.example "$CONF"
  echo "   $CONF créé (secret à renseigner : sudo nano $CONF)"
else
  echo "   $CONF existant conservé"
fi

echo "== service"
install -m 644 systemd/n3-rpi-post.service /etc/systemd/system/n3-rpi-post.service
systemctl daemon-reload
if [ "${1:-}" = "--enable" ]; then
  systemctl enable --now n3-rpi-post.service
  systemctl restart n3-rpi-post.service
fi
if ! timedatectl show -p NTPSynchronized --value 2>/dev/null | grep -q yes; then
  echo "!! horloge non synchronisée : sudo apt install systemd-timesyncd && sudo timedatectl set-ntp true"
fi
echo "== fait. Contrôle : systemctl status n3-rpi-post ; journalctl -u n3-rpi-post -f"
