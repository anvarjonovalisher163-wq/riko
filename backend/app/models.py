from datetime import datetime, timezone

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)  # stored as naive UTC


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    tg_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    first_name: Mapped[str] = mapped_column(String(128), default="")
    username: Mapped[str] = mapped_column(String(64), default="")
    language_code: Mapped[str] = mapped_column(String(8), default="uz")
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Tashkent")
    model_key: Mapped[str] = mapped_column(String(16), default="lite")

    plan: Mapped[str] = mapped_column(String(16), default="trial")   # trial | basic | pro | none
    plan_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Credits granted by the plan expire with the period; purchased ones don't.
    plan_credits: Mapped[int] = mapped_column(Integer, default=0)
    extra_credits: Mapped[int] = mapped_column(Integer, default=0)

    quests_done: Mapped[list] = mapped_column(JSON, default=list)
    quest_reward_claimed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Dialog(Base):
    __tablename__ = "dialogs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(200), default="Yangi suhbat")
    # "app" dialogs live in the mini app; the "telegram" one collects bot DMs
    source: Mapped[str] = mapped_column(String(16), default="app")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Message(Base):
    """One entry of the model-facing history.

    `payload` is the exact message sent to / received from the API, so the
    history can be replayed append-only (thinking blocks included).
    `text` is what the UI shows; rows with visible=False (tool results,
    time notes) are only for the model.
    """

    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    dialog_id: Mapped[int] = mapped_column(ForeignKey("dialogs.id"), index=True)
    role: Mapped[str] = mapped_column(String(16))            # user | assistant | system
    provider: Mapped[str] = mapped_column(String(16), default="anthropic")
    payload: Mapped[dict] = mapped_column(JSON)
    text: Mapped[str] = mapped_column(Text, default="")
    visible: Mapped[bool] = mapped_column(Boolean, default=True)
    attachments: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Reminder(Base):
    __tablename__ = "reminders"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    text: Mapped[str] = mapped_column(Text)
    # text: send `text` as is; agent: run Riko on `text` and send the answer
    mode: Mapped[str] = mapped_column(String(8), default="text")
    next_run_at: Mapped[datetime] = mapped_column(DateTime, index=True)   # UTC
    interval_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Generation(Base):
    __tablename__ = "generations"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(8))            # image | video
    prompt: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), default="pending")  # pending | done | failed
    url: Mapped[str] = mapped_column(String(500), default="")
    provider_job_id: Mapped[str] = mapped_column(String(120), default="")
    cost: Mapped[int] = mapped_column(Integer, default=0)
    charged_plan: Mapped[int] = mapped_column(Integer, default=0)
    charged_extra: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16))           # site | presentation | bot
    title: Mapped[str] = mapped_column(String(200), default="")
    slug: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    brief: Mapped[str] = mapped_column(Text, default="")
    html: Mapped[str] = mapped_column(Text, default="")
    # bot projects
    bot_token_enc: Mapped[str] = mapped_column(Text, default="")
    bot_username: Mapped[str] = mapped_column(String(64), default="")
    bot_secret: Mapped[str] = mapped_column(String(64), default="")
    system_prompt: Mapped[str] = mapped_column(Text, default="")
    # template projects (no AI): template key + the owner's filled-in fields
    template: Mapped[str] = mapped_column(String(32), default="")
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    product: Mapped[str] = mapped_column(String(32))
    stars: Mapped[int] = mapped_column(Integer)
    charge_id: Mapped[str] = mapped_column(String(128), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CreditTx(Base):
    __tablename__ = "credit_tx"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    delta: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class GroupThread(Base):
    """A channel post as it lands in the linked discussion group; its comments are a thread."""
    __tablename__ = "group_threads"

    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, index=True)
    root_id: Mapped[int] = mapped_column(BigInteger, index=True)   # message_id of the post copy in the group
    channel_id: Mapped[int] = mapped_column(BigInteger, default=0)
    post_id: Mapped[int] = mapped_column(BigInteger, default=0)          # the post's id in the channel
    channel_username: Mapped[str] = mapped_column(String(64), default="")
    giveaway: Mapped[bool] = mapped_column(Boolean, default=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    winners: Mapped[list] = mapped_column(JSON, default=list)      # comment message_ids already drawn
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class GroupComment(Base):
    __tablename__ = "group_comments"

    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, index=True)
    root_id: Mapped[int] = mapped_column(BigInteger, index=True)
    message_id: Mapped[int] = mapped_column(BigInteger, index=True)
    sender_id: Mapped[int] = mapped_column(BigInteger)              # user id, or a channel's id when posted as one
    is_person: Mapped[bool] = mapped_column(Boolean, default=True)
    album: Mapped[str] = mapped_column(String(32), default="")      # media_group_id: an album is one comment
    name: Mapped[str] = mapped_column(String(128), default="")
    username: Mapped[str] = mapped_column(String(64), default="")
    text: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CommentReaction(Base):
    """One person's current reaction on a discussion-group comment (one row per emoji)."""
    __tablename__ = "comment_reactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, index=True)
    message_id: Mapped[int] = mapped_column(BigInteger, index=True)
    reactor_id: Mapped[int] = mapped_column(BigInteger)
    emoji: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
