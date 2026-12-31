from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="BrainSeg")


class Health(BaseModel):
    status: str


@app.get("/api/health")
def health() -> Health:
    return Health(status="ok")
