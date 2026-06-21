"""Pydantic models defining the API's request/response shapes."""
from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict


class VariantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    chromosome: str
    position: int
    ref_allele: str
    alt_allele: str
    quality: Optional[float]
    rsid: Optional[str]
    variant_type: str
    gene: Optional[str]
    clinical_significance: Optional[str]
    dataset: str
    created_at: Optional[datetime]


class PaginatedVariants(BaseModel):
    total: int          # total rows matching the filter (ignoring pagination)
    limit: int
    offset: int
    items: List[VariantOut]


class UploadResponse(BaseModel):
    dataset: str
    variants_ingested: int
    variants_annotated: int
    annotation_enabled: bool


class StatsResponse(BaseModel):
    total_variants: int
    by_variant_type: Dict[str, int]
    by_chromosome: Dict[str, int]
    annotated_variants: int
    distinct_genes: int
    datasets: List[str]
