from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator, model_validator
from app.product_types import accessory_type, product_category

Category = Literal[
    "laptop", "smartphone", "tablet", "headphones", "power_bank", "accessory", "electronics"
]


class Specs(BaseModel):
    evidence: str | None = None
    summary: str | None = Field(None, max_length=240)
    processor: str | None = None
    gpu: str | None = None
    ram_gb: int | None = Field(None, ge=1, le=2048)
    memory_layout: str | None = None
    storage_gb: int | None = Field(None, ge=1, le=65536)
    storage_type: str | None = None
    display_inches: float | None = Field(None, gt=0, le=100)
    resolution: str | None = None
    refresh_hz: int | None = Field(None, gt=0, le=1000)
    battery_mah: int | None = Field(None, gt=0)
    camera_mp: float | None = Field(None, gt=0)
    connection: str | None = None
    anc: bool | None = None
    battery_hours: float | None = Field(None, gt=0)
    capacity_mah: int | None = Field(None, gt=0)
    output_watts: float | None = Field(None, gt=0)
    ports: int | None = Field(None, gt=0)
    accessory_type: str | None = None
    compatible_with: str | None = None
    color: str | None = None
    region: str | None = None


class ParsedListing(BaseModel):
    source_variant: str | None = Field(None, max_length=160)
    title: str = Field(min_length=1, max_length=400)
    brand: str = Field(min_length=1, max_length=80)
    family: str | None = None
    model_number: str | None = None
    category: Category
    condition: Literal["new", "used", "refurbished", "unknown"] = "unknown"
    specs: Specs
    source_url: HttpUrl
    image_url: HttpUrl | None = None
    price: float | None = Field(None, gt=0, allow_inf_nan=False)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    availability: Literal["in_stock", "out_of_stock", "unknown"] = "unknown"
    warranty: str | None = None
    checked_at: datetime
    provenance: Literal["retailer_fetch", "web_snapshot"] = "retailer_fetch"

    @model_validator(mode="after")
    def classify_sold_item(self):
        inferred = product_category(self.title)
        if inferred:
            self.category = inferred
        kind = accessory_type(self.title)
        if kind:
            self.specs.accessory_type = kind
            self.family = None
        return self

    @field_validator("checked_at")
    @classmethod
    def aware_time(cls, value):
        if value.tzinfo is None:
            raise ValueError("Retrieval timestamp must include a timezone")
        return value


class InterpretRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)


class LiveSearchRequest(BaseModel):
    model_config = {"extra": "forbid"}
    query: str = Field(min_length=2, max_length=150)

    @field_validator("query")
    @classmethod
    def valid_query(cls, value):
        value = " ".join(value.split())
        if len(value) < 2 or not any(c.isalnum() for c in value):
            raise ValueError("Enter a product name or specification")
        return value


class JobRequest(BaseModel):
    source: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9_-]+$")


class OfferOut(BaseModel):
    id: str
    retailer: str
    source_url: str
    image_url: str | None
    price: float | None
    currency: str
    availability: str
    warranty: str | None
    quality: str
    checked_at: datetime
    freshness: str
    is_demo: bool
    product_id: str | None = None
    configuration_title: str | None = None
    source_specs: dict = Field(default_factory=dict)
    configuration_match: str = "source_identity"
    source_note: str | None = None


class ProductOut(BaseModel):
    id: str
    title: str
    brand: str
    family: str | None
    model_number: str | None
    category: Category
    condition: str
    is_demo: bool
    specs: Specs
    offers: list[OfferOut]
    lowest_price: float | None
    lowest_listed_price: float | None = None
    source_product_ids: list[str] = Field(default_factory=list)
    comparison_basis: str = "source_identity"
    comparison_notes: list[str] = Field(default_factory=list)
    match: str | None = None
    match_notes: list[str] = []


class RecommendationOut(BaseModel):
    product: ProductOut
    score: int
    reasons: list[str]
    differences: list[str]


class SearchOut(BaseModel):
    query: str
    model_query: str | None = None
    interpreted: dict
    results: list[ProductOut]
    alternatives: list[RecommendationOut]
    total: int
    page: int
    page_size: int
    data_mode: str
    warnings: list[str]
    recommendation_reference: dict[str, str] | None = None


class JobOut(BaseModel):
    model_config = {"from_attributes": True}
    id: str
    source: str
    status: str
    started_at: datetime
    finished_at: datetime | None
    imported: int
    errors: list[str]
