from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import billing
from ..db import get_db
from ..deps import current_user
from ..features import features
from ..llm.registry import all_models
from ..models import CreditTx, User

router = APIRouter(prefix="/api", tags=["me"])


def profile(user: User) -> dict:
    allowed = billing.allowed_models(user)
    return {
        "id": user.id,
        "first_name": user.first_name,
        "username": user.username,
        "timezone": user.timezone,
        "model_key": user.model_key if user.model_key in allowed else "lite",
        "plan": user.plan,
        "plan_title": billing.PLANS[user.plan].title if user.plan in billing.PLANS else "Yo'q",
        "plan_until": user.plan_until.isoformat() if user.plan_until else None,
        "plan_active": billing.plan_active(user),
        "days_left": billing.days_left(user.plan_until),
        "credits": billing.balance(user),
        "plan_credits": user.plan_credits,
        "extra_credits": user.extra_credits,
        "quests": [{"key": q, "done": q in (user.quests_done or [])} for q in billing.QUESTS],
        "quest_reward": billing.settings.quest_reward,
        "quest_reward_claimed": user.quest_reward_claimed,
        "features": features(),
        "models": [{"key": m.key, "label": m.label, "tagline": m.tagline,
                    "cost": billing.COSTS[m.cost_key], "locked": m.key not in allowed}
                   for m in all_models()],
    }


@router.get("/me")
def me(user: User = Depends(current_user)):
    return profile(user)


class Settings(BaseModel):
    model_key: str | None = None
    timezone: str | None = None


@router.patch("/me")
def update_me(body: Settings, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.model_key is not None:
        if body.model_key not in {m.key for m in all_models()}:
            raise HTTPException(400, "Bunday model yo'q")
        if body.model_key not in billing.allowed_models(user):
            raise HTTPException(403, "Bu model tarifingizga kirmaydi")
        user.model_key = body.model_key
    if body.timezone is not None:
        try:
            ZoneInfo(body.timezone)
        except (ZoneInfoNotFoundError, ValueError) as e:
            raise HTTPException(400, "Vaqt mintaqasi noto'g'ri") from e
        user.timezone = body.timezone
    db.commit()
    return profile(user)


@router.post("/quests/claim")
def claim(user: User = Depends(current_user), db: Session = Depends(get_db)):
    reward = billing.claim_quest_reward(db, user)
    return {"reward": reward, "me": profile(user)}


@router.get("/catalog")
def catalog():
    return {
        "plans": [{"key": p.key, "title": p.title, "days": p.days, "credits": p.credits,
                   "stars": p.stars, "models": list(p.models)}
                  for p in billing.PLANS.values() if p.key != "trial"],
        "packs": [{"key": k, "credits": c, "stars": s} for k, (c, s) in billing.PACKS.items()],
        "costs": billing.COSTS,
    }


@router.get("/credits/history")
def history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = (db.query(CreditTx).filter(CreditTx.user_id == user.id)
            .order_by(CreditTx.id.desc()).limit(100).all())
    return [{"delta": r.delta, "reason": r.reason, "at": r.created_at.isoformat()} for r in rows]
