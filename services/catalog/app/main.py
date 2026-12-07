import os

from fastapi import FastAPI

SERVICE_NAME = os.environ.get("SERVICE_NAME", "catalog")

app = FastAPI(title="Catalog Service")


@app.get("/health")
def health():
    return {"status": "ok", "service": SERVICE_NAME}
