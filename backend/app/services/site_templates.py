"""Catalog of ready-made site templates (no AI).

Each template is a layout + palette set + the form fields it asks for +
sample data shown in the catalog preview. Pages are rendered here from
the owner's data; every value is escaped and images may only point at
Riko's own uploads, so a template page carries nothing its owner wrote
as code.
"""
import re
from datetime import datetime
from html import escape
from urllib.parse import quote

# ---------- fields ----------

F_ITEM = {"name": ("Nomi", 80), "price": ("Narxi", 40), "desc": ("Izoh", 240), "category": ("Bo'lim", 40),
          "image": ("Rasm", 200), "meta": ("Qo'shimcha", 60)}


def _list(key, label, sub, max_rows=30, required=False, sub_labels=None):
    sub_labels = sub_labels or {}
    return {"key": key, "label": label, "type": "list", "max": max_rows, "required": required,
            "fields": [{"key": s, "label": sub_labels.get(s, F_ITEM.get(s, (s, 0))[0]),
                        "max": F_ITEM.get(s, ("", 200))[1] or 200,
                        **({"type": "image"} if s == "image" else {})} for s in sub]}


def _t(key, label, max_len=120, **kw):
    return {"key": key, "label": label, "type": "text", "max": max_len, **kw}


NAME = _t("name", "Nomi", 80, required=True)
TAGLINE = _t("tagline", "Shior", 160)
ABOUT = {"key": "about", "label": "Biz haqimizda", "type": "textarea", "max": 1500}
LOGO = {"key": "logo", "label": "Logotip", "type": "image"}
COVER = {"key": "cover", "label": "Asosiy rasm", "type": "image"}
PHONE = _t("phone", "Telefon", 30, placeholder="+998 90 123 45 67")
TG = _t("telegram", "Telegram", 40, placeholder="@username")
IG = _t("instagram", "Instagram", 40, placeholder="username")
ADDRESS = _t("address", "Manzil", 160)
HOURS = _t("hours", "Ish vaqti", 80, placeholder="Har kuni 9:00 dan 21:00 gacha")
CONTACTS = [PHONE, TG, IG, ADDRESS, HOURS]
STATS = _list("stats", "Raqamlar", ["name", "price"], 4, sub_labels={"name": "Izoh", "price": "Raqam"})
REVIEWS = _list("reviews", "Mijozlar fikri", ["name", "desc"], 6, sub_labels={"name": "Ism", "desc": "Fikr"})
FAQ = _list("faq", "Savol-javob", ["name", "desc"], 10, sub_labels={"name": "Savol", "desc": "Javob"})
TEAM = _list("team", "Jamoa", ["name", "meta", "image"], 8, sub_labels={"name": "Ism", "meta": "Lavozimi"})
DATE = {"key": "date", "label": "Sana va vaqt", "type": "datetime"}
PROGRAM = _list("program", "Dastur", ["meta", "name", "desc"], 12,
                sub_labels={"meta": "Vaqt", "name": "Nima bo'ladi", "desc": "Izoh"})
LINKS = _list("links", "Havolalar", ["name", "meta"], 12, sub_labels={"name": "Matn", "meta": "Havola (https://…)"})

CATEGORIES = ["Biznes", "Ovqat", "Go'zallik", "Ta'lim", "Shaxsiy", "Tadbir"]

FONTS = {
    "manrope": ("Manrope:wght@400;600;800", "'Manrope'", "'Manrope'"),
    "playfair": ("Playfair+Display:wght@500;700&family=Inter:wght@400;600", "'Playfair Display',serif", "'Inter'"),
    "cormorant": ("Cormorant+Garamond:wght@500;700&family=Manrope:wght@400;600", "'Cormorant Garamond',serif", "'Manrope'"),
    "inter": ("Inter:wght@400;600;800", "'Inter'", "'Inter'"),
    "unbounded": ("Unbounded:wght@500;800&family=Inter:wght@400;600", "'Unbounded'", "'Inter'"),
    "grotesk": ("Space+Grotesk:wght@400;600;700", "'Space Grotesk'", "'Space Grotesk'"),
    "vibes": ("Great+Vibes&family=Cormorant+Garamond:wght@400;600", "'Great Vibes',cursive", "'Cormorant Garamond',serif"),
    "rubik": ("Rubik:wght@400;600;800", "'Rubik'", "'Rubik'"),
    "sourceserif": ("Source+Serif+4:opsz,wght@8..60,600&family=Inter:wght@400;600", "'Source Serif 4',serif", "'Inter'"),
    "oswald": ("Oswald:wght@500;700&family=Inter:wght@400;600", "'Oswald'", "'Inter'"),
}

# palette: bg, text, card, accent, soft (muted surface), hero bg, hero text
P = lambda bg, fg, card, acc, soft, hero, hero_fg: dict(bg=bg, fg=fg, card=card, acc=acc, soft=soft, hero=hero, hero_fg=hero_fg)  # noqa: E731

TEMPLATES: dict[str, dict] = {
    "shop": {
        "title": "Onlayn do'kon", "category": "Biznes", "layout": "shop", "font": "manrope", "art": "🛍️",
        "desc": "Mahsulotlar rasmi, narxi va buyurtma tugmasi",
        "palettes": {"coral": P("#fff7f3", "#2a1a14", "#ffffff", "#ff6a3d", "#ffe9df", "#ffe1d3", "#2a1a14"),
                     "mint": P("#f2fbf7", "#10261d", "#ffffff", "#12a46b", "#dcf5ea", "#d4f1e4", "#10261d"),
                     "night": P("#0f1115", "#f3f4f6", "#191c22", "#8b7bff", "#22252d", "#191c22", "#f3f4f6")},
        "fields": [NAME, TAGLINE, LOGO, COVER,
                   _list("items", "Mahsulotlar", ["name", "price", "desc", "image"], 60, True),
                   ABOUT, REVIEWS, *CONTACTS],
        "sample": {"name": "Bahor gullari", "tagline": "Toshkent bo'ylab 2 soatda yetkazib beramiz",
                   "items": [{"name": "Atirgul guldastasi", "price": "250 000 so'm", "desc": "25 ta qizil atirgul"},
                             {"name": "Lola savati", "price": "180 000 so'm", "desc": "Bahorgi lolalar"},
                             {"name": "Kungaboqar", "price": "120 000 so'm", "desc": "Quyoshli kayfiyat"},
                             {"name": "Orxideya", "price": "320 000 so'm", "desc": "Tuvakda, uzoq turadi"}],
                   "about": "2015-yildan beri gul sotamiz. Har kuni yangi gullar.",
                   "reviews": [{"name": "Malika", "desc": "Guldasta rasmdagidan ham chiroyli keldi!"}],
                   "phone": "+998 90 123 45 67", "telegram": "@bahorgullari", "hours": "Har kuni 8:00 dan 22:00 gacha"},
    },
    "restaurant": {
        "title": "Restoran / kafe", "category": "Ovqat", "layout": "restaurant", "font": "playfair", "art": "🍽️",
        "desc": "Bo'limlarga ajratilgan menyu, nafis dizayn",
        "palettes": {"noir": P("#14110f", "#f4ede4", "#1d1915", "#d4a35a", "#26211c", "#0d0b0a", "#f4ede4"),
                     "olive": P("#f6f3ea", "#2b2a1f", "#fffdf6", "#6b7d3a", "#ebe6d3", "#2b2a1f", "#f6f3ea"),
                     "wine": P("#fbf5f2", "#2c1418", "#ffffff", "#8e2436", "#f3e4e2", "#2c1418", "#fbf5f2")},
        "fields": [NAME, TAGLINE, COVER,
                   _list("items", "Menyu", ["category", "name", "price", "desc"], 80, True),
                   ABOUT, *CONTACTS],
        "sample": {"name": "Choyxona Navro'z", "tagline": "Milliy taomlar, uydagidek mazali",
                   "items": [{"category": "Asosiy taomlar", "name": "To'y oshi", "price": "45 000", "desc": "Devzira guruch, qazi, bedana tuxum"},
                             {"category": "Asosiy taomlar", "name": "Qozon kabob", "price": "60 000", "desc": "Qo'y go'shti, kartoshka"},
                             {"category": "Asosiy taomlar", "name": "Manti", "price": "35 000", "desc": "5 dona, qatiq bilan"},
                             {"category": "Salatlar", "name": "Achchiq-chuchuk", "price": "15 000"},
                             {"category": "Ichimliklar", "name": "Ko'k choy", "price": "8 000", "desc": "Choynakda"}],
                   "about": "Oilaviy choyxona: 120 o'rin, alohida xonalar, to'ylar uchun buyurtma.",
                   "phone": "+998 71 200 00 00", "address": "Toshkent, Chilonzor 9-kvartal", "hours": "10:00 dan 23:00 gacha"},
    },
    "salon": {
        "title": "Go'zallik saloni", "category": "Go'zallik", "layout": "salon", "font": "cormorant", "art": "💅",
        "desc": "Xizmatlar narxi, ustalar va yozilish tugmasi",
        "palettes": {"blush": P("#fdf6f4", "#3a2a2c", "#ffffff", "#c9767f", "#f7e6e4", "#f7e6e4", "#3a2a2c"),
                     "lilac": P("#f8f5fc", "#2e2638", "#ffffff", "#8a6bbf", "#ece5f6", "#ece5f6", "#2e2638"),
                     "sand": P("#faf6f0", "#33291f", "#ffffff", "#b08655", "#efe5d6", "#efe5d6", "#33291f")},
        "fields": [NAME, TAGLINE, COVER,
                   _list("items", "Xizmatlar", ["name", "price", "meta", "desc"], 40, True, {"meta": "Davomiyligi"}),
                   TEAM, REVIEWS, ABOUT, *CONTACTS],
        "sample": {"name": "Lola Beauty", "tagline": "Sizning go'zalligingiz: bizning san'atimiz",
                   "items": [{"name": "Manikyur + gel lak", "price": "120 000", "meta": "1 soat"},
                             {"name": "Soch turmagi", "price": "200 000", "meta": "1,5 soat"},
                             {"name": "Yuz parvarishi", "price": "250 000", "meta": "1 soat", "desc": "Tozalash, niqob, massaj"},
                             {"name": "Kiprik uzaytirish", "price": "180 000", "meta": "2 soat"}],
                   "team": [{"name": "Dilnoza", "meta": "Stilist"}, {"name": "Gulnora", "meta": "Manikyur ustasi"}],
                   "reviews": [{"name": "Sevara", "desc": "Har safar zo'r natija, rahmat qizlar!"}],
                   "telegram": "@lolabeauty", "phone": "+998 93 111 22 33", "hours": "9:00 dan 20:00 gacha, dushanba dam"},
    },
    "clinic": {
        "title": "Klinika / shifokor", "category": "Biznes", "layout": "clinic", "font": "sourceserif", "art": "🩺",
        "desc": "Xizmatlar, shifokorlar, ish vaqti, qabulga yozilish",
        "palettes": {"blue": P("#f4f8fc", "#13243a", "#ffffff", "#2a7de1", "#e3eefb", "#e3eefb", "#13243a"),
                     "teal": P("#f2fafa", "#0f2a2b", "#ffffff", "#12928f", "#dcf1f0", "#dcf1f0", "#0f2a2b")},
        "fields": [NAME, TAGLINE, COVER, STATS,
                   _list("items", "Xizmatlar", ["name", "price", "desc"], 30),
                   {**TEAM, "label": "Shifokorlar"}, FAQ, ABOUT, *CONTACTS],
        "sample": {"name": "Sog'lom Hayot klinikasi", "tagline": "Butun oila uchun ishonchli tibbiyot",
                   "stats": [{"price": "15+", "name": "yillik tajriba"}, {"price": "20", "name": "shifokor"}, {"price": "30 000+", "name": "bemor"}],
                   "items": [{"name": "Terapevt ko'rigi", "price": "100 000"},
                             {"name": "UZI tekshiruv", "price": "150 000"},
                             {"name": "Tahlillar", "price": "50 000 dan"},
                             {"name": "Stomatologiya", "price": "200 000 dan"}],
                   "team": [{"name": "Dr. Akmal Rahimov", "meta": "Kardiolog"}, {"name": "Dr. Nigora Aliyeva", "meta": "Pediatr"}],
                   "faq": [{"name": "Navbatsiz qabul bormi?", "desc": "Ha, 8:00 dan 10:00 gacha oralig'ida."}],
                   "phone": "+998 71 123 45 67", "address": "Toshkent, Yunusobod 4", "hours": "Dushanbadan shanbagacha 8:00 dan 18:00 gacha"},
    },
    "courses": {
        "title": "O'quv markaz", "category": "Ta'lim", "layout": "courses", "font": "unbounded", "art": "🎓",
        "desc": "Kurslar, narxlar, natijalar va savol-javob",
        "palettes": {"violet": P("#f6f4ff", "#1c1638", "#ffffff", "#6c4cf5", "#ebe6ff", "#1c1638", "#ffffff"),
                     "sunny": P("#fffbef", "#2a2107", "#ffffff", "#f2a900", "#fff1c4", "#2a2107", "#fffbef"),
                     "sky": P("#f2f8ff", "#0d2140", "#ffffff", "#1d8cf8", "#dfeeff", "#0d2140", "#ffffff")},
        "fields": [NAME, TAGLINE, COVER, STATS,
                   _list("items", "Kurslar", ["name", "price", "meta", "desc"], 30, True, {"meta": "Davomiyligi"}),
                   {**TEAM, "label": "Ustozlar"}, REVIEWS, FAQ, *CONTACTS],
        "sample": {"name": "Ilm Akademiyasi", "tagline": "IELTS, IT va matematika: natija kafolati bilan",
                   "stats": [{"price": "1 200+", "name": "bitiruvchi"}, {"price": "7.5", "name": "o'rtacha IELTS"}, {"price": "95%", "name": "grant"}],
                   "items": [{"name": "IELTS intensiv", "price": "600 000 / oy", "meta": "3 oy"},
                             {"name": "Frontend dasturlash", "price": "800 000 / oy", "meta": "6 oy"},
                             {"name": "Matematika (DTM)", "price": "450 000 / oy", "meta": "8 oy"}],
                   "reviews": [{"name": "Jahongir", "desc": "3 oyda IELTS 7.0 oldim!"}],
                   "faq": [{"name": "Bepul sinov darsi bormi?", "desc": "Ha, birinchi dars bepul."}],
                   "telegram": "@ilmakademiya", "phone": "+998 90 777 77 77"},
    },
    "portfolio": {
        "title": "Portfolio", "category": "Shaxsiy", "layout": "portfolio", "font": "grotesk", "art": "🎨",
        "desc": "Dizayner, fotograf yoki dasturchi uchun ishlar galereyasi",
        "palettes": {"mono": P("#0c0c0d", "#f2f2f2", "#161618", "#c8ff3d", "#1f1f22", "#0c0c0d", "#f2f2f2"),
                     "paper": P("#f4f1ea", "#151515", "#ffffff", "#ff4d2e", "#e8e3d8", "#f4f1ea", "#151515")},
        "fields": [{**NAME, "label": "Ism"}, {**TAGLINE, "label": "Kasbi"}, {**LOGO, "label": "Surat"},
                   {**ABOUT, "label": "O'zim haqimda"}, STATS,
                   _list("items", "Ishlarim", ["name", "meta", "desc", "image"], 24, sub_labels={"meta": "Yil / mijoz"}),
                   REVIEWS, PHONE, TG, IG],
        "sample": {"name": "Aziza Karimova", "tagline": "Brend va UI dizayner",
                   "about": "6 yildan beri brendlar uchun logotip, qadoq va ilova dizayni qilaman.",
                   "stats": [{"price": "80+", "name": "loyiha"}, {"price": "6", "name": "yil tajriba"}],
                   "items": [{"name": "Somsa House brendi", "meta": "2026"},
                             {"name": "Fintech ilova UI", "meta": "2025"},
                             {"name": "Choy qadog'i", "meta": "2025"},
                             {"name": "Kitob muqovasi", "meta": "2024"}],
                   "telegram": "@aziza_design", "instagram": "aziza.design"},
    },
    "company": {
        "title": "Kompaniya", "category": "Biznes", "layout": "company", "font": "manrope", "art": "🏢",
        "desc": "Klassik biznes sayt: xizmatlar, raqamlar, fikrlar",
        "palettes": {"navy": P("#f5f7fb", "#121a2b", "#ffffff", "#2f5bea", "#e6ecfb", "#121a2b", "#ffffff"),
                     "emerald": P("#f3f8f5", "#0f2219", "#ffffff", "#15955f", "#ddefe5", "#0f2219", "#ffffff"),
                     "graphite": P("#f5f5f4", "#1c1c1a", "#ffffff", "#e0642b", "#e9e8e4", "#1c1c1a", "#ffffff")},
        "fields": [NAME, TAGLINE, LOGO, COVER, STATS,
                   _list("items", "Xizmatlar", ["name", "desc", "price"], 20),
                   ABOUT, REVIEWS, FAQ, *CONTACTS],
        "sample": {"name": "Mustahkam Qurilish", "tagline": "Uy va ofislarni kalit topshirishgacha quramiz",
                   "stats": [{"price": "12", "name": "yil bozorda"}, {"price": "340", "name": "obyekt"}, {"price": "5 yil", "name": "kafolat"}],
                   "items": [{"name": "Uy qurilishi", "desc": "Loyihadan kalitgacha"},
                             {"name": "Ta'mirlash", "desc": "Yevro va dizaynerlik ta'miri"},
                             {"name": "Loyihalash", "desc": "3D vizualizatsiya bilan"}],
                   "reviews": [{"name": "Rustam aka", "desc": "Uyimizni muddatidan oldin topshirishdi."}],
                   "phone": "+998 90 000 11 22", "address": "Samarqand sh., Registon ko'chasi", "hours": "Dushanbadan shanbagacha 9:00 dan 18:00 gacha"},
    },
    "master": {
        "title": "Usta / xizmat", "category": "Biznes", "layout": "master", "font": "rubik", "art": "🔧",
        "desc": "Santexnik, elektrik, ta'mirchi: narxlar va bitta tugmada qo'ng'iroq",
        "palettes": {"yellow": P("#fffbea", "#1a1a1a", "#ffffff", "#ffc400", "#fff1b8", "#1a1a1a", "#fffbea"),
                     "orange": P("#fff6ef", "#22160d", "#ffffff", "#ff7a1a", "#ffe6d2", "#22160d", "#fff6ef")},
        "fields": [{**NAME, "label": "Ism yoki brend"}, TAGLINE, {**LOGO, "label": "Surat"},
                   _list("items", "Xizmatlar va narxlar", ["name", "price"], 40, True),
                   _list("works", "Ishlardan namunalar", ["name", "image"], 12),
                   ABOUT, REVIEWS, PHONE, TG, {**ADDRESS, "label": "Hudud"}, HOURS],
        "sample": {"name": "Usta Bahrom", "tagline": "Santexnika ishlari: 1 soatda yetib boraman",
                   "items": [{"name": "Kran almashtirish", "price": "80 000"}, {"name": "Unitaz o'rnatish", "price": "150 000"},
                             {"name": "Quvur tozalash", "price": "100 000"}, {"name": "Isitish tizimi", "price": "kelishilgan"}],
                   "about": "15 yillik tajriba. Ishga 1 yil kafolat beraman.",
                   "reviews": [{"name": "Shahlo opa", "desc": "Tez va toza ishladilar."}],
                   "phone": "+998 99 555 44 33", "address": "Toshkent shahri", "hours": "24/7"},
    },
    "fitness": {
        "title": "Fitnes zal / sport", "category": "Go'zallik", "layout": "fitness", "font": "oswald", "art": "🏋️",
        "desc": "Abonementlar, murabbiylar, jadval",
        "palettes": {"neon": P("#0b0d10", "#f1f3f5", "#15181d", "#b6ff00", "#1e2229", "#0b0d10", "#f1f3f5"),
                     "red": P("#0f0f10", "#f5f5f5", "#1a1a1c", "#ff3b3b", "#242427", "#0f0f10", "#f5f5f5")},
        "fields": [NAME, TAGLINE, COVER, STATS,
                   _list("items", "Abonementlar", ["name", "price", "meta", "desc"], 6, True,
                         {"meta": "Muddat", "desc": "Nimalar kiradi (har birini yangi qatorda)"}),
                   {**TEAM, "label": "Murabbiylar"}, _list("program", "Jadval", ["meta", "name"], 12,
                                                          sub_labels={"meta": "Kun / vaqt", "name": "Mashg'ulot"}),
                   *CONTACTS],
        "sample": {"name": "Kuch Fitness", "tagline": "Kuchli tana, kuchli iroda",
                   "stats": [{"price": "1 500 m²", "name": "zal"}, {"price": "24/7", "name": "ochiq"}],
                   "items": [{"name": "Oylik", "price": "350 000", "meta": "1 oy", "desc": "Trenajyor zali\nDush va shkaf"},
                             {"name": "Premium", "price": "900 000", "meta": "3 oy", "desc": "Hamma zallar\nBasseyn\n2 ta shaxsiy mashg'ulot"},
                             {"name": "Yillik", "price": "3 000 000", "meta": "12 oy", "desc": "Hamma imkoniyatlar\nMehmon olib kelish"}],
                   "program": [{"meta": "Du / Cho / Ju 19:00", "name": "Crossfit"}, {"meta": "Se / Pa 18:00", "name": "Yoga"}],
                   "phone": "+998 90 999 88 77", "address": "Toshkent, Mirzo Ulug'bek"},
    },
    "wedding": {
        "title": "To'y taklifnomasi", "category": "Tadbir", "layout": "wedding", "font": "vibes", "art": "💍",
        "desc": "Kelin-kuyov ismlari, sana, qolgan vaqt, manzil xaritasi",
        "palettes": {"ivory": P("#fbf8f3", "#3b3128", "#ffffff", "#b8955a", "#f2eadc", "#fbf8f3", "#3b3128"),
                     "sage": P("#f5f7f2", "#2c3327", "#ffffff", "#7d9271", "#e5ebdf", "#f5f7f2", "#2c3327"),
                     "rose": P("#fdf6f6", "#3d2a2c", "#ffffff", "#c98b8f", "#f6e5e5", "#fdf6f6", "#3d2a2c")},
        "fields": [_t("name", "Kelin va kuyov", 80, required=True, placeholder="Jasur & Madina"),
                   _t("tagline", "Taklif matni", 300), COVER, DATE,
                   _t("place", "To'yxona nomi", 100), ADDRESS, PROGRAM, PHONE],
        "sample": {"name": "Jasur & Madina", "tagline": "Hayotimizning eng baxtli kunida siz ham yonimizda bo'ling!",
                   "date": "2027-06-12T18:00", "place": "Oqsaroy to'yxonasi", "address": "Toshkent, Yakkasaroy",
                   "program": [{"meta": "18:00", "name": "Mehmonlarni kutib olish"}, {"meta": "19:00", "name": "Kelin salom"},
                               {"meta": "20:00", "name": "Bayram dasturxoni"}],
                   "phone": "+998 90 123 00 00"},
    },
    "event": {
        "title": "Tadbir / konferensiya", "category": "Tadbir", "layout": "event", "font": "unbounded", "art": "🎤",
        "desc": "Sana, dastur, ma'ruzachilar, ro'yxatdan o'tish",
        "palettes": {"electric": P("#0d0b1f", "#f3f1ff", "#17142e", "#ff4fd8", "#221e3d", "#0d0b1f", "#f3f1ff"),
                     "lime": P("#f7f9ef", "#141a05", "#ffffff", "#5b8c00", "#e8f0d0", "#141a05", "#f7f9ef")},
        "fields": [NAME, TAGLINE, COVER, DATE, _t("place", "Joy", 100), ADDRESS, ABOUT, PROGRAM,
                   {**TEAM, "label": "Ma'ruzachilar"}, _t("register", "Ro'yxatdan o'tish havolasi", 200,
                                                          placeholder="https://t.me/… yoki forma havolasi"),
                   FAQ, PHONE, TG],
        "sample": {"name": "IT Meetup Toshkent", "tagline": "AI, startaplar va dasturlash haqida bir kun",
                   "date": "2027-03-20T10:00", "place": "IT Park", "address": "Toshkent, Mirzo Ulug'bek",
                   "program": [{"meta": "10:00", "name": "Ochilish"}, {"meta": "10:30", "name": "AI agentlar amalda"},
                               {"meta": "13:00", "name": "Networking va tushlik"}],
                   "team": [{"name": "Sardor Usmonov", "meta": "CTO"}, {"name": "Laylo Qodirova", "meta": "AI tadqiqotchi"}],
                   "telegram": "@itmeetup_uz"},
    },
    "links": {
        "title": "Havolalar sahifasi", "category": "Shaxsiy", "layout": "links", "font": "manrope", "art": "🔗",
        "desc": "Blogger uchun: surat va barcha havolalar bitta sahifada",
        "palettes": {"sunset": P("#fff4ec", "#2b1a12", "#ffffff", "#ff6b4a", "#ffe3d4", "#ff9a6b", "#2b1a12"),
                     "ocean": P("#eef6ff", "#0e2236", "#ffffff", "#2f80ed", "#dbeafe", "#7cb7ff", "#0e2236"),
                     "dark": P("#101114", "#f2f2f2", "#1b1c20", "#f5c84b", "#26272c", "#26272c", "#f2f2f2")},
        "fields": [{**NAME, "label": "Ism"}, {**TAGLINE, "label": "Bio"}, {**LOGO, "label": "Surat"},
                   _list("links", "Havolalar", ["name", "meta"], 12, True,
                         {"name": "Matn", "meta": "Havola (https://…)"}), TG, IG],
        "sample": {"name": "Dilnoza Vlog", "tagline": "Sayohat, taomlar va kundalik hayot ✨",
                   "links": [{"name": "YouTube kanalim", "meta": "https://youtube.com"},
                             {"name": "Telegram kanal", "meta": "https://t.me/telegram"},
                             {"name": "Hamkorlik uchun", "meta": "https://t.me/telegram"}],
                   "instagram": "dilnoza.vlog"},
    },
}

# early keys kept working for sites made before the catalog
ALIASES = {"card": "company", "menu": "restaurant"}


def get(key: str) -> dict | None:
    return TEMPLATES.get(ALIASES.get(key, key))


def specs() -> list[dict]:
    out = []
    for k, t in TEMPLATES.items():
        theme = {"key": "theme", "label": "Rang", "type": "theme",
                 "options": {n: [p["hero"], p["acc"], p["bg"]] for n, p in t["palettes"].items()}}
        out.append({"key": k, "title": t["title"], "desc": t["desc"], "category": t["category"], "art": t["art"],
                    "fields": [*t["fields"], theme], "sample": {**t["sample"], "theme": next(iter(t["palettes"]))}})
    return out


# ---------- cleaning ----------

IMG_RE = re.compile(r"^/media/u/[A-Za-z0-9_-]+\.(jpg|png|webp)$")
DT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")


def _clean_value(f: dict, v):
    t = f.get("type", "text")
    if t == "image":
        return v if isinstance(v, str) and IMG_RE.match(v) else ""
    if t == "datetime":
        return v if isinstance(v, str) and DT_RE.match(v) else ""
    return str(v or "").strip()[: f.get("max", 200)]


def clean(key: str, data: dict) -> dict:
    t = get(key)
    if t is None:
        raise ValueError("Bunday shablon yo'q")
    if not isinstance(data, dict):
        raise ValueError("Ma'lumot noto'g'ri")
    out: dict = {}
    for f in t["fields"]:
        v = data.get(f["key"])
        if f.get("type") == "list":
            rows = []
            for row in (v if isinstance(v, list) else [])[: f["max"]]:
                if isinstance(row, dict):
                    r = {sf["key"]: _clean_value(sf, row.get(sf["key"])) for sf in f["fields"]}
                    if any(r.values()):
                        rows.append(r)
            out[f["key"]] = rows
        else:
            out[f["key"]] = _clean_value(f, v)
        if f.get("required") and not out[f["key"]]:
            raise ValueError(f"«{f['label']}» to'ldirilmagan")
    theme = data.get("theme")
    out["theme"] = theme if theme in t["palettes"] else next(iter(t["palettes"]))
    return out


# ---------- helpers ----------

def h(s) -> str:
    return escape(str(s or ""))


def tg_link(handle: str) -> str:
    x = (handle or "").strip().lstrip("@").rstrip("/").split("/")[-1]
    return f"https://t.me/{quote(x)}" if x else ""


def ig_link(handle: str) -> str:
    x = (handle or "").strip().lstrip("@").rstrip("/").split("/")[-1]
    return f"https://instagram.com/{quote(x)}" if x else ""


def tel(phone: str) -> str:
    digits = "".join(c for c in phone or "" if c.isdigit() or c == "+")
    return f"tel:{digits}" if digits else ""


def safe_url(u: str) -> str:
    u = (u or "").strip()
    if u.startswith("@"):
        return tg_link(u)
    return u if re.match(r"^https?://[^\s\"'<>]+$", u) else ""


MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"]
WEEKDAYS = ["dushanba", "seshanba", "chorshanba", "payshanba", "juma", "shanba", "yakshanba"]


def nice_date(v: str) -> tuple[str, str, str]:
    """('12', 'iyun 2027, shanba', '18:00')"""
    try:
        d = datetime.strptime(v, "%Y-%m-%dT%H:%M")
    except (TypeError, ValueError):
        return "", "", ""
    return str(d.day), f"{MONTHS[d.month - 1]} {d.year}, {WEEKDAYS[d.weekday()]}", d.strftime("%H:%M")


def paras(text: str) -> str:
    return "".join(f"<p>{h(p)}</p>" for p in (text or "").split("\n") if p.strip())


ICONS = {  # 24px line icons, drawn in currentColor
    "phone": '<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/>',
    "send": '<path d="M21 3 3 10.5l7 2.5 2.5 7z"/><path d="m21 3-11 10"/>',
    "camera": '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><path d="M17.5 6.5h.01"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "pin": '<path d="M12 21s-7-6.2-7-12a7 7 0 0 1 14 0c0 5.8-7 12-7 12z"/><circle cx="12" cy="9" r="2.5"/>',
}


def icon(name: str) -> str:
    return (f'<svg class="i" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>')


def initials(name: str) -> str:
    parts = [p for p in re.split(r"[\s&]+", name or "") if p]
    return h("".join(p[0] for p in parts[:2]).upper() or "•")


def thumb(item: dict, art: str, cls: str = "thumb") -> str:
    if item.get("image"):
        return f'<div class="{cls}"><img src="{h(item["image"])}" alt="{h(item.get("name"))}" loading="lazy"></div>'
    return ""  # no photo: the item is set in type, never an empty frame


def avatar(src: str, name: str, cls: str = "avatar") -> str:
    if src:
        return f'<img class="{cls}" src="{h(src)}" alt="{h(name)}">'
    return f'<div class="{cls} ph">{initials(name)}</div>'


# ---------- sections ----------

def sec(title: str, body: str, cls: str = "", sid: str = "") -> str:
    head = f'<h2 class="sec-title">{h(title)}</h2>' if title else ""
    return f'<section class="sec {cls}"{f" id={sid}" if sid else ""}><div class="wrap">{head}{body}</div></section>'


def cta_buttons(d: dict, primary: str = "Bog'lanish") -> str:
    out = []
    if d.get("telegram"):
        out.append(f'<a class="btn" href="{h(tg_link(d["telegram"]))}" target="_blank" rel="noopener">{h(primary)}</a>')
    if d.get("phone"):
        cls = "btn ghost" if out else "btn"
        out.append(f'<a class="{cls}" href="{h(tel(d["phone"]))}">Qo\'ng\'iroq qilish</a>')
    return f'<div class="cta">{"".join(out)}</div>' if out else ""


def s_stats(d):
    rows = d.get("stats") or []
    if not rows:
        return ""
    cells = "".join(f'<div class="stat"><b>{h(r["price"])}</b><span>{h(r["name"])}</span></div>' for r in rows)
    return sec("", f'<div class="stats">{cells}</div>', "stats-sec")


def s_about(d, title="Biz haqimizda"):
    return sec(title, f'<div class="about">{paras(d["about"])}</div>') if d.get("about") else ""


def s_reviews(d):
    rows = d.get("reviews") or []
    if not rows:
        return ""
    cards = "".join(f'<figure class="review"><blockquote>“{h(r["desc"])}”</blockquote>'
                    f'<figcaption>{h(r["name"])}</figcaption></figure>' for r in rows)
    return sec("Mijozlar fikri", f'<div class="reviews">{cards}</div>')


def s_faq(d):
    rows = d.get("faq") or []
    if not rows:
        return ""
    items = "".join(f'<details class="faq"><summary>{h(r["name"])}</summary>{paras(r["desc"])}</details>' for r in rows)
    return sec("Savol-javob", items)


def s_team(d, title):
    rows = d.get("team") or []
    if not rows:
        return ""
    cards = "".join(f'<div class="person">{avatar(r.get("image"), r["name"])}<b>{h(r["name"])}</b>'
                    f'<span>{h(r.get("meta"))}</span></div>' for r in rows)
    return sec(title, f'<div class="team">{cards}</div>')


def s_program(d, title="Dastur"):
    rows = d.get("program") or []
    if not rows:
        return ""
    items = "".join(f'<li><time>{h(r.get("meta"))}</time><div><b>{h(r["name"])}</b>'
                    f'{f"<p>{h(r.get("desc"))}</p>" if r.get("desc") else ""}</div></li>' for r in rows)
    return sec(title, f'<ol class="timeline">{items}</ol>')


def s_contacts(d, title="Bog'lanish"):
    rows = []
    if d.get("phone"):
        rows.append(f'<a class="contact" href="{h(tel(d["phone"]))}"><i>{icon("phone")}</i><span>{h(d["phone"])}</span></a>')
    if d.get("telegram"):
        rows.append(f'<a class="contact" href="{h(tg_link(d["telegram"]))}" target="_blank" rel="noopener"><i>{icon("send")}</i><span>{h(d["telegram"])}</span></a>')
    if d.get("instagram"):
        rows.append(f'<a class="contact" href="{h(ig_link(d["instagram"]))}" target="_blank" rel="noopener"><i>{icon("camera")}</i><span>{h(d["instagram"])}</span></a>')
    if d.get("hours"):
        rows.append(f'<div class="contact"><i>{icon("clock")}</i><span>{h(d["hours"])}</span></div>')
    addr = d.get("address")
    if addr:
        rows.append(f'<a class="contact" href="https://www.google.com/maps/search/?api=1&amp;query={h(quote(addr))}" '
                    f'target="_blank" rel="noopener"><i>{icon("pin")}</i><span>{h(addr)}</span></a>')
    if not rows:
        return ""
    mp = (f'<iframe class="map" loading="lazy" referrerpolicy="no-referrer" title="xarita" '
          f'src="https://maps.google.com/maps?q={h(quote(addr))}&amp;z=15&amp;output=embed"></iframe>') if addr else ""
    return sec(title, f'<div class="contacts">{"".join(rows)}</div>{mp}', "contacts-sec", "contact")


def float_btn(d):
    if d.get("telegram"):
        return f'<a class="fab" href="{h(tg_link(d["telegram"]))}" target="_blank" rel="noopener" aria-label="Telegram">{icon("send")}</a>'
    if d.get("phone"):
        return f'<a class="fab" href="{h(tel(d["phone"]))}" aria-label="Qo\'ng\'iroq">{icon("phone")}</a>'
    return ""


def topbar(d, art):
    logo = (f'<img class="logo" src="{h(d["logo"])}" alt="">' if d.get("logo")
            else f'<span class="logo ph">{initials(d.get("name"))}</span>')
    link = ""
    if d.get("telegram") or d.get("phone"):
        link = '<a class="top-cta" href="#contact">Bog\'lanish</a>'
    return f'<header class="top"><div class="wrap top-in">{logo}<b>{h(d.get("name"))}</b>{link}</div></header>'


def hero(d, art, kind="split", kicker=""):
    cover = d.get("cover")
    visual = (f'<div class="hero-art"><img src="{h(cover)}" alt=""></div>' if cover
              else "")
    k = ""  # no eyebrow above the name: the name leads
    tag = f'<p class="lead">{h(d.get("tagline"))}</p>' if d.get("tagline") else ""
    if kind == "center":
        bg = f' style="--cover:url(\'{h(cover)}\')"' if cover else ""
        return (f'<section class="hero center{" has-cover" if cover else ""}"{bg}><div class="wrap">{k}'
                f'<h1>{h(d.get("name"))}</h1>{tag}{cta_buttons(d)}</div></section>')
    if not visual:
        return (f'<section class="hero split"><div class="wrap hero-in solo"><div class="hero-text"><h1>{h(d.get("name"))}</h1></div>'
                f'<div class="hero-aside">{tag}{cta_buttons(d)}</div></div></section>')
    return (f'<section class="hero split"><div class="wrap hero-in"><div class="hero-text">{k}'
            f'<h1>{h(d.get("name"))}</h1>{tag}{cta_buttons(d)}</div>{visual}</div></section>')


# ---------- layouts ----------

def L_shop(d, t):
    art = t["art"]
    cards = "".join(
        f'<article class="product">{thumb(i, art)}<div class="p-body"><b>{h(i["name"])}</b>'
        f'{f"<p>{h(i.get("desc"))}</p>" if i.get("desc") else ""}'
        f'<div class="p-foot"><span class="price">{h(i.get("price"))}</span>'
        f'{order_link(d, "Buyurtma")}</div></div></article>' for i in d.get("items") or [])
    return (topbar(d, art) + hero(d, art, "split", "Yangi kolleksiya")
            + sec("Mahsulotlar", f'<div class="products">{cards}</div>', sid="shop")
            + s_about(d) + s_reviews(d) + s_contacts(d) + float_btn(d))


def order_link(d, label):
    if d.get("telegram"):
        return f'<a class="mini-btn" href="{h(tg_link(d["telegram"]))}" target="_blank" rel="noopener">{h(label)}</a>'
    if d.get("phone"):
        return f'<a class="mini-btn" href="{h(tel(d["phone"]))}">{h(label)}</a>'
    return ""


def L_restaurant(d, t):
    groups: dict[str, list] = {}
    for i in d.get("items") or []:
        groups.setdefault(i.get("category") or "Menyu", []).append(i)
    menu = "".join(
        f'<div class="menu-group"><h3>{h(g)}</h3>' + "".join(
            f'<div class="dish"><div class="dish-row"><b>{h(i["name"])}</b><span class="dots"></span>'
            f'<span class="price">{h(i.get("price"))}</span></div>'
            f'{f"<p>{h(i.get("desc"))}</p>" if i.get("desc") else ""}</div>' for i in items) + "</div>"
        for g, items in groups.items())
    return (hero(d, t["art"], "center")
            + sec("Menyu", f'<div class="menu">{menu}</div>', "menu-sec")
            + s_about(d) + s_contacts(d, "Bizni toping") + float_btn(d))


def L_salon(d, t):
    rows = "".join(
        f'<div class="service"><div><b>{h(i["name"])}</b>{f"<p>{h(i.get("desc"))}</p>" if i.get("desc") else ""}</div>'
        f'<div class="svc-right"><span class="price">{h(i.get("price"))}</span>'
        f'{f"<small>{h(i.get("meta"))}</small>" if i.get("meta") else ""}</div></div>' for i in d.get("items") or [])
    book = order_link(d, "Onlayn yozilish")
    return (hero(d, t["art"], "split")
            + sec("Xizmatlar va narxlar", f'<div class="services">{rows}</div><div class="center-cta">{book}</div>')
            + s_team(d, "Ustalarimiz") + s_reviews(d) + s_about(d) + s_contacts(d) + float_btn(d))


def L_clinic(d, t):
    cards = "".join(
        f'<div class="svc-card"><b>{h(i["name"])}</b>'
        f'{f"<p>{h(i.get("desc"))}</p>" if i.get("desc") else ""}'
        f'{f"<span class=price>{h(i.get("price"))}</span>" if i.get("price") else ""}</div>' for i in d.get("items") or [])
    return (topbar(d, t["art"]) + hero(d, t["art"], "split")
            + s_stats(d) + (sec("Xizmatlar", f'<div class="svc-grid">{cards}</div>') if cards else "")
            + s_team(d, "Shifokorlarimiz") + s_about(d) + s_faq(d) + s_contacts(d) + float_btn(d))


def L_courses(d, t):
    cards = "".join(
        f'<article class="course"><b>{h(i["name"])}</b>'
        f'{f"<p>{h(i.get("desc"))}</p>" if i.get("desc") else ""}'
        f'<div class="course-meta">{f"<span>{h(i.get("meta"))}</span>" if i.get("meta") else ""}'
        f'<span class="price">{h(i.get("price"))}</span></div>{order_link(d, "Yozilish")}</article>'
        for i in d.get("items") or [])
    return (hero(d, t["art"], "split") + s_stats(d)
            + sec("Kurslarimiz", f'<div class="courses">{cards}</div>')
            + s_team(d, "Ustozlar") + s_reviews(d) + s_faq(d) + s_contacts(d) + float_btn(d))


def L_portfolio(d, t):
    works = "".join(
        f'<figure class="work">{thumb(i, t["art"], "work-img")}<figcaption><b>{h(i["name"])}</b>'
        f'<span>{h(i.get("meta"))}</span></figcaption></figure>' for i in d.get("items") or [])
    head = (f'<section class="hero pf"><div class="wrap">{avatar(d.get("logo"), d.get("name"), "pf-photo")}'
            f'<h1>{h(d.get("name"))}</h1><p class="lead">{h(d.get("tagline"))}</p>{cta_buttons(d, "Yozish")}</div></section>')
    return (head + s_stats(d) + s_about(d, "O'zim haqimda")
            + (sec("Ishlarim", f'<div class="works">{works}</div>') if works else "")
            + s_reviews(d) + s_contacts(d))


def L_company(d, t):
    cards = "".join(
        f'<div class="svc-card"><b>{h(i["name"])}</b>'
        f'{f"<p>{h(i.get("desc"))}</p>" if i.get("desc") else ""}'
        f'{f"<span class=price>{h(i.get("price"))}</span>" if i.get("price") else ""}</div>' for i in d.get("items") or [])
    return (topbar(d, t["art"]) + hero(d, t["art"], "center") + s_stats(d)
            + (sec("Xizmatlarimiz", f'<div class="svc-grid">{cards}</div>') if cards else "")
            + s_about(d) + s_reviews(d) + s_faq(d) + s_contacts(d) + float_btn(d))


def L_master(d, t):
    rows = "".join(f'<div class="price-row"><span>{h(i["name"])}</span><b>{h(i.get("price"))}</b></div>'
                   for i in d.get("items") or [])
    works = "".join(f'<figure class="work">{thumb(i, t["art"], "work-img")}<figcaption><b>{h(i.get("name"))}</b>'
                    f'</figcaption></figure>' for i in d.get("works") or [])
    head = (f'<section class="hero master"><div class="wrap">{avatar(d.get("logo"), d.get("name"), "pf-photo")}'
            f'<h1>{h(d.get("name"))}</h1><p class="lead">{h(d.get("tagline"))}</p>'
            f'{f"<p class=area><span>{icon("pin")}{h(d.get("address"))}</span><span>{icon("clock")}{h(d.get("hours"))}</span></p>" if d.get("address") else ""}'
            f'{cta_buttons(d, "Usta chaqirish")}</div></section>')
    call = (f'<a class="call-bar" href="{h(tel(d["phone"]))}">{icon("phone")}Hozir qo\'ng\'iroq qilish: {h(d["phone"])}</a>'
            if d.get("phone") else "")
    return (head + sec("Narxlar", f'<div class="prices">{rows}</div>')
            + (sec("Ishlarimdan", f'<div class="works">{works}</div>') if works else "")
            + s_about(d, "Men haqimda") + s_reviews(d) + s_contacts(d) + call)


def L_fitness(d, t):
    plans = []
    for n, i in enumerate(d.get("items") or []):
        feats = "".join(f"<li>{h(x)}</li>" for x in (i.get("desc") or "").split("\n") if x.strip())
        hot = " hot" if n == 1 else ""
        plans.append(f'<div class="plan{hot}"><span class="plan-name">{h(i["name"])}</span>'
                     f'<b class="plan-price">{h(i.get("price"))}</b><small>{h(i.get("meta"))}</small>'
                     f'<ul>{feats}</ul>{order_link(d, "Tanlash")}</div>')
    return (hero(d, t["art"], "center") + s_stats(d)
            + sec("Abonementlar", f'<div class="plans">{"".join(plans)}</div>')
            + s_team(d, "Murabbiylar") + s_program(d, "Jadval") + s_contacts(d) + float_btn(d))


def countdown(v: str) -> str:
    if not v:
        return ""
    return (f'<div class="countdown" data-at="{h(v)}"><div><b data-k="d">0</b><span>kun</span></div>'
            '<div><b data-k="h">0</b><span>soat</span></div><div><b data-k="m">0</b><span>daqiqa</span></div>'
            '<div><b data-k="s">0</b><span>soniya</span></div></div>'
            "<script>(function(){var c=document.querySelector('.countdown');if(!c)return;"
            "var t=new Date(c.dataset.at).getTime();function u(){var s=Math.max(0,Math.floor((t-Date.now())/1e3));"
            "var v={d:Math.floor(s/86400),h:Math.floor(s%86400/3600),m:Math.floor(s%3600/60),s:s%60};"
            "for(var k in v){c.querySelector('[data-k='+k+']').textContent=v[k]}}u();setInterval(u,1000)})()</script>")


def L_wedding(d, t):
    day, month, time = nice_date(d.get("date"))
    cover = f'<img class="w-cover" src="{h(d["cover"])}" alt="">' if d.get("cover") else '<div class="w-ornament">❦</div>'
    date_block = (f'<div class="w-date"><span>{h(month)}</span><b>{h(day)}</b><span>soat {h(time)}</span></div>'
                  if day else "")
    place = ""
    if d.get("place") or d.get("address"):
        place = sec("Manzil", f'<p class="w-place"><b>{h(d.get("place"))}</b><br>{h(d.get("address"))}</p>')
    return (f'<section class="hero wedding"><div class="wrap">{cover}'
            f'<h1>{h(d.get("name"))}</h1><p class="w-kicker">Nikoh to\'yiga taklifnoma</p><p class="lead">{h(d.get("tagline"))}</p>{date_block}'
            f'{countdown(d.get("date"))}</div></section>'
            + place + s_program(d, "To'y dasturi")
            + s_contacts({"address": d.get("address"), "phone": d.get("phone")}, "Yo'l va aloqa"))


def L_event(d, t):
    day, month, time = nice_date(d.get("date"))
    reg = safe_url(d.get("register")) or (tg_link(d["telegram"]) if d.get("telegram") else "")
    reg_btn = f'<a class="btn big" href="{h(reg)}" target="_blank" rel="noopener">Ro\'yxatdan o\'tish</a>' if reg else ""
    badge = (f'<div class="ev-badge"><b>{h(day)}</b><span>{h(month)}</span><span>{h(time)}</span><span>{h(d.get("place"))}</span></div>'
             if day else "")
    return (f'<section class="hero event"><div class="wrap">{badge}<h1>{h(d.get("name"))}</h1>'
            f'<p class="lead">{h(d.get("tagline"))}</p>{reg_btn}{countdown(d.get("date"))}</div></section>'
            + s_about(d, "Tadbir haqida") + s_program(d) + s_team(d, "Ma'ruzachilar") + s_faq(d)
            + s_contacts(d, "Joy va aloqa"))


def L_links(d, t):
    links = "".join(
        f'<a class="link-btn" href="{h(u)}" target="_blank" rel="noopener"><span>{h(i["name"])}</span></a>'
        for i in d.get("links") or [] if (u := safe_url(i.get("meta"))))
    social = "".join(x for x in (
        f'<a href="{h(tg_link(d["telegram"]))}" target="_blank" rel="noopener" aria-label="Telegram">{icon("send")}</a>' if d.get("telegram") else "",
        f'<a href="{h(ig_link(d["instagram"]))}" target="_blank" rel="noopener" aria-label="Instagram">{icon("camera")}</a>' if d.get("instagram") else "") if x)
    return (f'<main class="links-page"><div class="links-card">{avatar(d.get("logo"), d.get("name"), "pf-photo")}'
            f'<h1>{h(d.get("name"))}</h1><p class="lead">{h(d.get("tagline"))}</p>'
            f'<div class="link-list">{links}</div><div class="social">{social}</div></div></main>')


LAYOUTS = {"shop": L_shop, "restaurant": L_restaurant, "salon": L_salon, "clinic": L_clinic,
           "courses": L_courses, "portfolio": L_portfolio, "company": L_company, "master": L_master,
           "fitness": L_fitness, "wedding": L_wedding, "event": L_event, "links": L_links}

# ---------- styles ----------

FAQ_WAIVER = """/* Hallmark · waive 72 · the faq details measure 16px padding and the overflow is its closed answer, measured while hidden · Savol-javob answers stay folded until a visitor opens one */"""

STAMP = """/* Hallmark · checked: 2026-12-20 · genre: editorial (inferred, varies by template)
 * floor: see sloplint · fixed: 2a, 7a, 19, 26a, 27, 30a, 34, 48, 54, 63, 67 · structural: printed, not rebuilt
 * built: the project · redesign: polish · v2.0.0 */
/* Hallmark · answered F18 · pictures arrive through the Riko form upload, not the drop-in slot script */
/* Hallmark · answered F19 · the display face keeps its own weight; body uses two */
/* Hallmark · answered F20 · the menu groups are the owner's categories, their count is not ours to set */
/* Hallmark · answered F1 · the apostrophes are Uzbek Latin orthography in the owner's own copy */
"""

BASE_CSS = """
*{box-sizing:border-box}html,body{overflow-x:clip}html{scroll-behavior:smooth}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}*,*::before,*::after{transition:none!important;animation:none!important}}
::selection{background:color-mix(in srgb,var(--acc) 30%,transparent)}body{caret-color:var(--acc-ink)}
a:focus-visible,summary:focus-visible{outline:3px solid var(--fg);outline-offset:3px;transition:none}
.hero a:focus-visible{outline-color:var(--hero-fg)}.hero.has-cover a:focus-visible{outline-color:var(--on-cover)}
.btn:active,.mini-btn:active,.top-cta:active,.link-btn:active,.fab:active,.call-bar:active{transform:translateY(1px)}
.i{flex:none}
body{margin:0;background:var(--bg);color:var(--fg);font-family:var(--fb),system-ui,-apple-system,sans-serif;line-height:1.55;-webkit-font-smoothing:antialiased}
img{max-width:100%;display:block}a{color:inherit}
.wrap{max-width:1040px;margin:0 auto;padding:0 20px}
h1,h2,h3{font-family:var(--fh),system-ui,sans-serif;line-height:1.1;margin:0;letter-spacing:-.01em;text-wrap:balance;overflow-wrap:break-word;min-width:0}
p{text-wrap:pretty}
h1{font-size:clamp(34px,8vw,64px)}
.sec{padding:44px 0}.sec-title{font-size:clamp(24px,5vw,36px);margin-bottom:22px}
.lead{font-size:clamp(16px,3.6vw,20px);opacity:.82;margin:14px 0 0;max-width:620px}
.cta{display:flex;gap:10px;flex-wrap:wrap;margin-top:26px}
.btn{display:inline-flex;align-items:center;gap:8px;background:var(--acc);color:var(--on-acc);text-decoration:none;font-weight:700;padding:14px 22px;border-radius:999px;transition:transform .15s}
.btn:hover{transform:translateY(-2px)}.btn.ghost{background:transparent;color:inherit;box-shadow:inset 0 0 0 2px currentColor}
.btn.big{font-size:18px;line-height:22px;padding:13px 28px;margin-top:26px}
.mini-btn{display:inline-block;min-height:44px;line-height:20px;background:var(--acc);color:var(--on-acc);text-decoration:none;font-weight:700;font-size:14px;padding:9px 16px;border-radius:999px}
.price{color:var(--acc-ink);font-weight:800;white-space:nowrap}
.ph{display:grid;place-items:center;background:var(--soft);color:var(--fg);font-family:var(--fh);font-weight:700;letter-spacing:-.02em}
.top{position:sticky;top:0;z-index:5;background:color-mix(in srgb,var(--bg) 82%,transparent);backdrop-filter:blur(14px)}
.top-in{display:flex;align-items:center;gap:12px;height:64px}.top-in b{font-family:var(--fh);font-size:18px;flex:1}
.logo{width:40px;height:40px;border-radius:12px;object-fit:cover;font-size:16px}
.top-cta{text-decoration:none;font-weight:700;font-size:14px;padding:9px 16px;border-radius:999px;background:var(--fg);color:var(--bg)}
.hero{background:var(--hero);color:var(--hero-fg)}
.hero.split{padding:40px 0 56px}.hero-in{display:grid;gap:32px;align-items:center}
@media(min-width:760px){.hero-in{grid-template-columns:minmax(0,1.1fr) minmax(0,1fr)}.hero-in.solo{grid-template-columns:minmax(0,1.7fr) minmax(0,1fr);align-items:end}.hero-in.solo .lead{margin-top:0}.hero-in.solo h1{font-size:clamp(36px,4.4vw,64px)}.hero.split{padding:72px 0}}
.hero-art{aspect-ratio:4/3.4;border-radius:32px;overflow:hidden;box-shadow:0 30px 60px -30px var(--shadow)}
.hero-art img{width:100%;height:100%;object-fit:cover}.hero-art.ph span{font-size:clamp(72px,18vw,150px)}
.hero.center{text-align:center;padding:84px 0 92px;position:relative;overflow:hidden}
.hero.center .lead{margin-left:auto;margin-right:auto}.hero.center .cta{justify-content:center}
.hero.center.has-cover{background:linear-gradient(var(--scrim),var(--scrim)),var(--cover) center/cover;color:var(--on-cover)}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(96px,1fr));gap:28px}
.stat{background:none;border-top:1px solid var(--soft);padding:14px 0 0;display:flex;flex-direction:column;gap:2px}
.stat b{font-variant-numeric:tabular-nums;font-family:var(--fh);font-size:clamp(22px,6vw,38px);color:var(--acc-ink)}.stat span{opacity:.7;font-size:14px}
.stats-sec{padding:28px 0 8px}
.about p{font-size:17px;margin:0 0 10px;max-width:720px;opacity:.88}
.reviews{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}
.review{margin:0;background:var(--card);border-radius:24px;padding:22px}.review blockquote{margin:0 0 12px;font-size:17px}
.review figcaption{font-weight:700;color:var(--acc-ink)}
.faq{background:var(--card);border-radius:18px;padding:16px 20px;margin-bottom:10px}
.faq summary{font-weight:700;cursor:pointer;list-style:none;display:flex;justify-content:space-between;gap:10px}
.faq summary::after{content:'+';color:var(--acc-ink);font-size:22px;line-height:1}.faq[open] summary::after{content:'–'}
.faq p:last-child{margin-bottom:0}.faq p{margin:10px 0 0;opacity:.8}
.team{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:14px}
.person{background:var(--card);border-radius:24px;padding:20px;text-align:center;display:flex;flex-direction:column;align-items:center;gap:4px}
.person span{opacity:.65;font-size:14px}
.avatar{width:84px;height:84px;border-radius:50%;object-fit:cover;margin-bottom:8px;font-weight:800;font-size:28px;color:var(--acc-ink)}
.timeline{list-style:none;margin:0;padding:0;border-left:2px solid var(--soft);margin-left:8px}
.timeline li{position:relative;padding:0 0 22px 26px;display:grid;gap:2px}
.timeline li::before{content:'';position:absolute;left:-8px;top:6px;width:14px;height:14px;border-radius:50%;background:var(--acc)}
.timeline time{font-weight:800;color:var(--acc-ink)}.timeline p{margin:2px 0 0;opacity:.75}
.contacts{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px}
.contact{display:flex;align-items:center;gap:12px;background:var(--card);border-radius:18px;padding:16px;text-decoration:none}
.contact i{font-style:normal;width:40px;height:40px;display:grid;place-items:center;flex:none;color:var(--acc-ink)}
.map{width:100%;height:260px;border:0;border-radius:24px;margin-top:14px}
.fab{position:fixed;right:18px;bottom:60px;width:58px;height:58px;border-radius:50%;background:var(--acc);display:grid;place-items:center;color:var(--on-acc);text-decoration:none;box-shadow:0 14px 30px -8px var(--shadow);z-index:9}
.fab .i{width:26px;height:26px}
.pf-photo{width:120px;height:120px;border-radius:50%;object-fit:cover;margin:0 auto 20px;font-size:40px;font-weight:800;color:var(--acc-ink);border:4px solid var(--card)}
.works{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:16px}
.work{margin:0}.work-img{aspect-ratio:4/3;border-radius:22px;overflow:hidden}.work-img img{width:100%;height:100%;object-fit:cover}
.works:not(:has(.work-img)){grid-template-columns:1fr;gap:0}.work:not(:has(.work-img)){border-top:1px solid var(--soft)}
.work:not(:has(.work-img)) figcaption{align-items:baseline;padding:18px 0}.work:not(:has(.work-img)) b{font-family:var(--fh);font-size:clamp(20px,3vw,26px)}.work figcaption{display:flex;justify-content:space-between;gap:8px;padding:10px 4px}
.work figcaption span{opacity:.6}
footer{text-align:center;opacity:.55;font-size:13px;padding:30px 20px 70px}
"""

LAYOUT_CSS = {
    "shop": """.products{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:14px}
.product{background:var(--card);border-radius:24px;overflow:hidden;display:flex;flex-direction:column;box-shadow:0 10px 30px -18px var(--shadow)}
.thumb{aspect-ratio:1}.thumb img{width:100%;height:100%;object-fit:cover}.thumb.ph span{font-size:52px}
.product:not(:has(.thumb)) .p-body{padding:20px}.product:not(:has(.thumb)) b{font-family:var(--fh);font-size:19px}
.p-body{padding:14px;display:flex;flex-direction:column;gap:4px;flex:1}.p-body p{margin:0;font-size:14px;opacity:.7}
.p-foot{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:auto;padding-top:10px;flex-wrap:wrap}""",
    "restaurant": """.hero.center{padding:110px 0}.hero h1{font-size:clamp(44px,11vw,84px);font-weight:500}
.menu{display:grid;gap:34px}@media(min-width:760px){.menu{grid-template-columns:1fr 1fr}}
.menu-group h3{font-size:26px;color:var(--acc-ink);margin-bottom:14px;font-weight:500}
.dish{padding:10px 0;border-bottom:1px solid var(--soft)}.dish-row{display:flex;align-items:baseline;gap:8px}
.dish-row b{font-size:17px}.dots{flex:1;border-bottom:2px dotted color-mix(in srgb,var(--fg) 25%,transparent);transform:translateY(-4px)}
.dish p{margin:4px 0 0;font-size:14px;opacity:.65}.sec-title{text-align:center;font-weight:500;font-size:clamp(32px,7vw,48px)}""",
    "salon": """.hero h1{font-weight:500;font-size:clamp(44px,10vw,76px)}.hero-art{border-radius:999px 999px 32px 32px}
.services{display:flex;flex-direction:column;background:var(--card);border-radius:28px;padding:8px 22px}
.service{display:flex;justify-content:space-between;gap:14px;padding:16px 0;border-bottom:1px solid var(--soft)}
.service:last-child{border:0}.service b{font-size:17px}.service p{margin:4px 0 0;font-size:14px;opacity:.65}
.svc-right{text-align:right;display:flex;flex-direction:column}.svc-right small{opacity:.55}
.center-cta{text-align:center;margin-top:22px}.center-cta .mini-btn{font-size:16px;padding:14px 28px}
.sec-title{font-weight:500;font-size:clamp(30px,6vw,44px)}""",
    "clinic": """.svc-grid,.svc-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:14px}
.svc-card{background:var(--card);border-radius:22px;padding:22px;display:flex;flex-direction:column;gap:6px;box-shadow:0 8px 24px -16px var(--shadow)}
.svc-card b{font-family:var(--fh);font-size:19px}
.svc-card p{margin:0;font-size:14px;opacity:.7}""",
    "company": """.svc-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:14px}
.svc-card{background:var(--card);border-radius:24px;padding:24px;display:flex;flex-direction:column;gap:6px}
.svc-card b{font-family:var(--fh);font-size:19px}.svc-card p{margin:0;opacity:.7}
.hero.center{padding:100px 0 110px}""",
    "courses": """.courses{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:16px}
.course{background:var(--card);border-radius:26px;padding:22px;display:flex;flex-direction:column;gap:8px;box-shadow:0 10px 30px -20px var(--shadow)}
.course b{font-family:var(--fh);font-size:19px}.course p{margin:0;opacity:.7;font-size:14px}
.course-meta{display:flex;justify-content:space-between;align-items:center;margin-top:auto;padding-top:8px}
.course .mini-btn{text-align:center;margin-top:6px}h1{font-size:clamp(30px,7vw,56px)}""",
    "portfolio": """.hero.pf{padding:80px 0 50px;text-align:center}.hero.pf .lead{margin:12px auto 0}.hero.pf .cta{justify-content:center}
h1{font-size:clamp(40px,11vw,88px);letter-spacing:-.04em}.sec-title{font-size:clamp(28px,7vw,52px);letter-spacing:-.03em}
.work-img{border-radius:6px}.review{border-radius:8px}""",
    "master": """.hero.master{text-align:center;padding:60px 0 48px}.hero.master .lead{margin:12px auto 0}.hero.master .cta{justify-content:center}
.area{opacity:.75;margin:12px 0 0;display:flex;flex-wrap:wrap;justify-content:center;gap:16px}.area span{display:inline-flex;align-items:center;gap:6px}
.prices{background:var(--card);border-radius:24px;padding:6px 20px}
.price-row{display:flex;justify-content:space-between;gap:12px;padding:15px 0;border-bottom:1px dashed var(--soft);font-size:17px}
.price-row:last-child{border:0}.price-row b{white-space:nowrap}
.call-bar{position:fixed;left:12px;right:12px;bottom:56px;background:var(--acc);color:var(--on-acc);font-weight:800;display:flex;align-items:center;justify-content:center;gap:8px;padding:16px;border-radius:18px;text-decoration:none;white-space:nowrap;font-size:clamp(14px,4.2vw,17px);z-index:9;box-shadow:0 14px 30px -8px var(--shadow)}
footer{padding-bottom:140px}""",
    "fitness": """h1,h2{text-transform:uppercase;letter-spacing:.01em}h1{font-size:clamp(46px,13vw,100px)}
.plans{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}
.plan{background:var(--card);border-radius:26px;padding:26px;display:flex;flex-direction:column;gap:6px;border:2px solid transparent}
.plan.hot{border-color:var(--acc-ink)}.plan-name{font-weight:700;opacity:.75}
.plan-price{font-variant-numeric:tabular-nums;font-family:var(--fh);font-size:40px;color:var(--acc-ink)}.plan small{opacity:.6}
.plan ul{padding-left:18px;margin:10px 0 16px;opacity:.85}.plan .mini-btn{text-align:center;margin-top:auto}""",
    "wedding": """.hero.wedding{text-align:center;padding:70px 0 60px}
.w-ornament{font-size:56px;color:var(--acc-ink)}.w-cover{width:220px;height:280px;object-fit:cover;border-radius:999px 999px 24px 24px;margin:0 auto 24px;border:6px solid var(--card)}
.w-kicker{font-size:17px;color:var(--acc-ink);margin:12px 0 0}
.wedding h1{font-weight:400;font-size:clamp(54px,15vw,110px);color:var(--acc-ink)}
.wedding .lead{margin:14px auto 0;font-size:20px;font-style:italic}
.w-date{display:inline-flex;align-items:center;gap:18px;margin-top:28px;font-size:18px;text-transform:capitalize}
.w-date b{font-family:var(--fb);font-size:64px;font-weight:600;padding:0 18px;border-left:1px solid var(--acc);border-right:1px solid var(--acc);line-height:1}
.countdown{display:flex;justify-content:center;gap:10px;margin-top:28px}
.countdown div{background:var(--card);border-radius:18px;padding:12px 6px;min-width:70px;display:flex;flex-direction:column}
.countdown b{font-size:30px;font-family:var(--fb);font-variant-numeric:tabular-nums}.countdown span{font-size:13px;opacity:.65}
.sec{text-align:center}.sec-title{font-family:var(--fb);font-weight:600;font-size:30px}
.w-place{font-size:20px}.timeline{text-align:left;max-width:420px;margin:0 auto}.contacts{text-align:left}
body{font-size:18px}""",
    "event": """.hero.event{padding:70px 0}
.ev-badge{display:inline-flex;flex-direction:column;background:var(--acc);color:var(--on-acc);border-radius:22px;padding:14px 20px;margin-bottom:24px;text-transform:capitalize}
.ev-badge b{font-family:var(--fh);font-size:44px;line-height:1}.ev-badge span{font-weight:600;font-size:14px}
h1{font-size:clamp(36px,9vw,72px);text-transform:uppercase}
.countdown{display:flex;gap:10px;margin-top:28px}.countdown div{background:var(--card);border-radius:16px;padding:10px 6px;min-width:66px;text-align:center;display:flex;flex-direction:column}
.countdown b{font-family:var(--fh);font-size:24px;font-variant-numeric:tabular-nums}.countdown span{font-size:13px;opacity:.65}""",
    "links": """body{background:var(--bg);min-height:100vh}
.links-page{display:flex;justify-content:center;padding:56px 18px 80px}.links-card{width:100%;max-width:480px;text-align:center}
.links-card h1{font-size:30px}.links-card .lead{margin:8px auto 26px;font-size:16px}
.link-list{display:flex;flex-direction:column;gap:12px}
.link-btn{display:flex;align-items:center;gap:12px;background:var(--card);border-radius:20px;padding:13px 18px;text-decoration:none;font-weight:700;box-shadow:inset 0 0 0 1.5px var(--soft),0 10px 24px -16px var(--shadow);transition:transform .15s}
.link-btn:hover{transform:scale(1.02)}.link-btn span{flex:1;text-align:center}
.social{display:flex;justify-content:center;gap:12px;margin-top:26px}
.social a{width:48px;height:48px;border-radius:50%;background:var(--card);display:grid;place-items:center;text-decoration:none;color:var(--fg);box-shadow:inset 0 0 0 1.5px var(--soft)}""",
}


INK_DARK, INK_LIGHT = "#15120f", "#fcfbf8"


def _luminance(hex_color: str) -> float:
    c = hex_color.lstrip("#")
    ch = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    r, g, b = (x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in ch)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a: str, b: str) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _mix(a: str, b: str, t: float) -> str:
    """a blended toward b by t (0..1), as #rrggbb."""
    ca, cb = a.lstrip("#"), b.lstrip("#")
    return "#" + "".join(f"{round(int(ca[i:i + 2], 16) * (1 - t) + int(cb[i:i + 2], 16) * t):02x}" for i in (0, 2, 4))


def _accent_ink(acc: str, fg: str, *surfaces: str) -> str:
    """The accent, moved toward the text colour until it reads (4.5:1) on every surface it sits on."""
    for step in range(0, 21):
        c = _mix(acc, fg, step / 20)
        if all(_contrast(c, sfc) >= 4.5 for sfc in surfaces):
            return c
    return fg


def _on_accent(hex_color: str) -> str:
    """Text colour for the accent fill: whichever ink reads better on it."""
    return max((INK_DARK, INK_LIGHT), key=lambda ink: _contrast(ink, hex_color))


def render(key: str, d: dict) -> str:
    t = get(key)
    if t is None:
        raise ValueError("Bunday shablon yo'q")
    pal = t["palettes"].get(d.get("theme")) or next(iter(t["palettes"].values()))
    fam, fh, fb = FONTS[t["font"]]
    body = LAYOUTS[t["layout"]](d, t)
    footer = "" if t["layout"] == "links" else f"<footer>© {datetime.now().year} {h(d.get('name'))}</footer>"
    card = _mix(pal["card"], pal["bg"], 0.12) if pal["card"].lower() == "#ffffff" else pal["card"]  # tinted paper
    hero_bg = pal["hero"] if _contrast(pal["hero"], pal["bg"]) < 1.5 else pal["bg"]
    acc_ink = _accent_ink(pal["acc"], pal["fg"], pal["bg"], card, pal["soft"], hero_bg)
    css_vars = (f"--acc-ink:{acc_ink};--bg:{pal['bg']};--fg:{pal['fg']};--card:{card};--acc:{pal['acc']};--soft:{pal['soft']};"
                f"--hero:{pal['hero']};--hero-fg:{INK_LIGHT if pal['hero_fg'].lower() == '#ffffff' else pal['hero_fg']};--on-acc:{_on_accent(pal['acc'])};--on-cover:{INK_LIGHT};"
                f"--scrim:color-mix(in srgb,{INK_DARK} 58%,transparent);--shadow:color-mix(in srgb,{INK_DARK} 32%,transparent);--fh:{fh};--fb:{fb}")
    return f"""<!DOCTYPE html><html lang="uz"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{h(d.get("name"))}</title><meta name="description" content="{h(d.get("tagline"))}">
<meta property="og:title" content="{h(d.get("name"))}"><meta property="og:description" content="{h(d.get("tagline"))}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family={fam}&amp;display=swap">
<style>{STAMP}{FAQ_WAIVER if 'class="faq"' in body else ""}:root{{{css_vars}}}{BASE_CSS}{LAYOUT_CSS.get(t["layout"], "")}</style></head>
<body>{body}{footer}</body></html>"""
