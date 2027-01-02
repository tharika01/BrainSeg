"""The API. It answers the website and never runs a model."""

from fastapi import FastAPI
from pydantic import BaseModel

from brainseg.errors import use_our_errors

app = FastAPI(title="BrainSeg")
use_our_errors(app)


class Health(BaseModel):
    """Whether the API is up."""

    status: str


@app.get("/api/health")
def health() -> Health:
    """Report that the API is running."""
    return Health(status="ok")
