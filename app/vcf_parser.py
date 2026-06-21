"""A small, dependency-free VCF parser.

VCF (Variant Call Format) is a tab-separated text format. Lines starting with
'##' are metadata, the single '#CHROM...' line is the column header, and every
other line is a variant call with at least these 8 columns:

    CHROM  POS  ID  REF  ALT  QUAL  FILTER  INFO

We only need the first six. This parser is intentionally readable rather than
maximally fast — for a portfolio project being able to explain every line beats
pulling in a compiled library (cyvcf2/pysam) you can't walk through.
"""
from dataclasses import dataclass
from typing import Iterable, Iterator, Optional


@dataclass
class ParsedVariant:
    chromosome: str
    position: int
    rsid: Optional[str]
    ref_allele: str
    alt_allele: str
    quality: Optional[float]
    variant_type: str


class VCFParseError(ValueError):
    """Raised on a malformed VCF data line."""


def classify(ref: str, alt: str) -> str:
    """Classify a variant by comparing reference and alternate allele lengths."""
    if alt.startswith("<") or "[" in alt or "]" in alt:
        return "SV"  # symbolic / structural variant, e.g. <DEL>, breakends
    if len(ref) == 1 and len(alt) == 1:
        return "SNP"  # single-nucleotide polymorphism
    if len(ref) < len(alt):
        return "INS"  # insertion
    if len(ref) > len(alt):
        return "DEL"  # deletion
    return "MNP"  # multi-nucleotide polymorphism (equal length, >1 base)


def parse_vcf(lines: Iterable[str]) -> Iterator[ParsedVariant]:
    """Yield one ParsedVariant per (alt allele) call in a VCF stream.

    Multiallelic sites (ALT = "A,T") are split into separate records so each row
    in the database is biallelic — this keeps querying and annotation simple.
    """
    for lineno, raw in enumerate(lines, start=1):
        line = raw.rstrip("\n")
        if not line or line.startswith("#"):
            continue  # skip blanks, metadata, and the header line

        fields = line.split("\t")
        if len(fields) < 8:
            raise VCFParseError(
                f"line {lineno}: expected at least 8 tab-separated columns, "
                f"got {len(fields)}"
            )

        chrom, pos, vid, ref, alt, qual = fields[:6]

        try:
            position = int(pos)
        except ValueError:
            raise VCFParseError(f"line {lineno}: POS '{pos}' is not an integer")

        if qual in (".", ""):
            quality = None
        else:
            try:
                quality = float(qual)
            except ValueError:
                raise VCFParseError(f"line {lineno}: QUAL '{qual}' is not a number")

        rsid = None if vid in (".", "") else vid

        for single_alt in alt.split(","):
            single_alt = single_alt.strip()
            if not single_alt or single_alt == ".":
                continue  # '.' means "no alternate allele" — nothing to store
            yield ParsedVariant(
                chromosome=chrom,
                position=position,
                rsid=rsid,
                ref_allele=ref.upper(),
                alt_allele=single_alt.upper(),
                quality=quality,
                variant_type=classify(ref, single_alt),
            )
