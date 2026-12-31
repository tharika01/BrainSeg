from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="BrainSeg")


class Health(BaseModel):
    """Whether the API is up."""

    status: str


@app.get("/api/health")
def health() -> Health:
    """Report that the API is running."""
    return Health(status="ok")
