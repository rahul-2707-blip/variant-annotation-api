"""HTTP endpoints: ingest a VCF, query variants, and summarize the dataset."""
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from .. import crud
from ..annotation import annotate, to_hgvs
from ..config import settings
from ..database import get_db
from ..schemas import PaginatedVariants, StatsResponse, UploadResponse, VariantOut
from ..vcf_parser import VCFParseError, parse_vcf

router = APIRouter(prefix="/variants", tags=["variants"])


@router.post("/upload", response_model=UploadResponse, status_code=201)
async def upload_vcf(
    file: UploadFile = File(...),
    dataset: Optional[str] = Query(
        None, description="Name to group these variants under; defaults to the filename."
    ),
    annotate_variants: bool = Query(
        True, alias="annotate", description="Enrich SNPs against MyVariant.info."
    ),
    db: Session = Depends(get_db),
):
    """Parse an uploaded VCF file, optionally annotate it, and store the variants."""
    raw = await file.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(400, "File is not valid UTF-8 text.")

    try:
        variants = list(parse_vcf(text.splitlines()))
    except VCFParseError as exc:
        raise HTTPException(422, f"Malformed VCF: {exc}")

    if not variants:
        raise HTTPException(422, "No variant records found in the uploaded file.")

    annotations = {}
    if annotate_variants and settings.annotation_enabled:
        annotations = await annotate(variants)

    ds = dataset or file.filename or "uploaded"
    count = crud.bulk_insert_variants(db, variants, ds, annotations, to_hgvs)

    return UploadResponse(
        dataset=ds,
        variants_ingested=count,
        variants_annotated=len(annotations),
        annotation_enabled=annotate_variants and settings.annotation_enabled,
    )


@router.get("", response_model=PaginatedVariants)
def list_variants(
    chromosome: Optional[str] = Query(None, description="Exact chromosome, e.g. 'chr1'."),
    start: Optional[int] = Query(None, ge=0, description="Region start (POS >=)."),
    end: Optional[int] = Query(None, ge=0, description="Region end (POS <=)."),
    gene: Optional[str] = Query(None, description="Gene symbol (case-insensitive)."),
    clinical_significance: Optional[str] = Query(None),
    variant_type: Optional[str] = Query(None, description="SNP / INS / DEL / MNP / SV."),
    dataset: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Filtered, paginated list of variants."""
    total, rows = crud.query_variants(
        db,
        chromosome=chromosome,
        start=start,
        end=end,
        gene=gene,
        clinical_significance=clinical_significance,
        variant_type=variant_type,
        dataset=dataset,
        limit=limit,
        offset=offset,
    )
    return PaginatedVariants(
        total=total,
        limit=limit,
        offset=offset,
        items=[VariantOut.model_validate(r) for r in rows],
    )


@router.get("/stats", response_model=StatsResponse)
def stats(db: Session = Depends(get_db)):
    """Summary statistics across every stored variant."""
    return StatsResponse(**crud.compute_stats(db))


@router.get("/{variant_id}", response_model=VariantOut)
def get_one(variant_id: int, db: Session = Depends(get_db)):
    row = crud.get_variant(db, variant_id)
    if row is None:
        raise HTTPException(404, f"Variant {variant_id} not found.")
    return VariantOut.model_validate(row)
