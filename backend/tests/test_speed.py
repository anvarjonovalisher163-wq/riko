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
    text, _ = asyncio.run(agent.run_turn_collect(db, u, d, "eslatmalarim?", on_event=seen.append))
    assert text == "Sizda eslatma yo'q."
    assert [e["delta"] for e in seen if e["type"] == "text"] == ["Sizda ", "eslatma ", "yo'q."]   # streamed
    assert any(e["type"] == "tool" and e["status"] == "start" for e in seen)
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


def test_live_reply_animates_then_becomes_answer(monkeypatch):
    from app.services import live_reply, tg

    calls = []

    async def fake_call(method, **p):
        calls.append((method, p))
        return {"message_id": 77} if method == "sendMessage" else True

    monkeypatch.setattr(tg, "call", fake_call)
    monkeypatch.setattr(live_reply.LiveReply, "FRAME", 0.01)

    async def run():
        live = live_reply.LiveReply(5, reply_to=9)
        await live.start()
        await asyncio.sleep(0.05)                          # a few dot frames
        live.on_event({"type": "tool", "status": "start", "label": "Eslatma qo'yilmoqda"})
        await asyncio.sleep(0.03)
        live.on_event({"type": "text", "delta": "Tayyor <b>"})
        await asyncio.sleep(0.03)
        await live.finish("Tayyor <b>!")

    asyncio.run(run())
    first = calls[0][1]
    assert calls[0][0] == "sendMessage" and first["reply_parameters"]["message_id"] == 9
    assert "Yozyapman" in first["text"]
    edits = [p["text"] for m, p in calls if m == "editMessageText"]
    assert any(e.startswith("💻 Yozyapman.") or "Yozyapman." in e for e in edits)   # dots move
    assert any("Ishlayapman: Eslatma qo'yilmoqda" in e for e in edits)
    assert not any("Tayyor" in e for e in edits[:-1])                               # no half answers
    assert "Yozyapman" in edits[-2]                                                  # animating until the end
    assert edits[-1] == "Tayyor &lt;b&gt;!"                                         # final answer, same message
    assert all(p.get("message_id") == 77 for m, p in calls if m == "editMessageText")
