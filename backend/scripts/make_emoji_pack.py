"""Turn Riko's 32 poses into a Telegram custom (premium) emoji set.

    cd /opt/riko/backend && sudo -u riko ../.venv/bin/python -m scripts.make_emoji_pack [OWNER_TG_ID]

OWNER_TG_ID defaults to the first ADMIN_IDS entry; that person must have
pressed /start in the bot. The set is named riko_by_<bot username>.
The mood -> custom_emoji_id map goes to data/riko_emoji.json, which the
bot reads to put Riko emoji inside its messages. Safe to run again: poses
missing from the set are added, the rest are kept.

Bots show custom emoji only when the bot's owner has Telegram Premium.
"""
import asyncio
import io
import json
import sys

from PIL import Image

from app.config import REPO_ROOT, get_settings
from app.services import riko_emoji, tg

POSES = REPO_ROOT / "frontend" / "public" / "riko"


def emoji_webp(path) -> bytes:
    """100x100 static WEBP with transparent padding, as custom emoji require."""
    img = Image.open(path).convert("RGBA")
    img.thumbnail((100, 100), Image.LANCZOS)
    canvas = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    canvas.paste(img, ((100 - img.width) // 2, (100 - img.height) // 2), img)
    buf = io.BytesIO()
    canvas.save(buf, "WEBP", quality=90)
    return buf.getvalue()


async def upload(owner: int, mood: str) -> dict:
    f = await tg.upload("uploadStickerFile", {"sticker": (f"{mood}.webp", emoji_webp(POSES / f"{mood}.webp"), "image/webp")},
                        user_id=str(owner), sticker_format="static")
    return {"sticker": f["file_id"], "format": "static", "emoji_list": [riko_emoji.FALLBACK.get(mood, "✨")],
            "keywords": [mood.replace("_", " "), "riko"]}


async def main() -> None:
    s = get_settings()
    owner = int(sys.argv[1]) if len(sys.argv) > 1 else min(s.admin_id_set() or {0})
    if not owner:
        raise SystemExit("Egasining Telegram ID sini bering yoki .env da ADMIN_IDS ni to'ldiring")
    me = await tg.call("getMe")
    name = f"riko_by_{me['username']}"
    moods = sorted(p.stem for p in POSES.glob("*.webp"))

    saved = dict(riko_emoji.ids())
    try:
        in_set = [st["custom_emoji_id"] for st in (await tg.call("getStickerSet", name=name))["stickers"]]
    except tg.TelegramError:
        in_set = None

    if in_set is None:
        first = [await upload(owner, m) for m in moods[:50]]
        await tg.call("createNewStickerSet", user_id=owner, name=name, title="Riko",
                      sticker_type="custom_emoji", stickers=first)
        for m in moods[50:]:
            await tg.call("addStickerToSet", user_id=owner, name=name, sticker=await upload(owner, m))
        in_set, saved, missing = [], {}, moods
    else:
        if not saved and len(in_set) == len(moods):
            saved = dict(zip(moods, in_set))  # map file lost: the set keeps the sorted order it was made in
        missing = [m for m in moods if saved.get(m) not in in_set]
        for m in missing:
            await tg.call("addStickerToSet", user_id=owner, name=name, sticker=await upload(owner, m))

    final = [st["custom_emoji_id"] for st in (await tg.call("getStickerSet", name=name))["stickers"]]
    new_ids = [i for i in final if i not in in_set]
    saved.update(zip(missing, new_ids))
    print(f"{len(missing)} ta emoji qo'shildi" if missing else "To'plam allaqachon to'liq")
    riko_emoji.EMOJI_FILE.parent.mkdir(parents=True, exist_ok=True)
    riko_emoji.EMOJI_FILE.write_text(json.dumps(saved, indent=1))
    print(f"OK: {riko_emoji.EMOJI_FILE} ({len(saved)} ta)")
    print(f"To'plam: https://t.me/addemoji/{name}")
    print("Riko bot xabarlarida ko'rinishi uchun bot egasida Telegram Premium bo'lishi kerak.")


if __name__ == "__main__":
    asyncio.run(main())
