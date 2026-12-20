#!/usr/bin/env bash
# Riko: one-shot install on a fresh Ubuntu 22.04/24.04 server.
#   sudo git clone https://github.com/anvarjonovalisher163-wq/riko /opt/riko
#   sudo bash /opt/riko/deploy/install.sh rikoss.duckdns.org
# Safe to run again: it updates the code build and keeps an existing .env.
set -euo pipefail
# git refuses a repo owned by another user (riko) unless it is marked safe
git config --global --add safe.directory /opt/riko 2>/dev/null || true

DOMAIN="${1:?Usage: sudo bash deploy/install.sh your.domain}"
APP=/opt/riko
# Port for uvicorn (localhost only). 8000 unless something else already uses it.
# Re-runs keep the port already in riko.service; a fresh install takes 8000, or 8010 if 8000 is busy.
PREV_PORT="$(grep -o -- '--port [0-9]*' /etc/systemd/system/riko.service 2>/dev/null | awk '{print $2}' || true)"
PORT="${RIKO_PORT:-${PREV_PORT:-8000}}"
if [ -z "${RIKO_PORT:-}${PREV_PORT}" ] && ss -tln | grep -q ":$PORT "; then PORT=8010; fi
# If nginx already serves 80/443 (other sites on this server), add Riko to it instead of installing Caddy.
if systemctl is-active --quiet nginx; then PROXY=nginx; else PROXY=caddy; fi
echo "Domen: $DOMAIN  port: $PORT  proxy: $PROXY"
[ "$(id -u)" = 0 ] || { echo "sudo bilan ishga tushiring"; exit 1; }
[ -f "$APP/backend/requirements.txt" ] || { echo "Kod $APP da topilmadi"; exit 1; }

echo "==> 1/7 Tizim paketlari"
apt-get update -qq
apt-get install -y -qq python3-venv python3-pip git curl ca-certificates gnupg debian-keyring debian-archive-keyring apt-transport-https

echo "==> 2/7 Node.js 20"
if ! command -v node >/dev/null || [ "$(node -p 'process.versions.node.split(".")[0]')" -lt 18 ]; then
  curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
  apt-get install -y -qq nodejs
fi

echo "==> 3/7 HTTPS ($PROXY)"
if [ "$PROXY" = nginx ]; then
  apt-get install -y -qq certbot python3-certbot-nginx
elif ! command -v caddy >/dev/null; then
  curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/gpg.key | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -qq && apt-get install -y -qq caddy
fi

echo "==> 4/7 Python va frontend"
id riko >/dev/null 2>&1 || useradd --system --home "$APP" --shell /usr/sbin/nologin riko
python3 -m venv "$APP/.venv"
"$APP/.venv/bin/pip" install -q --upgrade pip
"$APP/.venv/bin/pip" install -q -r "$APP/backend/requirements.txt"
(cd "$APP/frontend" && npm ci --silent && npm run build --silent)
mkdir -p "$APP/data" "$APP/backend/media"

echo "==> 5/7 Sozlamalar (.env)"
ENV="$APP/.env"
if [ ! -f "$ENV" ]; then
  cp "$APP/.env.example" "$ENV"
  set_env() { python3 - "$ENV" "$1" "$2" <<'PY'
import sys, re
path, key, val = sys.argv[1:]
s = open(path).read()
s = re.sub(rf"(?m)^{key}=.*$", lambda m: f"{key}={val}", s)
open(path, "w").write(s)
PY
  }
  echo "Kalitlar faqat shu serverga yoziladi. Hech kimga, chatga ham yubormang."
  read -rsp "BOT_TOKEN (@BotFather): " v; echo; set_env BOT_TOKEN "$v"
  read -rp  "BOT_USERNAME (@ belgisisiz): " v; set_env BOT_USERNAME "${v#@}"
  read -rsp "ANTHROPIC_API_KEY (pullik, bo'sh qoldirsa bo'ladi): " v; echo; set_env ANTHROPIC_API_KEY "$v"
  read -rp  "Tekin AI: gemini / groq / openrouter [gemini]: " v; set_env FREE_AI_PROVIDER "${v:-gemini}"
  read -rsp "Tekin AI kaliti (bo'sh qoldirsa bo'ladi): " v; echo; set_env FREE_AI_API_KEY "$v"
  read -rsp "OPENAI_API_KEY (rasm uchun, bo'sh qoldirsa bo'ladi): " v; echo; set_env OPENAI_API_KEY "$v"
  read -rsp "REPLICATE_API_TOKEN (video uchun, bo'sh qoldirsa bo'ladi): " v; echo; set_env REPLICATE_API_TOKEN "$v"
  read -rp  "Sizning Telegram id'ingiz (admin, bo'sh qoldirsa bo'ladi): " v; set_env ADMIN_IDS "$v"
  set_env PUBLIC_BASE_URL "https://$DOMAIN"
  set_env DATABASE_URL "sqlite:///$APP/data/riko.db"
  set_env WEBHOOK_SECRET "$(python3 -c 'import secrets;print(secrets.token_urlsafe(32))')"
  set_env ENCRYPTION_KEY "$("$APP/.venv/bin/python" -c 'from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())')"
  set_env DEV_MODE false
else
  echo ".env bor, o'zgartirilmadi"
fi
chmod 600 "$ENV"
chown -R riko:riko "$APP"

echo "==> 6/7 Xizmatlar"
sed "s/--port 8000/--port $PORT/" "$APP/deploy/riko.service" > /etc/systemd/system/riko.service
command -v ufw >/dev/null && ufw status | grep -q active && ufw allow 80,443/tcp || true
systemctl daemon-reload
systemctl enable riko
systemctl restart riko
sleep 3
curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null && echo "Riko ishlayapti (port $PORT)"

if [ "$PROXY" = nginx ]; then
  # own file for this domain only; other sites are left untouched.
  # Written once: certbot adds the HTTPS block to it, so re-runs only update the port.
  if [ ! -f /etc/nginx/sites-available/riko ]; then
    sed -e "s/__DOMAIN__/$DOMAIN/g" -e "s/__PORT__/$PORT/g" "$APP/deploy/nginx-http.conf" > /etc/nginx/sites-available/riko
  else
    sed -i -E "s#127\.0\.0\.1:[0-9]+#127.0.0.1:$PORT#" /etc/nginx/sites-available/riko
  fi
  ln -sf /etc/nginx/sites-available/riko /etc/nginx/sites-enabled/riko
  nginx -t && systemctl reload nginx
  if ! grep -q "listen 443" /etc/nginx/sites-available/riko; then
    # first run gets a certificate; a later run with an existing one re-adds the HTTPS block
    certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos --register-unsafely-without-email --redirect --reinstall
  fi
  nginx -t && systemctl reload nginx
else
  mkdir -p /etc/systemd/system/caddy.service.d
  printf '[Service]\nEnvironment=RIKO_DOMAIN=%s\nEnvironment=RIKO_PORT=%s\n' "$DOMAIN" "$PORT" > /etc/systemd/system/caddy.service.d/riko.conf
  cp "$APP/deploy/Caddyfile" /etc/caddy/Caddyfile
  systemctl daemon-reload
  systemctl restart caddy
fi

echo "==> 7/7 Telegram botni ulash"
for i in 1 2 3 4 5 6; do
  if curl -fsS "https://$DOMAIN/api/health" >/dev/null 2>&1; then break; fi
  echo "HTTPS sertifikat kutilmoqda..."; sleep 10
done
(cd "$APP/backend" && sudo -u riko "$APP/.venv/bin/python" -m scripts.setup_bot)
# Riko premium emoji pack (once; needs ADMIN_IDS and that admin's /start in the bot)
if [ ! -f "$APP/data/riko_emoji.json" ] && grep -q '^ADMIN_IDS=[0-9]' "$APP/.env"; then
  (cd "$APP/backend" && sudo -u riko "$APP/.venv/bin/python" -m scripts.make_emoji_pack) \
    || echo "Emoji to'plami yasalmadi: keyinroq qo'lda ishga tushiring (README)."
fi

echo
echo "Tayyor! Telegram'da botingizga /start yozing."
echo "Loglar: journalctl -u riko -f"
