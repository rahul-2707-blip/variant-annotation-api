# Variant Annotation API

A backend service that ingests genetic variant data (VCF files), annotates each
variant with biological meaning, stores it in PostgreSQL, and serves it through a
queryable REST API.

**Pipeline:** `upload VCF → parse → classify → annotate (MyVariant.info) → store → query`

## Why these design choices

- **Pure-Python VCF parser** (`app/vcf_parser.py`) — small enough to read top to
  bottom and explain in an interview, no compiled `htslib`/`cyvcf2` dependency.
- **Composite index on `(chromosome, position)`** (`app/models.py`) — genomic
  queries filter by chromosome and then a position range, so that's the natural
  B-tree ordering. An index on `position` alone is useless because positions
  repeat across every chromosome.
- **Batched annotation** (`app/annotation.py`) — variants are sent to
  MyVariant.info in batches (one request per N) instead of one request each, to
  stay under the public rate limit. Network failures degrade gracefully: ingest
  still succeeds, variants are just stored unannotated.
- **SQLite for dev, Postgres for real** — `DATABASE_URL` is the only switch. The
  app runs with zero setup locally; `docker-compose` flips it to Postgres.

## Run it

### Option A — local, zero setup (SQLite)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs for interactive Swagger UI.

### Option B — Docker Compose (app + Postgres)

```bash
docker compose up --build
```

API on http://localhost:8000, Postgres on `localhost:5432`.

## Try the pipeline

```bash
# Ingest the bundled sample (annotation off for a fast offline run)
curl -F "file=@tests/fixtures/sample.vcf" \
  "http://localhost:8000/variants/upload?dataset=demo&annotate=false"

# Ingest WITH live annotation against MyVariant.info
curl -F "file=@tests/fixtures/sample.vcf" \
  "http://localhost:8000/variants/upload?dataset=demo_annotated"

# Query: SNPs on chr1 between two positions
curl "http://localhost:8000/variants?chromosome=chr1&start=1&end=200000"

# Filter by gene / clinical significance / type
curl "http://localhost:8000/variants?gene=MTHFR"
curl "http://localhost:8000/variants?variant_type=DEL"

# Dataset summary
curl "http://localhost:8000/variants/stats"
```

## Endpoints

| Method | Path                  | Purpose                                            |
|--------|-----------------------|----------------------------------------------------|
| POST   | `/variants/upload`    | Upload a VCF; parse, optionally annotate, store     |
| GET    | `/variants`           | Filter + paginate (chromosome, region, gene, type…) |
| GET    | `/variants/{id}`      | Fetch one variant                                   |
| GET    | `/variants/stats`     | Counts by type/chromosome, annotated count, genes   |
| GET    | `/health`             | Liveness check                                      |

## Tests

```bash
pip install -r requirements.txt
pytest
```

Tests use a throwaway SQLite database and disable network annotation, so they
run fully offline and independently.

## Where to get more VCF data

- **1000 Genomes Project** — https://www.internationalgenome.org/data
- **ClinVar VCF** — https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_GRCh37/
- Or `bcftools view -h` any `.vcf` you already have.

> Annotation coverage note: only SNPs are sent to MyVariant.info (genomic HGVS
> for arbitrary indels is unreliable), and lookups use the **hg19/GRCh37**
> assembly by default — set `MYVARIANT_ASSEMBLY=hg38` if your VCF is GRCh38.
