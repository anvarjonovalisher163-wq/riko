# Riko dizayn tizimi

Riko mini ilovasi uchun yagona qoidalar. Yangi ekran yoki komponent qo'shishdan oldin shu faylni o'qing.

## Uslub ("soft ink")
- Tinch, qog'ozsimon kulrang-oq fon; yumshoq ko'tarilgan kartalar (ichki oq chiziq + yumshoq soya, `--raise`).
- Asosiy harakatlar qora "siyoh" tugmalarda (`--ink`), Riko'ning qora-oq personajiga mos. Qorong'i rejimda siyoh tugmalar oq bo'ladi.
- Bitta jimjit urg'u rangi: `--accent` (fokus, havolalar). Ko'k gradient va binafsha ishlatilmaydi.
- Pastki menyu: shisha kapsula ichida dumaloq tugmalar, faol bo'lim qora kapsula + nom; yonida alohida Riko tugmasi (yangi suhbat).
- Bosh sahifa: salomlashuv sarlavhasi, katta "hero" karta (Riko + savol + tezkor chiplar + yozish maydoni), ko'nikmalar 2 ustunli stikerli kartalar.
- Chat: Riko avatari bilan xabarlar, foydalanuvchi pufakchalari `--user-bubble`, pastda kapsula ichida yozish maydoni va qora yuborish tugmasi.

## Qaysi ekranda qaysi holat
| Joy | Holat |
|---|---|
| Agent salomlashuvi | vaqtga qarab: `coffee` (tong), `hello` (kun), `hot_drink` (kech), `sleep` (tun) |
| Yuklanish / xato | `coding` / `facepalm` |
| Bo'sh chat | `idea` |
| Pro sahifa, to'lov (botda ham) | `trophy` |
| Sozlamalardagi Pro banner | `cool_like` |
| Kredit ishlash | `celebration`, olingandan keyin `clapping` |
| Video tayyorlanmoqda | `coding_focus` |
| Bo'sh holatlar | loyihalar `notes`, eslatmalar `relax`, suhbatlar `hello` |
| Botda /start | `hello` |

Yangi holat kerak bo'lsa, avval mavjud 32 tadan mosini qidiring.

## Ranglar (`src/styles.css`, `:root` va `[data-theme="dark"]`)
| Token | Vazifasi |
|---|---|
| `--bg` | sahifa foni |
| `--card`, `--card-2` | kartalar, bosilgan holat |
| `--text`, `--hint` | asosiy va ikkinchi darajali matn |
| `--line`, `--fill` | ajratgich, segment/chip foni |
| `--ink`, `--on-ink` | asosiy harakat (tugma, faol tab) va uning matni |
| `--accent` | fokus, havolalar |
| `--user-bubble` | foydalanuvchi xabari |
| `--green`, `--red` | muvaffaqiyat, xavfli harakat |
| `--glass`, `--glass-line` | shisha (tab bar, sarlavha, toast) |

Rangni to'g'ridan-to'g'ri yozmang, tokendan foydalaning: shunda qorong'i rejim o'zi ishlaydi.
Tema Telegram'ning `colorScheme` qiymatiga ergashadi (`src/theme.js`).

## Ikonkalar
- Faqat `lucide-react`. Emoji interfeys ikonkasi sifatida ishlatilmaydi (foydalanuvchi matni va bot xabarlari bundan mustasno).
- Ro'yxatdagi ikonka: `<Icon as={Globe} tone="blue" />`. Tonlar: blue, green, orange, violet, pink, cyan, yellow, red, gray, indigo (`components/ui.jsx`).

## Komponentlar
- `Group` + `Cell`: har qanday ro'yxat.
- `Screen`: ustki ekran (orqaga tugmasi + shisha sarlavha).
- `Sheet`: pastdan chiqadigan oyna.
- `toast(text, 'success' | 'error' | 'info')`: `alert()` o'rniga.
- `await confirmSheet({ title, ok, danger })`: `confirm()` o'rniga.
- `Skeleton`: yuklanayotgan ro'yxat (spinner o'rniga).

## Harakat (motion)
- Ustki ekran: o'ngdan siljib kiradi (`.enter`), tab: yumshoq paydo bo'ladi (`.tab-page`).
- Bosilganda tugma 0.97 ga kichrayadi. Egri chiziq: `--ease`.
- `prefers-reduced-motion` yoqilsa animatsiyalar o'chadi.

## Qulaylik
- Bosiladigan joy kamida 40-44px.
- Klaviatura uchun ko'rinadigan fokus (`:focus-visible`).
- Ikonka bilan tugmalarga `aria-label`.
- Telegram xavfsiz hududlari: `--safe-top`, `--safe-bottom`.
