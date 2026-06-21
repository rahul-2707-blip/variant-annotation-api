"""Unit tests for the pure-Python VCF parser."""
import pytest

from app.vcf_parser import VCFParseError, classify, parse_vcf


def test_classify_covers_each_variant_type():
    assert classify("A", "G") == "SNP"
    assert classify("A", "AT") == "INS"
    assert classify("ATCT", "A") == "DEL"
    assert classify("GG", "AT") == "MNP"
    assert classify("A", "<DEL>") == "SV"


def test_parses_sample_and_splits_multiallelic(sample_vcf_bytes):
    variants = list(parse_vcf(sample_vcf_bytes.decode().splitlines()))
    # 9 data lines, two of which are multiallelic (2 alts each) -> 11 records.
    assert len(variants) == 11
    types = [v.variant_type for v in variants]
    assert types.count("SNP") == 8
    assert types.count("INS") == 1
    assert types.count("DEL") == 1
    assert types.count("MNP") == 1


def test_missing_qual_becomes_none():
    line = "chr1\t100\t.\tA\tG\t.\tPASS\tDP=1"
    (v,) = list(parse_vcf([line]))
    assert v.quality is None
    assert v.rsid is None
    assert v.position == 100


def test_rsid_preserved():
    line = "chr1\t100\trs123\tA\tG\t50\tPASS\t."
    (v,) = list(parse_vcf([line]))
    assert v.rsid == "rs123"


def test_too_few_columns_raises():
    with pytest.raises(VCFParseError):
        list(parse_vcf(["chr1\t100\t.\tA"]))


def test_non_integer_position_raises():
    with pytest.raises(VCFParseError):
        list(parse_vcf(["chr1\tNOTANUMBER\t.\tA\tG\t50\tPASS\t."]))


def test_metadata_and_header_lines_skipped():
    lines = [
        "##fileformat=VCFv4.2",
        "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO",
        "",
        "chr1\t100\t.\tA\tG\t50\tPASS\t.",
    ]
    assert len(list(parse_vcf(lines))) == 1
