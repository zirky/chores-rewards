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
    payout_method: str = "ln_address"
    ln_address: Optional[str] = None

class ChildResponse(BaseModel):
    id: int
    name: str
    active: bool
    payout_method: str
    ln_address: Optional[str] = None


# --- Child PIN ---

class ChildPinSet(BaseModel):
    pin: str = Field(pattern=r"^\d{4,6}$", description="PIN dítěte: 4–6 číslic")

class ChildLogin(BaseModel):
    pin: str = Field(pattern=r"^\d{4,6}$")

class ChildTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    child_id: int


# --- Tasks ---

class TaskCreate(BaseModel):
    title: str
    reward_czk: float = Field(gt=0, description="Odmena v CZK (napr. 5.00)")
    sort_order: int = 0
    daily_limit: int = Field(default=1, ge=0, description="Max splneni za den (0 = neomezeno)")
    weekly_limit: int = Field(default=0, ge=0, description="Max splneni za tyden (0 = neaktivni)")
    shared: bool = Field(default=False, description="Sdileny ukol – daily/weekly limit plati globalne pro vsechny deti")

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    reward_czk: Optional[float] = Field(default=None, gt=0)
    active: Optional[bool] = None
    sort_order: Optional[int] = None
    daily_limit: Optional[int] = Field(default=None, ge=0)
    weekly_limit: Optional[int] = Field(default=None, ge=0)
    shared: Optional[bool] = None

class TaskResponse(BaseModel):
    id: int
    title: str
    reward_czk: float
    active: bool
    sort_order: int
    daily_limit: int = 1
    weekly_limit: int = 0
    shared: bool = False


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


# --- Payouts (drive Settlements) ---

class PayoutResponse(BaseModel):
    id: Optional[int] = None
    child_id: int
    total_sats: int
    total_czk: float
    pending_count: int = 0
    status: str
    ln_payment_hash: Optional[str] = None
    paid_at: Optional[str] = None

    # --- Preview pole (neovlivňují logiku výplaty) ---
    # Aktuálně schváleno bez multiplikátoru (base součet)
    approved_base_sats: Optional[int] = None
    # Kolik sats přidá multiplikátor nad base (odhad)
    estimated_multiplier_bonus_sats: Optional[int] = None
    # Schválené streak bonusy k výplatě
    approved_bonus_sats: Optional[int] = None


# --- CoinGecko ---

class RateResponse(BaseModel):
    rate_czk_per_btc: float
    rate_usd_per_btc: float
    source: str
