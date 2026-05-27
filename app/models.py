from pydantic import BaseModel, Field
from typing import Optional


# --- Auth ---

class PinSetup(BaseModel):
    pin: str = Field(min_length=4, max_length=12)

class PinVerify(BaseModel):
    pin: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int


# --- Children ---

class ChildCreate(BaseModel):
    name: str
    payout_method: str = "voucher"
    ln_address: Optional[str] = None

class ChildOut(BaseModel):
    id: int
    name: str
    active: bool
    payout_method: str
    ln_address: Optional[str]


# --- Tasks ---

class TaskCreate(BaseModel):
    title: str
    reward_sats: int = Field(gt=0)
    sort_order: int = 0

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    reward_sats: Optional[int] = Field(default=None, gt=0)
    active: Optional[bool] = None
    sort_order: Optional[int] = None

class TaskOut(BaseModel):
    id: int
    title: str
    reward_sats: int
    active: bool
    sort_order: int


# --- Task Completions ---

class CompletionCreate(BaseModel):
    child_id: int
    task_id: int

class CompletionReview(BaseModel):
    note: Optional[str] = None

class CompletionOut(BaseModel):
    id: int
    child_id: int
    task_id: int
    task_title: Optional[str] = None
    reward_sats: Optional[int] = None
    week_key: str
    status: str
    submitted_at: str
    reviewed_at: Optional[str]
    review_note: Optional[str]


# --- Settlements ---

class SettlementOut(BaseModel):
    id: Optional[int]
    child_id: int
    week_key: str
    total_sats: int
    status: str
    voucher_url: Optional[str] = None
    paid_at: Optional[str] = None
