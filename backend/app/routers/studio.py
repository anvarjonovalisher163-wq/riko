from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import billing
from ..db import get_db
from ..deps import current_user
from ..features import SOON, features
from ..models import Generation, User
from ..services import imagegen, videogen

router = APIRouter(prefix="/api/studio", tags=["studio"])


def gen_out(g: Generation) -> dict:
    return {"id": g.id, "kind": g.kind, "prompt": g.prompt, "status": g.status, "url": g.url,
            "cost": g.cost, "error": g.error, "at": g.created_at.isoformat()}


@router.get("")
def gallery(kind: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = db.query(Generation).filter(Generation.user_id == user.id)
    if kind in ("image", "video"):
        q = q.filter(Generation.kind == kind)
    return [gen_out(g) for g in q.order_by(Generation.id.desc()).limit(200).all()]


class Create(BaseModel):
    kind: Literal["image", "video"]
    prompt: str = Field(min_length=3, max_length=4000)
    aspect: Literal["square", "portrait", "landscape"] = "square"


@router.post("")
async def create(body: Create, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not features()[body.kind]:
        raise HTTPException(503, SOON[body.kind])
    cost = billing.COSTS[body.kind]
    taken = billing.charge(db, user, cost, body.kind)
    g = Generation(user_id=user.id, kind=body.kind, prompt=body.prompt, cost=cost,
                   charged_plan=taken[0], charged_extra=taken[1])
    try:
        if body.kind == "image":
            g.url = await imagegen.generate(body.prompt, body.aspect)
            g.status = "done"
        else:
            g.provider_job_id = await videogen.start(body.prompt)
    except (imagegen.ImageError, videogen.VideoError) as e:
        billing.refund(db, user, taken, body.kind)
        raise HTTPException(502, str(e)) from e
    db.add(g)
    db.commit()
    if g.status == "done":
        billing.mark_quest(db, user, body.kind)
    return gen_out(g)


@router.delete("/{gen_id}")
def delete(gen_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    g = db.get(Generation, gen_id)
    if not g or g.user_id != user.id:
        raise HTTPException(404, "Topilmadi")
    db.delete(g)
    db.commit()
    return {"ok": True}
