"""Integration tests for the HTTP endpoints (annotation disabled in tests)."""


def _upload(client, sample_vcf_bytes, **params):
    return client.post(
        "/variants/upload",
        files={"file": ("sample.vcf", sample_vcf_bytes, "text/plain")},
        params=params,
    )


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_upload_ingests_all_variants(client, sample_vcf_bytes):
    resp = _upload(client, sample_vcf_bytes, dataset="demo", annotate=False)
    assert resp.status_code == 201
    body = resp.json()
    assert body["variants_ingested"] == 11
    assert body["dataset"] == "demo"
    assert body["annotation_enabled"] is False


def test_upload_rejects_malformed_vcf(client):
    resp = client.post(
        "/variants/upload",
        files={"file": ("bad.vcf", b"chr1\t100\t.\tA\n", "text/plain")},
        params={"annotate": False},
    )
    assert resp.status_code == 422


def test_filter_by_chromosome_and_region(client, sample_vcf_bytes):
    _upload(client, sample_vcf_bytes, annotate=False)
    resp = client.get("/variants", params={"chromosome": "chr1", "start": 1, "end": 200000})
    body = resp.json()
    # chr1 has a variant at 11856378 (out of range) and one at 100000 (in range).
    assert body["total"] == 1
    assert body["items"][0]["position"] == 100000


def test_filter_by_variant_type(client, sample_vcf_bytes):
    _upload(client, sample_vcf_bytes, annotate=False)
    resp = client.get("/variants", params={"variant_type": "DEL"})
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["variant_type"] == "DEL"


def test_pagination(client, sample_vcf_bytes):
    _upload(client, sample_vcf_bytes, annotate=False)
    page1 = client.get("/variants", params={"limit": 5, "offset": 0}).json()
    page2 = client.get("/variants", params={"limit": 5, "offset": 5}).json()
    assert page1["total"] == 11
    assert len(page1["items"]) == 5
    assert len(page2["items"]) == 5
    assert page1["items"][0]["id"] != page2["items"][0]["id"]


def test_get_one_and_404(client, sample_vcf_bytes):
    _upload(client, sample_vcf_bytes, annotate=False)
    listed = client.get("/variants", params={"limit": 1}).json()["items"][0]
    got = client.get(f"/variants/{listed['id']}").json()
    assert got["id"] == listed["id"]
    assert client.get("/variants/999999").status_code == 404


def test_stats(client, sample_vcf_bytes):
    _upload(client, sample_vcf_bytes, dataset="demo", annotate=False)
    stats = client.get("/variants/stats").json()
    assert stats["total_variants"] == 11
    assert stats["by_variant_type"]["SNP"] == 8
    assert stats["datasets"] == ["demo"]
