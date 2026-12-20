"""Ready-made site and bot templates: no AI, no waiting, no model limits.

The owner fills in a form (name, contacts, price list...). Sites are
rendered to static HTML here; template bots answer from that same data
with buttons. Every user-supplied value is escaped, so a template page
carries no code its owner wrote.
"""
from html import escape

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
_ABOUT = {"key": "about", "label": "Biz haqimizda", "type": "textarea", "max": 1200}
_CONTACTS = [
    {"key": "phone", "label": "Telefon", "type": "text", "max": 30, "placeholder": "+998 90 123 45 67"},
    {"key": "telegram", "label": "Telegram", "type": "text", "max": 40, "placeholder": "@username"},
    {"key": "instagram", "label": "Instagram", "type": "text", "max": 40, "placeholder": "username"},
    {"key": "address", "label": "Manzil", "type": "text", "max": 160},
    {"key": "hours", "label": "Ish vaqti", "type": "text", "max": 80, "placeholder": "Har kuni 9:00–21:00"},
]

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
    from . import site_templates

    bots = [{"key": k, "title": v["title"], "desc": v["desc"], "fields": v["fields"]} for k, v in BOT_TEMPLATES.items()]
    return {"sites": site_templates.specs(), "bots": bots, "categories": site_templates.CATEGORIES}


def clean(kind: str, template: str, data: dict) -> dict:
    """Keep only known fields, trimmed to their limits."""
    if kind == "site":
        from . import site_templates

        try:
            return site_templates.clean(template, data)
        except ValueError as e:
            raise TemplateError(str(e)) from e
    spec = BOT_TEMPLATES.get(template)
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
        else:
            out[f["key"]] = str(v or "").strip()[: f["max"]]
        if f.get("required") and not out[f["key"]]:
            raise TemplateError(f"«{f['label']}» to'ldirilmagan")
    return out


def render_site(template: str, data: dict) -> str:
    from . import site_templates

    return site_templates.render(template, data)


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
