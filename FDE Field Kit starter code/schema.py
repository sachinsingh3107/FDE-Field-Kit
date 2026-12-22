"""Order schema for Hartwell Distribution (FDE series, Episode 14)."""
from typing import List, Literal
from pydantic import BaseModel, Field

Unit = Literal["single", "dozen", "case", "strip"]


class OrderLine(BaseModel):
    sku: str = Field(description="SKU from the catalogue, e.g. BIS-DIG-50P")
    qty: int = Field(description="Quantity as written by the shopkeeper")
    unit: Unit = Field(description="single, dozen, case or strip (a strip of sachets)")


class Order(BaseModel):
    message_id: str = ""
    retailer: str = ""
    lines: List[OrderLine] = []
    notes: str = ""
    needs_review: bool = False
    review_reason: str = ""
    confidence: float = Field(0.0, ge=0, le=1)
