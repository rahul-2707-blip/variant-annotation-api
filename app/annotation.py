"""Enrich variants against the public MyVariant.info REST API.

MyVariant.info indexes millions of variants and returns gene symbols, dbSNP ids,
and ClinVar clinical significance. We identify a variant with an HGVS genomic
string like 'chr1:g.11856378G>A'.

Design notes worth defending in an interview:
- We POST variants in *batches* (one request per N variants) instead of one
  request each. That's the single biggest lever for staying under the public
  rate limit and keeping ingest fast.
- Only SNPs get an HGVS id here. Indel HGVS is fiddly and MyVariant's coverage
  of arbitrary indels is thin, so we annotate what we can and leave the rest
  with NULL gene/significance rather than emit wrong identifiers.
- Network failures degrade gracefully: ingest still succeeds, variants are just
  stored without annotation.
"""
from typing import Dict, Iterable, List, Optional

import httpx

from .config import settings
from .vcf_parser import ParsedVariant


def to_hgvs(v: ParsedVariant) -> Optional[str]:
    """Build a genomic HGVS id for a SNP, or None if we won't annotate it."""
    if v.variant_type != "SNP":
        return None
    chrom = v.chromosome if v.chromosome.startswith("chr") else f"chr{v.chromosome}"
    return f"{chrom}:g.{v.position}{v.ref_allele}>{v.alt_allele}"


def _first(value):
    """MyVariant fields are sometimes a scalar, sometimes a list. Take the first."""
    if isinstance(value, list):
        return value[0] if value else None
    return value


def _extract(hit: dict) -> dict:
    """Pull gene symbol and clinical significance out of a MyVariant hit."""
    gene = None
    clinsig = None

    clinvar = hit.get("clinvar")
    if isinstance(clinvar, dict):
        g = _first(clinvar.get("gene"))
        if isinstance(g, dict):
            gene = g.get("symbol")
        rcv = _first(clinvar.get("rcv"))
        if isinstance(rcv, dict):
            clinsig = rcv.get("clinical_significance")

    # Fall back to CADD's gene name if ClinVar didn't carry a symbol.
    if gene is None:
        cadd = hit.get("cadd")
        if isinstance(cadd, dict):
            cg = _first(cadd.get("gene"))
            if isinstance(cg, dict):
                gene = cg.get("genename")

    return {"gene": gene, "clinical_significance": clinsig}


def _chunks(items: List[str], size: int) -> Iterable[List[str]]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


async def annotate(variants: List[ParsedVariant]) -> Dict[str, dict]:
    """Return a map of HGVS id -> {gene, clinical_significance}.

    Annotation is best-effort: any error returns an empty map so ingest survives.
    """
    if not settings.annotation_enabled:
        return {}

    ids = sorted({hgvs for v in variants if (hgvs := to_hgvs(v))})
    if not ids:
        return {}

    fields = "clinvar.gene.symbol,clinvar.rcv.clinical_significance,cadd.gene.genename"
    results: Dict[str, dict] = {}

    try:
        async with httpx.AsyncClient(timeout=settings.annotation_timeout) as client:
            for batch in _chunks(ids, settings.annotation_batch_size):
                resp = await client.post(
                    f"{settings.myvariant_url}/variant",
                    data={
                        "ids": ",".join(batch),
                        "fields": fields,
                        "assembly": settings.myvariant_assembly,
                    },
                )
                resp.raise_for_status()
                for hit in resp.json():
                    if hit.get("notfound"):
                        continue
                    results[hit["query"]] = _extract(hit)
    except (httpx.HTTPError, ValueError, KeyError):
        # Network down, rate-limited, or unexpected payload — degrade gracefully.
        return results

    return results
