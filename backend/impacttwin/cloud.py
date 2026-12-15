"""Cloud demo gateway: public read-only reference data and bounded stateless tools.

Saved projects, experiment history, training and lab mutations remain disabled
until visitor authentication and ownership are implemented. No research data is
loaded by this gateway. PostgreSQL is initialized by the original app lifespan.
"""
import asyncio
from contextlib import asynccontextmanager
import os
from pathlib import Path
from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from .main import app
from .db import engine

original_lifespan = app.router.lifespan_context

@asynccontextmanager
async def cloud_lifespan(application):
    async with original_lifespan(application):
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        yield

app.router.lifespan_context = cloud_lifespan
allowed_get = {
    "/api/health", "/api/topology", "/api/lab/status", "/api/lab/trials",
    "/api/lab/cost-trials", "/api/planner/network", "/api/models/status",
    "/api/studio/projects/examples",
}
allowed_post = {
    "/api/network/compare", "/api/planner/review",
    "/api/studio/projects/tools/address", "/api/studio/projects/tools/packet-twin",
    "/api/studio/projects/tools/paired-frr-bundle",
    "/api/studio/projects/tools/paired-frr-receipt",
}
# Single free-tier worker; reject excess concurrent computational requests.
slots = asyncio.Semaphore(1)

@app.middleware("http")
async def cloud_boundary(request: Request, call_next):
    path, method = request.url.path, request.method
    origin = request.headers.get("origin")
    allowed_origins = set(os.environ.get("CORS_ORIGINS", "").split(","))
    headers = {"Access-Control-Allow-Origin": origin, "Vary": "Origin"} if origin in allowed_origins else {}
    def deny(status, message):
        return JSONResponse({"detail": message}, status_code=status, headers=headers)
    if method == "OPTIONS":
        return await call_next(request)
    if path == "/api/cloud/status" and method == "GET":
        return JSONResponse({"mode":"public_stateless_demo","database":"connected_at_startup","models":"unavailable","catalog":"unavailable","project_storage":"disabled_pending_authentication","lab":"local_only"},headers=headers)
    if method == "GET" and path in ("/api/studio/projects", "/api/dataset-explorer/runs"):
        return JSONResponse([], headers=headers)
    if method == "GET" and path == "/api/dataset-explorer/scenarios":
        return JSONResponse({"items":[],"total":0},headers=headers)
    if method == "GET" and path in allowed_get:
        return await call_next(request)
    if method == "POST" and ("forecast" in path or "/predictions" in path):
        return deny(503, "Trained model assets have not been deployed. No prediction was generated.")
    if method == "POST" and path in allowed_post:
        # Enforce the actual streamed request size, not just Content-Length.
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 1_000_000:
                return deny(413, "Demo request exceeds 1 MB.")
        request._body = bytes(body)
        if slots.locked():
            return deny(429, "Demo busy; retry after the current operation finishes.")
        async with slots:
            return await call_next(request)
    return deny(403, "Unavailable in the public demo until authenticated storage and approved assets are configured.")
