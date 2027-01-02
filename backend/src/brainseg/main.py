"""The API. It answers the website and never runs a model."""

from fastapi import FastAPI
from pydantic import BaseModel

from brainseg.cases.routes import router as cases
from brainseg.cases.scan_routes import router as scans
from brainseg.errors import use_our_errors

app = FastAPI(title="BrainSeg")
use_our_errors(app)
app.include_router(cases)
app.include_router(scans)


class Health(BaseModel):
    """Whether the API is up."""

    status: str


@app.get("/api/health")
def health() -> Health:
    """Report that the API is running."""
    return Health(status="ok")
