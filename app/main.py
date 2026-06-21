"""FastAPI application entry point."""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .database import Base, engine
from .routers import variants


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables on startup. For a portfolio project this is simpler than
    # wiring up Alembic; in production you'd manage schema with migrations.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Variant Annotation API",
    description=(
        "Ingest genetic variants (VCF), enrich them against MyVariant.info, "
        "and serve filtered, paginated queries over a PostgreSQL store."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(variants.router)


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok"}
