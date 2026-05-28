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
    payout_method: str = "ln_address"   # výchozí: přímý Lightning payout
    ln_address: Optional[str] = None    # např. alias@bitlifi.com

class ChildResponse(BaseModel):
    id: int
    name: str
    active: bool
    payout_method: str
    ln_address: Optional[str] = None


# --- Tasks ---

class TaskCreate(BaseModel):
    title: str
    reward_czk: float = Field(gt=0, description="Odměna v CZK (např. 5.00)")
    sort_order: int = 0

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    reward_czk: Optional[float] = Field(default=None, gt=0)
    active: Optional[bool] = None
    sort_order: Optional[int] = None

class TaskResponse(BaseModel):
    id: int
    title: str
    reward_czk: float
    active: bool
    sort_order: int


# --- Completions ---

class CompletionCreate(BaseModel):
    child_id: int
    task_id: int

class CompletionReview(BaseModel):
    note: Optional[str] = None

class CompletionResponse(BaseModel):
    id: int
    child_id: int
    task_id: int
    task_title: Optional[str] = None
    reward_czk: Optional[float] = None
    reward_sats: Optional[int] = None
    rate_czk_per_btc: Optional[float] = None
    status: str
    submitted_at: str
    reviewed_at: Optional[str] = None
    review_note: Optional[str] = None


# --- Payouts (dříve Settlements) ---

class PayoutResponse(BaseModel):
    id: Optional[int] = None
    child_id: int
    total_sats: int
    total_czk: float
    pending_count: int = 0              # počet nevyplacených completions
    status: str                         # 'open' | 'paid' | 'failed'
    ln_payment_hash: Optional[str] = None  # payment_hash (přímý) nebo voucher ID (fallback)
    paid_at: Optional[str] = None


# --- CoinGecko ---

class RateResponse(BaseModel):
    rate_czk_per_btc: float
    source: str  # 'cache' nebo 'coingecko'
