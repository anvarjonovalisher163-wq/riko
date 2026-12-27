# Riko — Telegram ichidagi shaxsiy AI agent

Riko — Telegram mini ilovasi va bot. Foydalanuvchi u bilan suhbatlashadi, Riko esa vazifalarni o'zi bajaradi:

| Imkoniyat | Qanday ishlaydi |
|---|---|
| **Chat + model tanlash** | Riko Lite / Pro / Max (Claude Haiku, Sonnet, Opus), ixtiyoriy GPT darajasi. Javob real vaqtda oqib keladi (SSE). Botga to'g'ridan-to'g'ri yozsa ham javob beradi. |
| **Eslatmalar ("men birinchi yozaman")** | "Ertaga 9:00 da dori ichishni eslat", "har 2 soatda suv ich". `agent` rejimida vaqti kelganda Riko vazifani o'zi bajaradi: internetdan kurs yoki ob-havoni topib yuboradi. |
| **Studiya** | Matndan rasm (OpenAI image API) va video (Replicate, masalan MiniMax). |
| **Sayt va taqdimot** | Claude bitta mustaqil HTML fayl yozadi, u `https://<domen>/s/<kod>` manzilida ochiladi. Chatda "shu saytga o'zgartirish kirit" deb tahrirlanadi. |
| **Telegram bot yasash** | Foydalanuvchi @BotFather tokenini va bot tavsifini beradi. Riko tizim ko'rsatmasini yozadi va bot chatlariga Claude orqali javob beradi. |
| **Kredit va tariflar** | Bitta valyuta — kredit. Sinov: 7 kun, 40 kredit. Tariflar va kredit paketlari **Telegram Stars** bilan sotiladi. 5 ta vazifani bajarganga +100 kredit. |

## Arxitektura

```
backend/   FastAPI + SQLAlchemy (SQLite/Postgres) + APScheduler
  app/llm/agent.py        agent tsikli: model -> asboblar -> model, tarix append-only saqlanadi
  app/llm/registry.py     model darajalari (Lite/Pro/Max/GPT)
  app/billing.py          kreditlar, tariflar, Stars mahsulotlari, narxlar (COSTS)
  app/services/           rasm, video, sayt, eslatma, foydalanuvchi botlari, Telegram API
  app/routers/            /api/... (mini ilova), /tg/<secret> (asosiy bot), /ub/<id> (foydalanuvchi botlari), /s/<slug> (saytlar)
  app/prompts/            Riko'ning barcha ko'rsatmalari (oddiy matn, tahrirlash mumkin)
frontend/  React + Vite mini ilova (Asosiy, Chat, Studiya, Loyihalar, Profil)
deploy/    systemd va nginx namunalari
```

Muhim qarorlar:

- **Kirish** — Telegram `initData` imzosi har so'rovda tekshiriladi (`telegram_auth.py`); parol va login yo'q.
- **Narxlar** `billing.py` dagi `COSTS`, `PLANS`, `PACKS` da. Stars narxlarini o'z iqtisodingizga moslang: API xarajati (ayniqsa Max model, video va saytlar) kredit narxidan oshib ketmasligi kerak.
- **Yaratilgan saytlar** CSP `sandbox` ostida ochiladi: sahifa skriptlari Riko API'siga foydalanuvchi nomidan murojaat qila olmaydi. Tarif tugasa sayt "vaqtincha o'chirilgan" sahifasini ko'rsatadi.
- **Foydalanuvchi bot tokenlari** `ENCRYPTION_KEY` bilan shifrlanib saqlanadi.
- **Bitta jarayon**: eslatmalar va videolarni tekshiradigan rejalashtiruvchi ilova ichida ishlaydi, shuning uchun uvicorn'ni `--workers` siz ishga tushiring.

## Lokal ishga tushirish

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env          # ANTHROPIC_API_KEY ni to'ldiring, DEV_MODE=true qiling

cd backend && uvicorn app.main:app --reload --port 8000
# boshqa terminalda:
cd frontend && npm install && VITE_DEV_USER=1 npm run dev
```

`http://localhost:5173` ni oching. `DEV_MODE=true` va `VITE_DEV_USER` Telegram'siz brauzerda sinash uchun. Serverda ikkalasi ham **o'chiq** bo'lishi shart.

Testlar: `cd backend && python -m pytest -q`

## Serverga o'rnatish (Ubuntu)

### Tez yo'l: bitta buyruq

Domen (masalan DuckDNS) server IP'siga qaratilgan, 80 va 443 portlar ochiq bo'lsa:

```bash
sudo git clone https://github.com/anvarjonovalisher163-wq/riko /opt/riko
sudo bash /opt/riko/deploy/install.sh rikoss.duckdns.org
```

Skript Node, Caddy (HTTPS sertifikatini o'zi oladi), Python muhitini o'rnatadi, frontendni yig'adi, kalitlarni so'raydi (ular faqat serverdagi `.env` ga yoziladi), xizmatni ishga tushiradi va botni ulaydi. Yangilash: `cd /opt/riko && sudo git pull && sudo bash deploy/install.sh rikoss.duckdns.org`.

### Qo'lda (nginx bilan)

1. Domen (masalan `riko.example.uz`) A-yozuvini serverga qarating. Telegram mini ilovalari faqat HTTPS bilan ishlaydi.
2. Kodni `/opt/riko` ga joylang, `riko` foydalanuvchisini yarating, `.venv` va `pip install -r backend/requirements.txt` qiling.
3. `cd frontend && npm ci && npm run build` — backend `frontend/dist` ni o'zi xizmat qiladi.
4. `/opt/riko/.env` ni to'ldiring: `BOT_TOKEN`, `BOT_USERNAME`, `WEBHOOK_SECRET`, `PUBLIC_BASE_URL`, `ANTHROPIC_API_KEY`, `ENCRYPTION_KEY`. Rasm va video kerak bo'lsa: `OPENAI_API_KEY`, `REPLICATE_API_TOKEN`.
5. `deploy/riko.service` → `/etc/systemd/system/`, `deploy/nginx.conf` → `/etc/nginx/sites-enabled/` (domenni almashtiring), `certbot --nginx -d riko.example.uz`.
6. `systemctl enable --now riko`
7. Botni ulang: `cd /opt/riko/backend && ../.venv/bin/python -m scripts.setup_bot`. U webhook, menyu tugmasi va buyruqlarni o'rnatadi.
8. @BotFather → Bot Settings → Configure Mini App → URL: `PUBLIC_BASE_URL`.

## Keyingi qadamlar

- Moderatsiya: yaratilgan saytlar uchun "shikoyat" tugmasi va admin paneli.
- Foydalanuvchi botlariga suhbat xotirasi (hozir har xabarga alohida javob beradi).
- Ovozli xabarlarni matnga aylantirish, PDF va rasmlarni tahlil qilish (Claude'ga fayl yuborish).
- Integratsiyalar: Gmail, Google Calendar, Notion (OAuth).
- Click/Payme orqali to'lov (Stars'dan tashqari).

## Riko premium emoji

Bot xabarlarida stiker o'rniga matn ichida Riko emojilari chiqadi. To'plamni yasash (bir marta):

```
cd /opt/riko/backend && sudo -u riko ../.venv/bin/python -m scripts.make_emoji_pack
```

Emojilar ko'rinishi uchun bot egasida Telegram Premium bo'lishi kerak (Bot API 9.4). Premium bo'lmasa, oddiy emoji chiqadi.

## Guruhda gaplashish

Guruh va izohlarda "Riko" deb murojaat qilinsa, Riko AI bilan javob beradi. AI ulanmagan yoki xato bersa, `backend/app/prompts/group_replies.json` lug'atidan javob tanlaydi: 100 dan ortiq mavzu, 2000 dan ortiq kalit so'z. Yozilish farqlari (kirill/lotin, o'/o, x/h, "salooom") o'zi taniladi. Xabardagi har bir mavzuga tartib bilan javob beriladi ("Assalomu alaykum, qalaysan?" — salom ham, hol-ahvol ham). Soat va sanani aytadi, oddiy misollarni hisoblaydi (`12*7 nechchi bo'ladi`), hazil, fakt, ertak va topishmoq aytadi.

## Konkurslar (kanal izohlarida)

Riko kanalning muhokama guruhida admin bo'lsa, har bir post izohlarini 14 kun (konkurs postlarini 60 kun) saqlaydi.
Obunani tekshirish uchun Riko kanalda ham admin bo'lishi kerak (huquqlar shart emas).

- Post matnida `#konkurs` bo'lsa, birinchi izohdan boshlab hisoblanadi. Belgini unutsangiz, izohlarda `/konkurs` deb yozing: hisob baribir birinchi izohdan.
- Har kim bir marta yozadi; ikki marta yozgan, adminlar, botlar va kanal nomidan yozganlar hisoblanmaydi. Riko'ga murojaatlar ("Riko", @username, Riko'ning javobiga javob) izoh hisoblanmaydi.
- `/golib [n]` tasodifiy g'olib(lar), obuna bo'lmaganlar va o'chirilgan izohlar o'tkazib yuboriladi; `/raqam N` boshqa random dasturdan olingan raqam; `/stop` yangi izohlarni to'xtatadi; `/royxat` raqamlangan ro'yxatni adminga shaxsiyda yuboradi; `/ishtirokchilar` o'sha ro'yxatni izohlarga hamma uchun chiqaradi.
- Qoidalarni har kim so'rashi mumkin: `/qoidalar` yoki "Riko, qoidalar qanaqa?" (bu savol ishtirok hisoblanmaydi, bir postda daqiqasiga bir marta javob beradi).
- Reaksiyalar avtomatik sanaladi (Riko o'rnatilgandan keyin qo'yilganlari): `/top [n]` eng ko'p reaksiya yig'gan izohlar, `/golib reaksiya` eng ko'p reaksiya olgan izoh g'olib. Har bir reaksiya hisoblanadi (bir odamning 3 ta reaksiyasi 3 ta), o'z izohiga qo'ygani va kanalga obuna bo'lmaganlarniki hisoblanmaydi. Teng bo'lsa, oldin yozilgan izoh yutadi.
