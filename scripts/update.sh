#!/usr/bin/env bash
# Im Container als 'update' aufrufbar. Aktualisiert Debian-Pakete UND die App.
# Auch vom Update-Webhook per 'sudo -n' angestossen - flock verhindert, dass zwei
# Laeufe (z.B. manuell + Webhook) sich ueberschneiden.
set -euo pipefail

exec 9>/tmp/transcriber-update.lock
flock -n 9 || { echo "Update läuft bereits." >&2; exit 1; }

APP_DIR="/opt/transcriber"
ENV_FILE="/etc/transcriber.env"

install -m 0440 /dev/stdin /etc/sudoers.d/transcriber-update <<'EOF'
transcriber ALL=(root) NOPASSWD: /usr/local/bin/update
EOF
visudo -cf /etc/sudoers.d/transcriber-update >/dev/null

if [ -f "$ENV_FILE" ] && ! grep -q '^UPDATE_WEBHOOK_SECRET=' "$ENV_FILE"; then
  WEBHOOK_SECRET="$(openssl rand -hex 32)"
  echo "UPDATE_WEBHOOK_SECRET=$WEBHOOK_SECRET" >> "$ENV_FILE"
  echo ">>> Update-Webhook-Secret erzeugt (für Release-Argus o.ä., POST /api/system/update):"
  echo "    $WEBHOOK_SECRET"
fi

# Update-Log dem Dienst-User geben (Altinstallationen: Datei fehlt/root-eigen)
touch /var/log/transcriber-update.log
chown transcriber:transcriber /var/log/transcriber-update.log

echo ">>> Debian-Pakete aktualisieren…"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get -y -qq full-upgrade
apt-get -y -qq autoremove

if [ ! -d "$APP_DIR/.git" ]; then
  echo "Keine App-Installation unter $APP_DIR gefunden." >&2
  exit 1
fi

echo ">>> App aktualisieren…"
CURRENT="$(git -C "$APP_DIR" rev-parse --short HEAD 2>/dev/null || echo '?')"
git -C "$APP_DIR" fetch --quiet origin
git -C "$APP_DIR" pull --ff-only --quiet
NEW="$(git -C "$APP_DIR" rev-parse --short HEAD)"

if [ "$CURRENT" = "$NEW" ]; then
  echo ">>> App bereits aktuell ($CURRENT)."
else
  echo ">>> App-Update: $CURRENT -> $NEW"
fi

if [ ! -x "$APP_DIR/.venv/bin/pip" ]; then
  echo ">>> venv ohne pip gefunden, bootstrappe neu…"
  curl -fsSL https://bootstrap.pypa.io/get-pip.py -o /tmp/get-pip.py
  "$APP_DIR/.venv/bin/python" /tmp/get-pip.py -q
  rm -f /tmp/get-pip.py
fi
"$APP_DIR/.venv/bin/pip" install -q -r "$APP_DIR/requirements.txt"
chown -R transcriber:transcriber "$APP_DIR"

systemctl restart transcriber
echo ">>> Dienst neu gestartet."
systemctl --no-pager --lines=0 status transcriber | head -3 || true
