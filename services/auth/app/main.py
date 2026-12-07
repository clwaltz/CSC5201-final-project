import os

from fastapi import FastAPI

SERVICE_NAME = os.environ.get("SERVICE_NAME", "auth")

app = FastAPI(title="Auth Service")


@app.get("/health")
def health():
    return {"status": "ok", "service": SERVICE_NAME}
