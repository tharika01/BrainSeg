"""The API. It answers the website and never runs a model."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel

from brainseg.api.analyses.routes import router as analyses
from brainseg.api.cases.routes import router as cases
from brainseg.api.errors import use_our_errors
from brainseg.api.scans.cleanup import clean_up_daily
from brainseg.api.scans.routes import router as scans
from brainseg.api.scans.sample_routes import router as sample


@asynccontextmanager
async def _while_running(_: FastAPI) -> AsyncIterator[None]:
    """Clean up when the API starts, then once a day."""
    cleaning = asyncio.create_task(clean_up_daily())
    yield
    cleaning.cancel()


app = FastAPI(title="BrainSeg", lifespan=_while_running)
use_our_errors(app)
app.include_router(cases)
app.include_router(scans)
app.include_router(sample)
app.include_router(analyses)


class Health(BaseModel):
    """Whether the API is up."""

    status: str


@app.get("/api/health")
def health() -> Health:
    """Report that the API is running."""
    return Health(status="ok")
