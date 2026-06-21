"""Database model for a single genetic variant.

One row = one (chromosome, position, ref, alt) call from a VCF file. Multiallelic
sites (ALT="A,T") are split into one row per alternate allele on ingest.
"""
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, Index, Integer, String

from .database import Base


class Variant(Base):
    __tablename__ = "variants"

    id = Column(Integer, primary_key=True)

    # Core VCF columns.
    chromosome = Column(String, nullable=False)
    position = Column(Integer, nullable=False)  # 1-based, per the VCF spec
    ref_allele = Column(String, nullable=False)
    alt_allele = Column(String, nullable=False)
    quality = Column(Float, nullable=True)  # VCF QUAL ('.' becomes NULL)
    rsid = Column(String, nullable=True)    # dbSNP id from the VCF ID column

    # Derived + enriched fields.
    variant_type = Column(String, nullable=False)            # SNP / INS / DEL / MNP / SV
    gene = Column(String, nullable=True, index=True)         # from MyVariant.info
    clinical_significance = Column(String, nullable=True, index=True)

    # Bookkeeping: groups variants by the upload they came from.
    dataset = Column(String, nullable=False, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        # Composite index: nearly every genomic query filters by chromosome and
        # then a position range, so (chromosome, position) is the natural B-tree
        # ordering. A single-column index on position alone would be useless
        # because positions repeat across all 23+ chromosomes.
        Index("ix_variants_chrom_pos", "chromosome", "position"),
    )
