from __future__ import annotations

import asyncio
import contextlib
import logging
import mimetypes

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import config
from .api import r
from .db import SessionLocal
from .exam.service import sweep
from .report.routes import r as report_routes
from .study.routes import r as study_routes

log = logging.getLogger("zainsim")
mimetypes.add_type("application/manifest+json", ".webmanifest")


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    async def loop():
        while True:
            try:
                await asyncio.to_thread(_sweep)
            except Exception:
                log.exception("expiry sweep failed")
            await asyncio.sleep(5)
    task = asyncio.create_task(loop())
    yield
    task.cancel()


def _sweep():
    with SessionLocal() as db:
        sweep(db)


app = FastAPI(title="ZainSim", version=config.VERSION, lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("x-zainsim") != "1":
        return JSONResponse({"detail": "Missing request header."}, 403)
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    else:
        resp.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; connect-src 'self'"
    return resp


app.include_router(r)
app.include_router(report_routes)
app.include_router(study_routes)


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    if path.startswith("api/"):
        return JSONResponse({"detail": "Not found."}, 404)
    f = (config.DIST / path).resolve()
    if path and f.is_file() and f.is_relative_to(config.DIST.resolve()):
        h = {"Cache-Control": "public, max-age=31536000, immutable"} if path.startswith("assets/") else {"Cache-Control": "no-cache"} if path in ("sw.js", "manifest.webmanifest") else {}
        return FileResponse(f, headers=h)
    idx = config.DIST / "index.html"
    if not idx.exists():
        return JSONResponse({"detail": "Frontend is not built. Run Install-ZainSim.command."}, 503)
    return FileResponse(idx, headers={"Cache-Control": "no-cache"})
