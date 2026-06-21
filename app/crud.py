"""Database read/write helpers — the data-access layer.

Keeping query construction here (rather than in the route handlers) makes the
filtering/pagination logic testable in isolation and keeps the endpoints thin.
"""
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Variant
from .vcf_parser import ParsedVariant


def bulk_insert_variants(
    db: Session,
    variants: List[ParsedVariant],
    dataset: str,
    annotations: dict,
    to_hgvs,
) -> int:
    """Insert parsed variants, attaching annotation where we have it."""
    rows = []
    for v in variants:
        ann = annotations.get(to_hgvs(v) or "", {})
        rows.append(
            Variant(
                chromosome=v.chromosome,
                position=v.position,
                ref_allele=v.ref_allele,
                alt_allele=v.alt_allele,
                quality=v.quality,
                rsid=v.rsid,
                variant_type=v.variant_type,
                gene=ann.get("gene"),
                clinical_significance=ann.get("clinical_significance"),
                dataset=dataset,
            )
        )
    db.add_all(rows)
    db.commit()
    return len(rows)


def query_variants(
    db: Session,
    *,
    chromosome: Optional[str] = None,
    start: Optional[int] = None,
    end: Optional[int] = None,
    gene: Optional[str] = None,
    clinical_significance: Optional[str] = None,
    variant_type: Optional[str] = None,
    dataset: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
):
    """Return (total_count, page_of_rows) for the given filters."""
    stmt = select(Variant)

    if chromosome is not None:
        stmt = stmt.where(Variant.chromosome == chromosome)
    if start is not None:
        stmt = stmt.where(Variant.position >= start)
    if end is not None:
        stmt = stmt.where(Variant.position <= end)
    if gene is not None:
        stmt = stmt.where(Variant.gene.ilike(gene))
    if clinical_significance is not None:
        stmt = stmt.where(Variant.clinical_significance.ilike(clinical_significance))
    if variant_type is not None:
        stmt = stmt.where(Variant.variant_type == variant_type.upper())
    if dataset is not None:
        stmt = stmt.where(Variant.dataset == dataset)

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))

    page_stmt = (
        stmt.order_by(Variant.chromosome, Variant.position, Variant.id)
        .limit(limit)
        .offset(offset)
    )
    rows = db.scalars(page_stmt).all()
    return total, rows


def get_variant(db: Session, variant_id: int) -> Optional[Variant]:
    return db.get(Variant, variant_id)


def compute_stats(db: Session) -> dict:
    """Aggregate summary statistics over the whole store."""
    total = db.scalar(select(func.count()).select_from(Variant)) or 0

    by_type = dict(
        db.execute(
            select(Variant.variant_type, func.count()).group_by(Variant.variant_type)
        ).all()
    )
    by_chrom = dict(
        db.execute(
            select(Variant.chromosome, func.count()).group_by(Variant.chromosome)
        ).all()
    )
    annotated = (
        db.scalar(
            select(func.count()).select_from(Variant).where(Variant.gene.isnot(None))
        )
        or 0
    )
    distinct_genes = (
        db.scalar(select(func.count(func.distinct(Variant.gene)))) or 0
    )
    datasets = list(
        db.scalars(select(Variant.dataset).distinct().order_by(Variant.dataset)).all()
    )

    return {
        "total_variants": total,
        "by_variant_type": by_type,
        "by_chromosome": by_chrom,
        "annotated_variants": annotated,
        "distinct_genes": distinct_genes,
        "datasets": datasets,
    }
