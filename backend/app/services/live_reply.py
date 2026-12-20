"""An animated "Riko is working" reply that turns into the answer.

When a DM arrives Riko at once replies to it with "Yozyapman" and moving
dots. While a tool runs the line says what it is doing ("Ishlayapman:
Eslatma qo'yilmoqda"); as the answer streams in, the same message shows
the text with a cursor; at the end it is edited into the final answer.
Telegram allows roughly one edit per second per chat, so frames are 1.2 s.
"""
import asyncio
import logging
import time

from . import riko_emoji, tg

log = logging.getLogger(__name__)

DOTS = ["", ".", "..", "..."]
LIMIT = 4000


class LiveReply:
    FRAME = 1.2
    MAX_ANIMATION = 180          # stop animating a stuck turn after 3 minutes
    clock = staticmethod(time.monotonic)

    def __init__(self, chat_id: int, reply_to: int | None = None):
        self.chat_id = chat_id
        self.reply_to = reply_to
        self.message_id: int | None = None
        self.status = "[[coding]] Yozyapman"
        self.text = ""
        self.shown = ""
        self._task: asyncio.Task | None = None

    # ---- telegram helpers (never raise) ----
    async def _send(self, html: str) -> int | None:
        extra = {}
        if self.reply_to:
            extra["reply_parameters"] = {"message_id": self.reply_to, "allow_sending_without_reply": True}
        for body in (html, riko_emoji.plain(html)):
            try:
                m = await tg.call("sendMessage", chat_id=self.chat_id, text=body, parse_mode="HTML", **extra)
                return m.get("message_id") if isinstance(m, dict) else None
            except tg.TelegramError as e:
                log.info("live reply send failed: %s", e)
        return None

    async def _edit(self, html: str) -> bool:
        if self.message_id is None or html == self.shown:
            return True
        for body in (html, riko_emoji.plain(html)):
            try:
                await tg.call("editMessageText", chat_id=self.chat_id, message_id=self.message_id,
                              text=body, parse_mode="HTML")
                self.shown = html
                return True
            except tg.TelegramError as e:
                if "not modified" in str(e):
                    self.shown = html
                    return True
                log.info("live reply edit failed: %s", e)
        return False

    def _frame(self, n: int) -> str:
        if self.text:
            tail = self.text[-(LIMIT - 10):]
            return riko_emoji.escape(tail) + " ▍"
        return riko_emoji.rich(self.status) + DOTS[n % len(DOTS)]

    # ---- lifecycle ----
    async def start(self) -> None:
        self.shown = self._frame(0)
        self.message_id = await self._send(self.shown)
        if self.message_id is not None:
            self._task = asyncio.create_task(self._animate())

    async def _animate(self) -> None:
        started, n = self.clock(), 1
        try:
            while self.clock() - started < self.MAX_ANIMATION:
                await asyncio.sleep(self.FRAME)
                await self._edit(self._frame(n))
                n += 1
        except asyncio.CancelledError:
            pass

    def on_event(self, ev: dict) -> None:
        if ev["type"] == "tool" and ev.get("status") == "start":
            self.status = f"[[checklist]] Ishlayapman: {ev.get('label') or 'vazifa'}"
        elif ev["type"] == "text":
            self.text += ev["delta"]

    async def finish(self, answer: str) -> None:
        """Turn the animated message into the answer (long answers continue in new messages)."""
        if self._task:
            self._task.cancel()
        parts = [answer[i:i + LIMIT] for i in range(0, max(len(answer), 1), LIMIT)]
        first = riko_emoji.escape(parts[0])
        if self.message_id is None or not await self._edit(first):
            await tg.send_message(self.chat_id, parts[0])
        for p in parts[1:]:
            await tg.send_message(self.chat_id, p)
