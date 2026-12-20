"""Credits, plans and Telegram Stars products.

One currency (credits) pays for everything. Plan credits are granted per
period and expire with it; purchased credits (packs, quest reward) stay.
Spending takes plan credits first.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .config import get_settings
from .models import CreditTx, User, utcnow

settings = get_settings()

# What each action costs, in credits.
COSTS = {
    "chat_lite": 1,
    "chat_gpt": 2,
    "chat_pro": 3,
    "chat_max": 6,
    "image": 10,
    "video": 30,
    "site": 25,
    "site_edit": 10,
    "site_template": 5,
    "bot_create": 5,
    "bot_reply": 1,
    "reminder_agent": 2,
}


@dataclass(frozen=True)
class Plan:
    key: str
    title: str
    days: int
    credits: int
    stars: int
    models: tuple[str, ...]


PLANS = {
    "trial": Plan("trial", "Sinov", settings.trial_days, settings.trial_credits, 0, ("lite",)),
    "basic": Plan("basic", "Asosiy", 30, 300, 250, ("lite", "gpt", "pro")),
    "pro": Plan("pro", "Pro", 30, 1200, 750, ("lite", "gpt", "pro", "max")),
}

# credit packs: key -> (credits, stars)
PACKS = {
    "pack_250": (250, 60),
    "pack_900": (900, 200),
    "pack_3250": (3250, 650),
    "pack_10500": (10500, 1900),
}

QUESTS = ("site", "bot", "presentation", "image", "video")


class InsufficientCredits(HTTPException):
    def __init__(self, need: int, have: int):
        super().__init__(
            status_code=402,
            detail={"code": "no_credits", "need": need, "have": have,
                    "message": f"Kredit yetmaydi: kerak {need}, bor {have}."},
        )


def refresh_plan(db: Session, user: User) -> None:
    """Expire the plan lazily: once plan_until has passed, plan credits go."""
    if user.plan != "none" and user.plan_until and user.plan_until < utcnow():
        user.plan = "none"
        if user.plan_credits:
            db.add(CreditTx(user_id=user.id, delta=-user.plan_credits, reason="plan_expired"))
        user.plan_credits = 0
        db.commit()


def plan_active(user: User) -> bool:
    return user.plan != "none" and user.plan_until is not None and user.plan_until > utcnow()


def balance(user: User) -> int:
    return user.plan_credits + user.extra_credits


def allowed_models(user: User) -> tuple[str, ...]:
    plan = PLANS.get(user.plan)
    if plan and plan_active(user):
        return plan.models
    return ("lite",)


def charge(db: Session, user: User, amount: int, reason: str) -> tuple[int, int]:
    """Take `amount` credits; returns (from_plan, from_extra) for refunds.

    Raises InsufficientCredits (HTTP 402) without changing anything.
    """
    refresh_plan(db, user)
    db.refresh(user)
    if amount <= 0:
        return 0, 0
    if balance(user) < amount:
        raise InsufficientCredits(amount, balance(user))
    from_plan = min(user.plan_credits, amount)
    from_extra = amount - from_plan
    user.plan_credits -= from_plan
    user.extra_credits -= from_extra
    db.add(CreditTx(user_id=user.id, delta=-amount, reason=reason))
    db.commit()
    return from_plan, from_extra


def refund(db: Session, user: User, taken: tuple[int, int], reason: str) -> None:
    from_plan, from_extra = taken
    if not (from_plan or from_extra):
        return
    # plan credits only come back if the plan is still running
    if plan_active(user):
        user.plan_credits += from_plan
    else:
        from_plan = 0
    user.extra_credits += from_extra
    db.add(CreditTx(user_id=user.id, delta=from_plan + from_extra, reason=f"refund:{reason}"))
    db.commit()


def start_trial(user: User) -> None:
    plan = PLANS["trial"]
    user.plan = "trial"
    user.plan_until = utcnow() + timedelta(days=plan.days)
    user.plan_credits = plan.credits


def apply_product(db: Session, user: User, product: str) -> str:
    """Grant what a paid product gives. Returns a short Uzbek confirmation."""
    refresh_plan(db, user)
    if product in PLANS and product != "trial":
        plan = PLANS[product]
        now = utcnow()
        # renewing the same plan extends it; switching starts a new period
        start = user.plan_until if (user.plan == product and user.plan_until and user.plan_until > now) else now
        user.plan = product
        user.plan_until = start + timedelta(days=plan.days)
        user.plan_credits += plan.credits
        db.add(CreditTx(user_id=user.id, delta=plan.credits, reason=f"plan:{product}"))
        db.commit()
        return f"«{plan.title}» tarifi {user.plan_until:%d.%m.%Y} gacha faollashtirildi, +{plan.credits} kredit."
    if product in PACKS:
        credits, _ = PACKS[product]
        user.extra_credits += credits
        db.add(CreditTx(user_id=user.id, delta=credits, reason=f"pack:{product}"))
        db.commit()
        return f"+{credits} kredit qo'shildi."
    raise ValueError(f"unknown product {product}")


def product_price(product: str) -> tuple[str, int]:
    """(title, stars) for an invoice."""
    if product in PLANS and product != "trial":
        p = PLANS[product]
        return f"Riko {p.title} — 30 kun", p.stars
    if product in PACKS:
        credits, stars = PACKS[product]
        return f"{credits} kredit", stars
    raise ValueError(product)


def mark_quest(db: Session, user: User, quest: str) -> None:
    if quest in QUESTS and quest not in (user.quests_done or []):
        user.quests_done = [*(user.quests_done or []), quest]
        db.commit()


def claim_quest_reward(db: Session, user: User) -> int:
    if user.quest_reward_claimed:
        raise HTTPException(400, "Mukofot allaqachon olingan")
    if set(QUESTS) - set(user.quests_done or []):
        raise HTTPException(400, "Hali hamma vazifa bajarilmagan")
    user.quest_reward_claimed = True
    user.extra_credits += settings.quest_reward
    db.add(CreditTx(user_id=user.id, delta=settings.quest_reward, reason="quests"))
    db.commit()
    return settings.quest_reward


def days_left(until: datetime | None) -> int:
    if not until:
        return 0
    return max(0, (until - utcnow()).days)
