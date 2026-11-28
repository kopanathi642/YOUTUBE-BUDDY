"""Growth → Automations: n8n-style automations (see app/automation.py). Editors build and run them; viewers can look."""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import automation as au
from ..db import get_db
from ..models import Automation, AutomationNotice, AutomationRun, MediaAsset, MediaStatus, Role, User
from ..security import RateLimiter, audit, current_user
from .workspaces import require_member

router = APIRouter(prefix="/automations", tags=["automations"])
run_limiter = RateLimiter(limit=20, window_s=600)
MAX_PER_WORKSPACE = 25


def ser(a: Automation, last: AutomationRun | None = None) -> dict:
    types = [n.get("type") for n in (a.graph or {}).get("nodes") or []]
    trig = "schedule" if "start.schedule" in types else "upload" if "start.upload" in types else "manual"
    return {"id": str(a.id), "workspace_id": str(a.workspace_id), "name": a.name, "enabled": a.enabled, "graph": a.graph, "trigger": trig,
            "next_run_at": a.next_run_at.isoformat() if a.next_run_at and a.enabled else None,
            "last_run_at": a.last_run_at.isoformat() if a.last_run_at else None, "last_status": a.last_status,
            "updated_at": a.updated_at.isoformat() if a.updated_at else None,
            "last_run": ser_run(last) if last else None}


def ser_run(r: AutomationRun) -> dict:
    return {"id": str(r.id), "automation_id": str(r.automation_id), "trigger": r.trigger, "status": r.status, "nodes": r.nodes,
            "summary": r.summary, "error": r.error, "created_at": r.created_at.isoformat(), "finished_at": r.finished_at.isoformat() if r.finished_at else None}


def _load(db: Session, user: User, aid: uuid.UUID, role=Role.viewer) -> Automation:
    a = db.get(Automation, aid)
    if not a:
        raise HTTPException(404, "Automation not found")
    require_member(db, user, a.workspace_id, role)
    return a


def _check(graph: dict) -> None:
    try:
        au.validate(graph)
    except au.StepError as e:
        raise HTTPException(422, str(e))


@router.get("/catalogue")
def catalogue(user: User = Depends(current_user)):
    return {**au.catalogue(), "templates": au.TEMPLATES}


@router.get("")
def list_(workspace_id: uuid.UUID = Query(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_member(db, user, workspace_id, Role.viewer)
    out = []
    for a in db.scalars(select(Automation).where(Automation.workspace_id == workspace_id).order_by(Automation.created_at)).all():
        last = db.scalar(select(AutomationRun).where(AutomationRun.automation_id == a.id).order_by(AutomationRun.created_at.desc()).limit(1))
        out.append(ser(a, last))
    unread = db.scalar(select(func.count()).select_from(AutomationNotice).where(AutomationNotice.workspace_id == workspace_id, AutomationNotice.read_at.is_(None)))
    return {"automations": out, "unread": unread or 0}


class CreateIn(BaseModel):
    workspace_id: uuid.UUID
    name: str = Field(..., min_length=1, max_length=120)
    graph: dict = Field(default_factory=dict)


@router.post("", status_code=201)
def create(body: CreateIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_member(db, user, body.workspace_id, Role.editor)
    n = db.scalar(select(func.count()).select_from(Automation).where(Automation.workspace_id == body.workspace_id)) or 0
    if n >= MAX_PER_WORKSPACE:
        raise HTTPException(409, f"A workspace can have at most {MAX_PER_WORKSPACE} automations")
    graph = body.graph or {"nodes": [{"id": "s", "type": "start.manual", "params": {}, "ui": {"x": 40, "y": 60}}], "edges": []}
    if len(str(graph)) > 200_000:
        raise HTTPException(413, "The automation is too large")
    a = Automation(workspace_id=body.workspace_id, created_by=user.id, name=body.name.strip(), enabled=False, graph=graph, state={})
    db.add(a)
    db.flush()
    audit(db, request, "automation.create", user=user, workspace_id=a.workspace_id, target_type="automation", target_id=a.id)
    db.commit()
    return ser(a)


@router.get("/notices")
def notices(workspace_id: uuid.UUID = Query(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_member(db, user, workspace_id, Role.viewer)
    rows = db.scalars(select(AutomationNotice).where(AutomationNotice.workspace_id == workspace_id).order_by(AutomationNotice.created_at.desc()).limit(50)).all()
    names = {a.id: a.name for a in db.scalars(select(Automation).where(Automation.workspace_id == workspace_id)).all()}
    return [{"id": str(x.id), "title": x.title, "items": x.items, "automation": names.get(x.automation_id), "automation_id": str(x.automation_id) if x.automation_id else None,
             "emailed": x.emailed, "read": x.read_at is not None, "created_at": x.created_at.isoformat()} for x in rows]


class ReadIn(BaseModel):
    workspace_id: uuid.UUID


@router.post("/notices/read")
def read_all(body: ReadIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_member(db, user, body.workspace_id, Role.viewer)
    now = datetime.now(timezone.utc)
    for x in db.scalars(select(AutomationNotice).where(AutomationNotice.workspace_id == body.workspace_id, AutomationNotice.read_at.is_(None))).all():
        x.read_at = now
    db.commit()
    return {"ok": True}


@router.get("/runs/{rid}")
def get_run(rid: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(AutomationRun, rid)
    if not r:
        raise HTTPException(404, "Run not found")
    require_member(db, user, r.workspace_id, Role.viewer)
    return ser_run(r)


@router.get("/{aid}")
def get(aid: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = _load(db, user, aid)
    last = db.scalar(select(AutomationRun).where(AutomationRun.automation_id == a.id).order_by(AutomationRun.created_at.desc()).limit(1))
    return ser(a, last)


class UpdateIn(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=120)
    graph: dict | None = None
    enabled: bool | None = None


@router.put("/{aid}")
def update(aid: uuid.UUID, body: UpdateIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = _load(db, user, aid, Role.editor)
    if body.graph is not None:
        if len(str(body.graph)) > 200_000:
            raise HTTPException(413, "The automation is too large")
        if a.enabled:
            _check(body.graph)
        old_start = [n for n in (a.graph or {}).get("nodes") or [] if n.get("type", "").startswith("start.")]
        new_start = [n for n in body.graph.get("nodes") or [] if n.get("type", "").startswith("start.")]
        a.graph = body.graph
        if old_start != new_start:   # schedule or upload settings changed: compute again
            a.next_run_at = None
            a.state = {k: v for k, v in (a.state or {}).items() if not k.startswith("upload:")}
    if body.name is not None:
        a.name = body.name.strip()
    if body.enabled is not None and body.enabled != a.enabled:
        if body.enabled:
            _check(a.graph)
            a.next_run_at = au.next_run(a.graph, datetime.now(timezone.utc))
            a.state = {k: v for k, v in (a.state or {}).items() if not k.startswith("upload:")}
        a.enabled = body.enabled
        audit(db, request, "automation.enable" if body.enabled else "automation.disable", user=user, workspace_id=a.workspace_id,
              target_type="automation", target_id=a.id)
    if a.enabled and a.next_run_at is None:
        a.next_run_at = au.next_run(a.graph, datetime.now(timezone.utc))
    db.commit()
    return ser(a)


@router.delete("/{aid}", status_code=204)
def delete(aid: uuid.UUID, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = _load(db, user, aid, Role.editor)
    audit(db, request, "automation.delete", user=user, workspace_id=a.workspace_id, target_type="automation", target_id=a.id)
    db.delete(a)
    db.commit()


@router.post("/{aid}/run", status_code=202)
def run_now(aid: uuid.UUID, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = _load(db, user, aid, Role.editor)
    run_limiter.check(f"auto:{user.id}")
    _check(a.graph)
    busy = db.scalar(select(AutomationRun).where(AutomationRun.automation_id == a.id, AutomationRun.status.in_(("queued", "running"))))
    if busy:
        return ser_run(busy)
    items = None
    up = next((n for n in a.graph.get("nodes") or [] if n.get("type") == "start.upload"), None)
    if up:   # a test run uses your latest matching upload
        pr = up.get("params") or {}
        q = select(MediaAsset).where(MediaAsset.workspace_id == a.workspace_id, MediaAsset.status == MediaStatus.ready, MediaAsset.deleted_at.is_(None))
        if pr.get("project_id"):
            try:
                q = q.where(MediaAsset.project_id == uuid.UUID(str(pr["project_id"])))
            except ValueError:
                raise HTTPException(422, "Pick the project again in the start box")
        if (pr.get("kind") or "video") != "any":
            q = q.where(MediaAsset.kind == (pr.get("kind") or "video"))
        m = db.scalar(q.order_by(MediaAsset.created_at.desc()).limit(1))
        if not m:
            raise HTTPException(409, "Upload a file to that project first — a test run uses your latest upload")
        items = [{"title": m.filename, "url": "", "text": "", "asset_id": str(m.id), "project_id": str(m.project_id),
                  "published_at": m.created_at.isoformat(), "source": "upload"}]
    r = au.start_run(db, a, "manual", items=items, user_id=user.id)
    audit(db, request, "automation.run", user=user, workspace_id=a.workspace_id, target_type="automation", target_id=a.id)
    db.commit()
    return ser_run(r)


@router.get("/{aid}/runs")
def runs(aid: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = _load(db, user, aid)
    return [ser_run(r) for r in db.scalars(select(AutomationRun).where(AutomationRun.automation_id == a.id).order_by(AutomationRun.created_at.desc()).limit(20)).all()]
