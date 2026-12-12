from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import router

app = FastAPI(
    title="IEEE 118-Bus Power System API",
    version="0.1.0",
    description=(
        "AC power-flow, single-branch N-1 contingency and resilience screening "
        "for the published IEEE 118-bus benchmark case."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
)

origins = [
    value.strip()
    for value in os.getenv(
        "CORS_ORIGINS",
        "https://beloved12-ai.github.io,http://localhost:8000,http://127.0.0.1:8000",
    ).split(",")
    if value.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

@app.get("/", tags=["health"])
def root():
    return {
        "application": "IEEE 118-Bus Power System API",
        "status": "online",
        "docs": "/docs",
        "api_version": "v1",
    }

@app.get("/health", tags=["health"])
def health():
    return {"status": "healthy"}

app.include_router(router)
