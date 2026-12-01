import os
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException

from app.database import get_db
from app.models import ChildCreate, ChildResponse, ChildPinSet, ChildLogin, ChildTokenResponse
from app.auth import (
    require_parent,
    hash_pin,
    verify_pin,
    create_child_session_token,
    SESSION_TTL,
)

router = APIRouter()

MAX_ATTEMPTS = int(os.getenv("PIN_MAX_ATTEMPTS", "5"))
LOCKOUT_MINUTES = int(os.getenv("PIN_LOCKOUT_MINUTES", "5"))


@router.get("/public",
            summary="Seznam aktivnich deti – jmena, ID a info o PINu (verejne, bez auth)",
            response_model=list[dict])
async def list_children_public(db=Depends(get_db)):
    async with db.execute(
        "SELECT id, name, (pin_hash IS NOT NULL) AS has_pin "
        "FROM children WHERE active=1 ORDER BY id"
    ) as cur:
        rows = await cur.fetchall()
    return [
        {"id": r["id"], "name": r["name"], "has_pin": bool(r["has_pin"])}
        for r in rows
    ]


@router.get("/", response_model=list[dict],
            summary="Seznam deti vcetne info o PINu (rodic)",
            dependencies=[Depends(require_parent)])
async def list_children(db=Depends(get_db)):
    async with db.execute(
        "SELECT id, name, active, payout_method, ln_address, "
        "(pin_hash IS NOT NULL) AS has_pin "
        "FROM children ORDER BY id"
    ) as cur:
        rows = await cur.fetchall()
    result = []
    for r in rows:
        item = dict(r)
        item["has_pin"] = bool(item["has_pin"])
        result.append(item)
    return result


@router.post("/", response_model=ChildResponse,
             summary="Pridej dite (rodic)",
             dependencies=[Depends(require_parent)])
async def create_child(body: ChildCreate, db=Depends(get_db)):
    async with db.execute(
        "INSERT INTO children (name, payout_method, ln_address) VALUES (?, ?, ?) RETURNING id, name, active, payout_method, ln_address",
        (body.name, body.payout_method, body.ln_address)
    ) as cur:
        row = await cur.fetchone()
    await db.commit()
    return dict(row)


@router.patch("/{child_id}", response_model=ChildResponse,
              summary="Uprav dite (rodic)",
              dependencies=[Depends(require_parent)])
async def update_child(child_id: int, body: ChildCreate, db=Depends(get_db)):
    async with db.execute(
        "SELECT id FROM children WHERE id=?", (child_id,)
    ) as cur:
        if not await cur.fetchone():
            raise HTTPException(404, "Dite nenalezeno")

    await db.execute(
        "UPDATE children SET name=?, payout_method=?, ln_address=? WHERE id=?",
        (body.name, body.payout_method, body.ln_address, child_id)
    )
    await db.commit()

    async with db.execute(
        "SELECT id, name, active, payout_method, ln_address FROM children WHERE id=?",
        (child_id,)
    ) as cur:
        row = await cur.fetchone()
    return dict(row)


@router.put("/{child_id}/pin",
            summary="Nastav/zmen PIN ditete (rodic)",
            dependencies=[Depends(require_parent)])
async def set_child_pin(child_id: int, body: ChildPinSet, db=Depends(get_db)):
    async with db.execute(
        "SELECT id FROM children WHERE id=?", (child_id,)
    ) as cur:
        if not await cur.fetchone():
            raise HTTPException(404, "Dite nenalezeno")

    await db.execute(
        "UPDATE children SET pin_hash=?, pin_failed_attempts=0, pin_locked_until=NULL WHERE id=?",
        (hash_pin(body.pin), child_id)
    )
    await db.execute(
        "INSERT INTO audit_log (action, target_id, detail) VALUES ('child_pin_set', ?, ?)",
        (child_id, f"child_id={child_id}")
    )
    await db.commit()
    return {"status": "ok", "child_id": child_id, "has_pin": True}


@router.delete("/{child_id}/pin",
               summary="Odstran PIN ditete (rodic)",
               dependencies=[Depends(require_parent)])
async def clear_child_pin(child_id: int, db=Depends(get_db)):
    async with db.execute(
        "SELECT id FROM children WHERE id=?", (child_id,)
    ) as cur:
        if not await cur.fetchone():
            raise HTTPException(404, "Dite nenalezeno")

    await db.execute(
        "UPDATE children SET pin_hash=NULL, pin_failed_attempts=0, pin_locked_until=NULL WHERE id=?",
        (child_id,)
    )
    await db.execute(
        "INSERT INTO audit_log (action, target_id, detail) VALUES ('child_pin_cleared', ?, ?)",
        (child_id, f"child_id={child_id}")
    )
    await db.commit()
    return {"status": "ok", "child_id": child_id, "has_pin": False}


@router.post("/{child_id}/login", response_model=ChildTokenResponse,
             summary="Prihlaseni ditete PINem (verejne)")
async def child_login(child_id: int, body: ChildLogin, db=Depends(get_db)):
    async with db.execute(
        "SELECT id, pin_hash, pin_failed_attempts, pin_locked_until "
        "FROM children WHERE id=? AND active=1",
        (child_id,)
    ) as cur:
        row = await cur.fetchone()

    if not row or not row["pin_hash"]:
        raise HTTPException(401, "Nesprávný PIN.")

    if row["pin_locked_until"]:
        locked_until = datetime.fromisoformat(row["pin_locked_until"])
        if datetime.utcnow() < locked_until:
            remaining = int((locked_until - datetime.utcnow()).total_seconds() / 60) + 1
            raise HTTPException(429, f"Příliš mnoho pokusů. Zkus to za {remaining} min.")

    if not verify_pin(body.pin, row["pin_hash"]):
        attempts = row["pin_failed_attempts"] + 1
        locked = None
        if attempts >= MAX_ATTEMPTS:
            locked = (datetime.utcnow() + timedelta(minutes=LOCKOUT_MINUTES)).isoformat()
            attempts = 0
        await db.execute(
            "UPDATE children SET pin_failed_attempts=?, pin_locked_until=? WHERE id=?",
            (attempts, locked, child_id)
        )
        await db.commit()
        raise HTTPException(401, "Nesprávný PIN.")

    await db.execute(
        "UPDATE children SET pin_failed_attempts=0, pin_locked_until=NULL WHERE id=?",
        (child_id,)
    )
    await db.commit()

    token = create_child_session_token(child_id)
    return ChildTokenResponse(
        access_token=token,
        expires_in_seconds=SESSION_TTL,
        child_id=child_id,
    )


@router.patch("/{child_id}/deactivate",
              summary="Deaktivuj dite – soft delete (rodic)",
              dependencies=[Depends(require_parent)])
async def deactivate_child(child_id: int, db=Depends(get_db)):
    async with db.execute(
        "SELECT id, active FROM children WHERE id=?", (child_id,)
    ) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Dite nenalezeno")
    if not row["active"]:
        raise HTTPException(400, "Dite je jiz deaktivovano")

    await db.execute("UPDATE children SET active=0 WHERE id=?", (child_id,))
    await db.execute(
        "INSERT INTO audit_log (action, target_id, detail) VALUES ('child_deactivated', ?, ?)",
        (child_id, f"child_id={child_id}")
    )
    await db.commit()
    return {"id": child_id, "active": False}


@router.patch("/{child_id}/activate",
              summary="Reaktivuj dite (rodic)",
              dependencies=[Depends(require_parent)])
async def activate_child(child_id: int, db=Depends(get_db)):
    async with db.execute(
        "SELECT id, active FROM children WHERE id=?", (child_id,)
    ) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Dite nenalezeno")
    if row["active"]:
        raise HTTPException(400, "Dite je jiz aktivni")

    await db.execute("UPDATE children SET active=1 WHERE id=?", (child_id,))
    await db.execute(
        "INSERT INTO audit_log (action, target_id, detail) VALUES ('child_activated', ?, ?)",
        (child_id, f"child_id={child_id}")
    )
    await db.commit()
    return {"id": child_id, "active": True}


@router.delete("/{child_id}",
               summary="Trvale vymaz dite z DB (jen neaktivni, rodic)",
               dependencies=[Depends(require_parent)])
async def delete_child(child_id: int, db=Depends(get_db)):
    """
    Trvale odstranuje dite a vsechna jeho data (tasks, completions, payouts).
    Povolen pouze pro neaktivni deti (active=0) jako bezpecnostni pojistka.
    """
    async with db.execute(
        "SELECT id, name, active FROM children WHERE id=?", (child_id,)
    ) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Dite nenalezeno")
    if row["active"]:
        raise HTTPException(400, "Nejdriv deaktivuj dite, pak ho muzes vymazat.")

    name = row["name"]
    await db.execute("DELETE FROM task_completions WHERE child_id=?", (child_id,))
    await db.execute("DELETE FROM payouts WHERE child_id=?", (child_id,))
    await db.execute("DELETE FROM children WHERE id=?", (child_id,))
    await db.execute(
        "INSERT INTO audit_log (action, target_id, detail) VALUES ('child_deleted', ?, ?)",
        (child_id, f"child_id={child_id}, name={name}")
    )
    await db.commit()
    return {"status": "deleted", "id": child_id, "name": name}
