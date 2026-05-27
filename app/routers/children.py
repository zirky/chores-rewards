from fastapi import APIRouter, Depends, HTTPException
from aiosqlite import Connection

from app.database import get_db
from app.models import ChildCreate, ChildOut
from app.auth import require_parent

router = APIRouter()


@router.get("/", response_model=list[ChildOut], summary="Seznam dětí (rodič)")
async def list_children(
    token: str = Depends(require_parent),
    db: Connection = Depends(get_db),
):
    async with db.execute(
        "SELECT id, name, active, payout_method, ln_address FROM children ORDER BY id"
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


@router.post("/", response_model=ChildOut, summary="Přidat dítě (rodič)")
async def create_child(
    body: ChildCreate,
    token: str = Depends(require_parent),
    db: Connection = Depends(get_db),
):
    cur = await db.execute(
        "INSERT INTO children (name, payout_method, ln_address) VALUES (?, ?, ?) "
        "RETURNING id, name, active, payout_method, ln_address",
        (body.name, body.payout_method, body.ln_address),
    )
    row = await cur.fetchone()
    await db.execute(
        "INSERT INTO audit_log (action, target_id, detail) VALUES ('child_created', ?, ?)",
        (row["id"], body.name),
    )
    await db.commit()
    return dict(row)


@router.patch("/{child_id}", response_model=ChildOut, summary="Upravit dítě (rodič)")
async def update_child(
    child_id: int,
    body: ChildCreate,
    token: str = Depends(require_parent),
    db: Connection = Depends(get_db),
):
    async with db.execute("SELECT * FROM children WHERE id=?", (child_id,)) as cur:
        existing = await cur.fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Dítě nenalezeno.")

    await db.execute(
        "UPDATE children SET name=?, payout_method=?, ln_address=? WHERE id=?",
        (body.name, body.payout_method, body.ln_address, child_id),
    )
    await db.execute(
        "INSERT INTO audit_log (action, target_id, detail) VALUES ('child_updated', ?, ?)",
        (child_id, body.name),
    )
    await db.commit()

    async with db.execute(
        "SELECT id, name, active, payout_method, ln_address FROM children WHERE id=?",
        (child_id,),
    ) as cur:
        row = await cur.fetchone()
    return dict(row)


@router.delete("/{child_id}", summary="Deaktivovat dítě (rodič)")
async def deactivate_child(
    child_id: int,
    token: str = Depends(require_parent),
    db: Connection = Depends(get_db),
):
    async with db.execute("SELECT id FROM children WHERE id=?", (child_id,)) as cur:
        if not await cur.fetchone():
            raise HTTPException(status_code=404, detail="Dítě nenalezeno.")
    await db.execute("UPDATE children SET active=0 WHERE id=?", (child_id,))
    await db.execute(
        "INSERT INTO audit_log (action, target_id, detail) VALUES ('child_deactivated', ?, '')",
        (child_id,),
    )
    await db.commit()
    return {"status": "deactivated", "id": child_id}
