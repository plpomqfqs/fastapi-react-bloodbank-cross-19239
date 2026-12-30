"""Wire schemas for catalog reads.

Response models pin the exact field set clients may rely on, so internal
storage changes cannot leak extra columns into the API by accident. Query
vocabularies live here as well, giving routes and documentation one shared
definition of the allowed filter values.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

ABO_GROUPS = ("O", "A", "B", "AB")
RH_FACTORS = ("+", "-")
COMPONENTS = ("RBC", "PLASMA")
UNIT_STATUSES = ("AVAILABLE", "RESERVED", "ISSUED")
CROSSMATCH_RESULTS = ("COMPATIBLE", "INCOMPATIBLE")
SORT_KEYS = ("id", "expires_at", "volume_ml", "shelf")


class UnitOut(BaseModel):
    id: str
    abo: str
    rh: str
    component: str
    irradiated: bool
    expires_at: str
    status: str
    shelf: str
    volume_ml: int


class UnitPage(BaseModel):
    units: list[UnitOut]
    total: int
    limit: int
    offset: int


class WardOut(BaseModel):
    id: str
    name: str
    floor: int
    specialty: str
    crossmatch_count: int = 0
    compatible_rate: float | None = None


class WardPage(BaseModel):
    wards: list[WardOut]
    total: int


class CrossmatchOut(BaseModel):
    id: str
    unit_id: str
    ward_id: str
    result: str
    recorded_at: str


class CrossmatchPage(BaseModel):
    crossmatches: list[CrossmatchOut]
    total: int
    limit: int
    offset: int


class HealthOut(BaseModel):
    status: str
    units: int
    wards: int


class ServiceProbe(BaseModel):
    mode: str
    connected: bool
    detail: dict = Field(default_factory=dict)


class ReadinessOut(BaseModel):
    status: str
    service: str
    version: str
    clock: dict
    database: ServiceProbe
    cache: ServiceProbe
