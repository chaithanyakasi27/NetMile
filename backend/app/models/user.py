# ════════════════════════════════════════════════════════════════
# User schemas — supports both "carrier" and "vendor" account
# types (matching the frontend's Carrier/Vendor role switch).
# MongoDB has no schema enforcement of its own here; Pydantic does
# the validation work FastAPI needs at the API boundary.
# ════════════════════════════════════════════════════════════════
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class Role(str, Enum):
    carrier = "carrier"
    vendor = "vendor"
    admin = "admin"


class Equipment(str, Enum):
    dry_van = "Dry Van"
    reefer = "Reefer"
    flatbed = "Flatbed"
    step_deck = "Step Deck"
    tanker = "Tanker"
    any = "Any"


class CostProfile(BaseModel):
    fuel: float = 0.60
    driverPay: float = 0.45
    insurance: float = 0.08
    maintenance: float = 0.15
    tolls: float = 0.05


class TelematicsConnection(BaseModel):
    """A carrier's own Samsara/Motive account, linked via a token they
    generate themselves from their own fleet dashboard — NetMile never
    has its own Samsara/Motive account, this is always per-carrier."""
    provider: str = ""  # "samsara" | "motive" | ""  (empty = not connected)
    apiToken: str = ""
    vehicleId: str = ""  # optional — narrows to one vehicle if a fleet has many


class CarrierProfile(BaseModel):
    homeBaseCity: str = "Fort Worth, TX"
    equipmentTypes: list[str] = Field(default_factory=lambda: ["Dry Van"])
    mcNumber: str = ""
    dotNumber: str = ""
    fleetSize: int = 1
    costProfile: CostProfile = Field(default_factory=CostProfile)
    telematics: TelematicsConnection = Field(default_factory=TelematicsConnection)


class VendorProfile(BaseModel):
    companyName: str = ""
    industry: str = "General Freight"
    monthlyLoadVolume: int = 0
    preferredLanes: list[str] = Field(default_factory=list)


class UserRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    name: str = Field(min_length=1)
    role: Role
    phone: str = ""
    carrierProfile: Optional[CarrierProfile] = None
    vendorProfile: Optional[VendorProfile] = None


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserUpdateRequest(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    carrierProfile: Optional[CarrierProfile] = None
    vendorProfile: Optional[VendorProfile] = None


class RefreshRequest(BaseModel):
    refreshToken: str


class UserOut(BaseModel):
    """Safe, public-facing user representation — never includes passwordHash."""

    id: str = Field(alias="_id")
    email: str
    name: str
    role: Role
    phone: str = ""
    isActive: bool = True
    lastLoginAt: Optional[datetime] = None
    carrierProfile: Optional[CarrierProfile] = None
    vendorProfile: Optional[VendorProfile] = None
    createdAt: Optional[datetime] = None
    updatedAt: Optional[datetime] = None

    model_config = {"populate_by_name": True}


class AuthResponse(BaseModel):
    user: UserOut
    accessToken: str
    refreshToken: str
