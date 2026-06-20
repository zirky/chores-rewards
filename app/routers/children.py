from fastapi import APIRouter, Depends, HTTPException

from app.database import get_db
from app.models import ChildCreate, ChildResponse
from app.auth import require_parent

router = APIRouter()


@router.get("/public",
            summary="Seznam aktivnich deti – jmena a ID (verejne, bez auth)",
            response_model=list[dict])
async def list_children_public(db=Depends(get_db)):
    async with db.execute(
        "SELECT id, name FROM children WHERE active=1 ORDER BY id"
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


@router.get("/", response_model=list[ChildResponse],
            summary="Seznam deti (rodic)",
            dependencies=[Depends(require_parent)])
async def list_children(db=Depends(get_db)):
    async with db.execute(
        "SELECT id, name, active, payout_method, ln_address FROM children ORDER BY id"
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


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
