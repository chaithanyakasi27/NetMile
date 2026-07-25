# ════════════════════════════════════════════════════════════════
# Market, CarrierCompany, Driver, FuelPrice, ChatSession schemas.
# ════════════════════════════════════════════════════════════════
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ── Market ──────────────────────────────────────────────────────
class MarketOut(BaseModel):
    id: str = Field(alias="_id")
    city: str
    lat: float
    lng: float
    score: int
    loadsPerDay: int
    avgRatePerMile: float
    description: str = ""
    updatedFromSource: str = "simulated"

    model_config = {"populate_by_name": True}


# ── CarrierCompany ──────────────────────────────────────────────
class CarrierCompanyOut(BaseModel):
    id: str = Field(alias="_id")
    name: str
    trucks: int = 1
    onTimePct: float = 85
    acceptRatePct: float = 80
    avgRatePerMile: float = 2.2
    grade: str = "B"
    tenderAcceptProbability: float = 75
    safetyScore: float = 80
    linkedUserId: Optional[str] = None

    model_config = {"populate_by_name": True}


# ── Driver ──────────────────────────────────────────────────────
class DriverStatus(str, Enum):
    driving = "Driving"
    on_duty = "On Duty"
    off_duty = "Off Duty"
    sleeper_berth = "Sleeper Berth"


class DriverOut(BaseModel):
    id: str = Field(alias="_id")
    driverRef: str
    dotNumber: str = ""
    firstName: str
    lastName: str
    vehicleId: str = ""
    truckType: str = "Dry Van"
    make: str = ""
    year: int = 2020
    status: DriverStatus = DriverStatus.off_duty
    city: str = ""
    state: str = ""
    lat: float = 0
    lng: float = 0
    destCity: str = ""
    destState: str = ""
    speedMph: float = 0
    hosRemainingHrs: float = 11
    fuelLevelPct: float = 80
    engineTempF: float = 195
    safetyScore: float = 85
    violations: int = 0
    milesLogged: float = 0
    grossRate: float = 0
    netProfit: float = 0
    fuelCost: float = 0
    driverPay: float = 0
    lastTelemetryAt: Optional[datetime] = None
    telemetrySource: str = "simulated"

    model_config = {"populate_by_name": True}


# ── FuelPrice ───────────────────────────────────────────────────
class FuelPriceOut(BaseModel):
    id: str = Field(alias="_id")
    region: str
    pricePerGallon: float
    fuelType: str = "diesel"
    source: str = "simulated"
    asOf: Optional[datetime] = None

    model_config = {"populate_by_name": True}


# ── ChatSession ─────────────────────────────────────────────────
class ChatMessage(BaseModel):
    role: str  # "user" | "assistant"
    content: str
    createdAt: Optional[datetime] = None


class AssistantType(str, Enum):
    carrier_advisor = "carrier_advisor"
    vendor_procurement = "vendor_procurement"


class ChatHistoryOut(BaseModel):
    messages: list[ChatMessage]


class AdvisorMessageRequest(BaseModel):
    message: str = Field(min_length=1)
    origin: str = "Fort Worth, TX"
    equipment: str = "Any"


class ProcurementMessageRequest(BaseModel):
    message: str = Field(min_length=1)
    origin: Optional[str] = None
    dest: Optional[str] = None
    equipment: Optional[str] = None


class RateRecommendationRequest(BaseModel):
    origin: str = "Chicago, IL"
    dest: str
    miles: float = Field(gt=0)
    equipment: str = "Dry Van"
    weightLbs: float = 38000
    pickupDate: str = "TBD"


# ── Notifications (in-app, e.g. "carrier started your load") ────
class NotificationOut(BaseModel):
    id: str = Field(alias="_id")
    userId: str
    type: str  # "trip_started" | "trip_delivered" | "load_tendered" | ...
    title: str
    body: str
    loadId: Optional[str] = None
    read: bool = False
    createdAt: Optional[datetime] = None

    model_config = {"populate_by_name": True}
