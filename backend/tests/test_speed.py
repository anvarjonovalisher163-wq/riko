import asyncio
from types import SimpleNamespace as NS

import httpx
import openai

from app.config import get_settings
from app.llm import agent, free


def chunk(content=None, tool=None):
    tcs = None
    if tool:
        idx, tid, name, args = tool
        tcs = [NS(index=idx, id=tid, function=NS(name=name, arguments=args))]
    return NS(choices=[NS(delta=NS(content=content, tool_calls=tcs))])


class FakeStream:
    def __init__(self, chunks):
        self.chunks = chunks

    def __aiter__(self):
        return self._gen()

    async def _gen(self):
        for c in self.chunks:
            yield c


class FakeClient:
    def __init__(self, turns, reject_extra=False):
        self.turns, self.calls, self.reject_extra = list(turns), [], reject_extra
        self.chat = NS(completions=NS(create=self.create))

    async def create(self, **kw):
        self.calls.append(kw)
        if self.reject_extra and "reasoning_effort" in kw:
            raise openai.BadRequestError("bad", response=httpx.Response(400, request=httpx.Request("POST", "http://x")), body=None)
        return FakeStream(self.turns.pop(0))


def setup(monkeypatch, db, client):
    s = get_settings()
    for k, v in dict(anthropic_api_key="", free_ai_api_key="k", free_ai_provider="gemini", free_ai_model="",
                     free_ai_base_url="", free_ai_reasoning="low").items():
        monkeypatch.setattr(s, k, v)
    monkeypatch.setattr(free, "client", lambda timeout=60: client)
    from app.deps import get_or_create_user
    from app.models import Dialog
    u = get_or_create_user(db, {"id": 66, "first_name": "S"})
    d = Dialog(user_id=u.id, title="t")
    db.add(d)
    db.commit()
    return u, d


def test_free_chat_streams_text_and_runs_tools(db, monkeypatch):
    client = FakeClient([
        [chunk(tool=(0, "c1", "list_reminders", "{")), chunk(tool=(0, None, None, "}"))],
        [chunk("Sizda "), chunk("eslatma "), chunk("yo'q.")],
    ])
    u, d = setup(monkeypatch, db, client)
    seen = []

    async def on_text(t):
        seen.append(t)

    text, _ = asyncio.run(agent.run_turn_collect(db, u, d, "eslatmalarim?", on_text=on_text))
    assert text == "Sizda eslatma yo'q."
    assert seen == ["Sizda ", "Sizda eslatma ", "Sizda eslatma yo'q."]   # streamed piece by piece
    assert all(c["stream"] and c["reasoning_effort"] == "low" for c in client.calls)
    tool_msg = client.calls[1]["messages"][-1]
    assert tool_msg["role"] == "tool" and tool_msg["tool_call_id"] == "c1"


def test_speed_option_dropped_when_rejected(db, monkeypatch):
    client = FakeClient([[chunk("Salom!")]], reject_extra=True)
    u, d = setup(monkeypatch, db, client)
    text, _ = asyncio.run(agent.run_turn_collect(db, u, d, "salom"))
    assert text == "Salom!" and "reasoning_effort" not in client.calls[-1]


def test_history_trimmed_to_window():
    msgs = [{"role": "system", "content": "s"}] + [
        {"role": "user" if i % 2 == 0 else "assistant", "content": str(i)} for i in range(100)]
    out = agent._trim(msgs, 30)
    assert out[0]["role"] == "system" and len(out) <= 31 and out[1]["role"] == "user" and out[-1]["content"] == "99"
    assert agent._trim(msgs[:5], 30) == msgs[:5]


def test_live_reply_throttles_and_falls_back(monkeypatch):
    from app.routers import telegram
    from app.services import tg

    calls = []

    async def fake_call(method, **p):
        calls.append((method, p.get("text")))
        if method == "sendMessageDraft" and len(calls) > 1:
            raise tg.TelegramError("method not found")

    monkeypatch.setattr(tg, "call", fake_call)
    clock = iter([0.0, 0.1, 1.0, 2.0, 3.0])
    live = telegram.LiveReply(5)
    live.clock = lambda: next(clock)

    async def run():
        for t in ["A", "AB", "ABC", "ABCD", "ABCDE"]:
            await live.update(t)

    asyncio.run(run())
    drafts = [c for c in calls if c[0] == "sendMessageDraft"]
    assert drafts[0][1] == "A" and drafts[1][1] == "ABC"   # "AB" skipped by throttle
    assert len(drafts) == 2 and live.drafts is False          # turned off after the error
