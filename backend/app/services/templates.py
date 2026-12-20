"""Ready-made site and bot templates: no AI, no waiting, no model limits.

The owner fills in a form (name, contacts, price list...). Sites are
rendered to static HTML here; template bots answer from that same data
with buttons. Every user-supplied value is escaped, so a template page
carries no code its owner wrote.
"""
from html import escape
from urllib.parse import quote

THEMES = {
    "ink": ("#17181c", "#f4f5f7", "#5a6cf0"),
    "ocean": ("#0f3d63", "#eef5fb", "#1f8fd6"),
    "rose": ("#5b1f36", "#fbf1f4", "#e0507e"),
    "forest": ("#173d2c", "#eff7f1", "#2f9e63"),
    "sun": ("#4a2f05", "#fdf6e9", "#e8930c"),
}

ITEM_FIELDS = [
    {"key": "name", "label": "Nomi", "max": 80},
    {"key": "price", "label": "Narxi", "max": 40},
    {"key": "desc", "label": "Izoh", "max": 200},
]
FAQ_FIELDS = [
    {"key": "q", "label": "Savol", "max": 150},
    {"key": "a", "label": "Javob", "max": 600},
]

_NAME = {"key": "name", "label": "Nomi", "type": "text", "max": 80, "required": True,
         "placeholder": "Masalan: Gulzor do'koni"}
_TAGLINE = {"key": "tagline", "label": "Shior", "type": "text", "max": 140,
            "placeholder": "Bir jumlada: nima qilasiz?"}
_ABOUT = {"key": "about", "label": "Biz haqimizda", "type": "textarea", "max": 1200}
_CONTACTS = [
    {"key": "phone", "label": "Telefon", "type": "text", "max": 30, "placeholder": "+998 90 123 45 67"},
    {"key": "telegram", "label": "Telegram", "type": "text", "max": 40, "placeholder": "@username"},
    {"key": "instagram", "label": "Instagram", "type": "text", "max": 40, "placeholder": "username"},
    {"key": "address", "label": "Manzil", "type": "text", "max": 160},
    {"key": "hours", "label": "Ish vaqti", "type": "text", "max": 80, "placeholder": "Har kuni 9:00–21:00"},
]
_THEME = {"key": "theme", "label": "Rang", "type": "theme", "options": list(THEMES)}

SITE_TEMPLATES = {
    "card": {
        "title": "Biznes vizitka", "desc": "Xizmatlar, kontaktlar va xarita bitta sahifada",
        "items_label": "Xizmatlar",
        "fields": [_NAME, _TAGLINE, _ABOUT,
                   {"key": "items", "label": "Xizmatlar", "type": "list", "max": 20, "fields": ITEM_FIELDS},
                   *_CONTACTS, _THEME],
    },
    "menu": {
        "title": "Menyu / katalog", "desc": "Kafe, do'kon yoki oshxona uchun narxlar ro'yxati",
        "items_label": "Menyu",
        "fields": [_NAME, _TAGLINE,
                   {"key": "items", "label": "Mahsulotlar", "type": "list", "max": 60, "fields": ITEM_FIELDS,
                    "required": True},
                   _ABOUT, *_CONTACTS, _THEME],
    },
    "portfolio": {
        "title": "Portfolio", "desc": "Mutaxassis uchun: o'zi haqida, ishlari, bog'lanish",
        "items_label": "Ishlarim",
        "fields": [{**_NAME, "label": "Ism", "placeholder": "Masalan: Aziza Karimova"},
                   {**_TAGLINE, "label": "Kasb", "placeholder": "Grafik dizayner"},
                   {**_ABOUT, "label": "O'zim haqimda"},
                   {"key": "items", "label": "Ishlarim", "type": "list", "max": 20, "fields": ITEM_FIELDS},
                   *_CONTACTS[:3], _THEME],
    },
}

BOT_TEMPLATES = {
    "business": {
        "title": "Biznes bot", "desc": "Katalog, savol-javob, kontaktlar va arizalar: AI'siz, kreditsiz",
        "fields": [
            {**_NAME, "label": "Biznes nomi"},
            {"key": "welcome", "label": "Salomlashish matni", "type": "textarea", "max": 600,
             "placeholder": "Assalomu alaykum! Gulzor botiga xush kelibsiz."},
            _ABOUT,
            {"key": "items", "label": "Katalog", "type": "list", "max": 60, "fields": ITEM_FIELDS},
            {"key": "faq", "label": "Savol-javoblar", "type": "list", "max": 20, "fields": FAQ_FIELDS},
            *_CONTACTS,
            {"key": "orders", "label": "Ariza qabul qilish", "type": "toggle",
             "hint": "Mijoz yozgan ariza Riko orqali sizga keladi"},
        ],
    },
}


class TemplateError(ValueError):
    pass


def specs() -> dict:
    pack = lambda d: [{"key": k, **{f: v[f] for f in ("title", "desc", "fields")}} for k, v in d.items()]  # noqa: E731
    return {"sites": pack(SITE_TEMPLATES), "bots": pack(BOT_TEMPLATES), "themes": THEMES}


def clean(kind: str, template: str, data: dict) -> dict:
    """Keep only known fields, trimmed to their limits."""
    spec = (SITE_TEMPLATES if kind == "site" else BOT_TEMPLATES).get(template)
    if spec is None:
        raise TemplateError("Bunday shablon yo'q")
    if not isinstance(data, dict):
        raise TemplateError("Ma'lumot noto'g'ri")
    out: dict = {}
    for f in spec["fields"]:
        v = data.get(f["key"])
        t = f.get("type", "text")
        if t == "list":
            rows = []
            for row in (v if isinstance(v, list) else [])[: f["max"]]:
                if not isinstance(row, dict):
                    continue
                r = {sf["key"]: str(row.get(sf["key"]) or "").strip()[: sf["max"]] for sf in f["fields"]}
                if any(r.values()):
                    rows.append(r)
            out[f["key"]] = rows
        elif t == "toggle":
            out[f["key"]] = bool(v)
        elif t == "theme":
            out[f["key"]] = v if v in THEMES else "ink"
        else:
            out[f["key"]] = str(v or "").strip()[: f["max"]]
        if f.get("required") and not out[f["key"]]:
            raise TemplateError(f"«{f['label']}» to'ldirilmagan")
    return out


# ---------- sites ----------

def _tg_link(handle: str) -> str:
    h = handle.strip().lstrip("@").split("/")[-1]
    return f"https://t.me/{quote(h)}" if h else ""


def _ig_link(handle: str) -> str:
    h = handle.strip().lstrip("@").rstrip("/").split("/")[-1]
    return f"https://instagram.com/{quote(h)}" if h else ""


def _tel(phone: str) -> str:
    digits = "".join(c for c in phone if c.isdigit() or c == "+")
    return f"tel:{digits}" if digits else ""


def _para(text: str) -> str:
    return "".join(f"<p>{escape(p)}</p>" for p in text.split("\n") if p.strip())


def render_site(template: str, d: dict) -> str:
    spec = SITE_TEMPLATES[template]
    dark, light, accent = THEMES.get(d.get("theme"), THEMES["ink"])
    e = lambda k: escape(d.get(k) or "")  # noqa: E731

    buttons = []
    if d.get("phone"):
        buttons.append(f'<a class="btn" href="{escape(_tel(d["phone"]))}">📞 Qo\'ng\'iroq</a>')
    if d.get("telegram"):
        buttons.append(f'<a class="btn ghost" href="{escape(_tg_link(d["telegram"]))}" target="_blank" '
                       f'rel="noopener">✈️ Telegram</a>')

    items = d.get("items") or []
    def card(i: dict) -> str:
        price = f'<span class="price">{escape(i["price"])}</span>' if i.get("price") else ""
        desc = f'<p>{escape(i["desc"])}</p>' if i.get("desc") else ""
        return f'<div class="item"><div class="row"><b>{escape(i["name"])}</b>{price}</div>{desc}</div>'

    cards = "".join(card(i) for i in items)
    grid_cls = "list" if template == "menu" else "grid"

    contacts = []
    if d.get("phone"):
        contacts.append(f'<a href="{escape(_tel(d["phone"]))}">📞 {e("phone")}</a>')
    if d.get("telegram"):
        contacts.append(f'<a href="{escape(_tg_link(d["telegram"]))}" target="_blank" rel="noopener">✈️ {e("telegram")}</a>')
    if d.get("instagram"):
        contacts.append(f'<a href="{escape(_ig_link(d["instagram"]))}" target="_blank" rel="noopener">📷 {e("instagram")}</a>')
    if d.get("address"):
        maps = "https://www.google.com/maps/search/?api=1&query=" + quote(d["address"])
        contacts.append(f'<a href="{escape(maps)}" target="_blank" rel="noopener">📍 {e("address")}</a>')
    if d.get("hours"):
        contacts.append(f"<span>🕘 {e('hours')}</span>")

    sections = []
    about_title = "O'zim haqimda" if template == "portfolio" else "Biz haqimizda"
    if template == "menu" and cards:
        sections.append(f'<section><h2>{spec["items_label"]}</h2><div class="{grid_cls}">{cards}</div></section>')
    if d.get("about"):
        sections.append(f"<section><h2>{about_title}</h2>{_para(d['about'])}</section>")
    if template != "menu" and cards:
        sections.append(f'<section><h2>{spec["items_label"]}</h2><div class="{grid_cls}">{cards}</div></section>')
    if contacts:
        sections.append(f'<section><h2>Bog\'lanish</h2><div class="contacts">{"".join(contacts)}</div></section>')

    initial = escape((d.get("name") or "?")[:1].upper())
    return f"""<!DOCTYPE html><html lang="uz"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e("name")}</title><meta name="description" content="{e("tagline")}">
<style>
:root{{--dark:{dark};--light:{light};--accent:{accent}}}
*{{box-sizing:border-box}}body{{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
background:var(--light);color:#1c1d21;line-height:1.55}}
.hero{{background:var(--dark);color:#fff;padding:56px 22px 64px;text-align:center;border-radius:0 0 32px 32px}}
.logo{{width:72px;height:72px;border-radius:24px;background:var(--accent);display:grid;place-items:center;
font-size:32px;font-weight:800;margin:0 auto 18px}}
h1{{margin:0 0 8px;font-size:clamp(28px,7vw,44px);letter-spacing:-.02em}}
.tag{{margin:0 auto;max-width:560px;opacity:.8;font-size:17px}}
.cta{{display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin-top:24px}}
.btn{{background:var(--accent);color:#fff;text-decoration:none;padding:12px 20px;border-radius:999px;font-weight:600}}
.btn.ghost{{background:rgba(255,255,255,.12)}}
main{{max-width:760px;margin:0 auto;padding:8px 18px 72px}}
section{{background:#fff;border-radius:24px;padding:22px;margin-top:18px;box-shadow:0 6px 24px rgba(0,0,0,.05)}}
h2{{margin:0 0 12px;font-size:20px}}section p{{margin:6px 0;color:#4a4c55}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px}}
.list{{display:flex;flex-direction:column;gap:10px}}
.item{{background:var(--light);border-radius:18px;padding:14px 16px}}
.row{{display:flex;justify-content:space-between;gap:12px;align-items:baseline}}
.price{{color:var(--accent);font-weight:700;white-space:nowrap}}.item p{{font-size:14px;margin:4px 0 0}}
.contacts{{display:flex;flex-direction:column;gap:10px}}
.contacts a,.contacts span{{color:#1c1d21;text-decoration:none;background:var(--light);padding:12px 14px;border-radius:16px}}
footer{{text-align:center;color:#888;font-size:13px;padding:0 0 40px}}
</style></head><body>
<header class="hero"><div class="logo">{initial}</div><h1>{e("name")}</h1>
{f'<p class="tag">{e("tagline")}</p>' if d.get("tagline") else ""}
{f'<div class="cta">{"".join(buttons)}</div>' if buttons else ""}</header>
<main>{"".join(sections)}</main>
<footer>© {e("name")}</footer>
</body></html>"""


# ---------- bots ----------

BTN_CATALOG = "🛍 Katalog"
BTN_FAQ = "❓ Savol-javob"
BTN_CONTACT = "📞 Bog'lanish"
BTN_ORDER = "✍️ Ariza qoldirish"
ORDER_PROMPT = "✍️ Arizangizni bitta xabarda yozing: ism, telefon va nima kerakligi."


def bot_keyboard(d: dict) -> dict:
    rows, row = [], []
    for label, show in ((BTN_CATALOG, d.get("items")), (BTN_FAQ, d.get("faq")),
                        (BTN_CONTACT, True), (BTN_ORDER, d.get("orders"))):
        if show:
            row.append({"text": label})
            if len(row) == 2:
                rows.append(row)
                row = []
    if row:
        rows.append(row)
    return {"keyboard": rows, "resize_keyboard": True, "is_persistent": True}


def bot_welcome(d: dict) -> str:
    text = d.get("welcome") or f"Assalomu alaykum! {d.get('name') or ''} botiga xush kelibsiz."
    parts = [escape(text)]
    if d.get("about"):
        parts.append(escape(d["about"]))
    parts.append("Quyidagi tugmalardan birini tanlang 👇")
    return "\n\n".join(parts)


def bot_catalog(d: dict) -> str:
    items = d.get("items") or []
    if not items:
        return "Katalog hozircha bo'sh."
    lines = [f"<b>🛍 {escape(d.get('name') or 'Katalog')}</b>", ""]
    for i in items:
        head = f"• <b>{escape(i['name'])}</b>" + (f" — {escape(i['price'])}" if i.get("price") else "")
        lines.append(head)
        if i.get("desc"):
            lines.append(f"  <i>{escape(i['desc'])}</i>")
    return "\n".join(lines)


def bot_faq(d: dict) -> str:
    faq = d.get("faq") or []
    if not faq:
        return "Savol-javoblar hozircha yo'q."
    return "\n\n".join(f"<b>❓ {escape(f['q'])}</b>\n{escape(f['a'])}" for f in faq)


def bot_contacts(d: dict) -> str:
    lines = [f"<b>📞 {escape(d.get('name') or 'Bog‘lanish')}</b>"]
    for key, icon in (("phone", "📞"), ("telegram", "✈️"), ("instagram", "📷"), ("address", "📍"), ("hours", "🕘")):
        if d.get(key):
            lines.append(f"{icon} {escape(d[key])}")
    return "\n".join(lines) if len(lines) > 1 else "Kontaktlar hozircha kiritilmagan."


def _words(s: str) -> set[str]:
    return {w for w in "".join(c.lower() if c.isalnum() else " " for c in s).split() if len(w) > 2}


def match_faq(d: dict, text: str) -> str | None:
    """Best FAQ answer for a free-form question, if the words overlap enough."""
    asked = _words(text)
    if not asked:
        return None
    best, score = None, 0.0
    for f in d.get("faq") or []:
        q = _words(f["q"])
        if not q:
            continue
        s = len(asked & q) / len(q)
        if s > score:
            best, score = f, s
    if best and score >= 0.5:
        return f"<b>❓ {escape(best['q'])}</b>\n{escape(best['a'])}"
    return None


def chunks(text: str, limit: int = 3800) -> list[str]:
    """Split on line breaks so an HTML tag is never cut in half."""
    out, cur = [], ""
    for line in text.split("\n"):
        if cur and len(cur) + len(line) + 1 > limit:
            out.append(cur)
            cur = ""
        cur = f"{cur}\n{line}" if cur else line[:limit]
    return [*out, cur] if cur else out or [""]
