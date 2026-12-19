from contextlib import asynccontextmanager
from pathlib import Path
import asyncio
import logging
import time
from collections import OrderedDict
from typing import Literal
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from .config import Settings
from .store import Store
from .probe import probe, synthetic

WEB = Path(__file__).resolve().parents[1] / "web" / "dist"
log = logging.getLogger("nero-sentinel")

def create_app(settings: Settings | None = None):
    config = settings or Settings.from_env()

    async def loop(store):
        last_prune = 0.0
        while True:
            start = time.monotonic()
            try:
                for target in config.targets:
                    at = int(time.time())
                    latest = await asyncio.to_thread(store.last_timestamp, target.id)
                    if latest is not None and at - latest < config.interval:
                        continue
                    result = synthetic(target, at // config.interval) if config.mode == "demo" else await asyncio.to_thread(probe, target)
                    # Persist actual completion time; no network action is initiated by public routes.
                    await asyncio.to_thread(store.record, target.id, int(time.time()), result)
                if time.monotonic() - last_prune >= 3600 or last_prune == 0:
                    await asyncio.to_thread(store.prune, int(time.time()))
                    last_prune = time.monotonic()
            except Exception:
                log.exception("Scheduled check failed")
            await asyncio.sleep(max(1, min(30, config.interval // 10) - (time.monotonic() - start)))

    @asynccontextmanager
    async def lifespan(app):
        app.state.cache = {}
        app.state.snapshot_lock = asyncio.Lock()
        app.state.rate = OrderedDict()
        store = Store(config.db_path)
        app.state.store = store
        if config.mode == "demo":
            await asyncio.to_thread(store.seed_demo, config.targets, int(time.time()), config.interval)
        task = asyncio.create_task(loop(store)) if config.scheduler else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
            store.engine.dispose()

    app = FastAPI(title="NERO Sentinel", version="1.0.0", lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/v1/health")
    def health():
        # Does not initiate a remote probe.
        return {"status": "ok", "mode": config.mode, "version":"1.0.0"}

    @app.get("/api/v1/overview")
    async def overview(request: Request, hours: Literal["24","168"] = "24"):
        # Bounded, process-local read limiter; does not trust forwarding headers.
        now = time.monotonic()
        key = request.client.host if request.client else "unknown"
        rate = app.state.rate
        window, count = rate.get(key, (now, 0))
        if now - window >= 60:
            window, count = now, 0
        if count >= 60:
            return JSONResponse({"detail": "Demasiadas consultas. Intenta en un minuto."}, status_code=429,
                                headers={"Retry-After":"60"})
        rate[key] = (window, count + 1)
        rate.move_to_end(key)
        if len(rate) > 2048:
            rate.popitem(last=False)
        async with app.state.snapshot_lock:
            cached = app.state.cache.get(hours)
            if cached and time.monotonic() - cached[0] < 10:
                return cached[1]
            snapshot = await asyncio.to_thread(app.state.store.snapshot, config.targets, int(time.time()), int(hours), config.interval, config.mode)
            app.state.cache[hours] = (time.monotonic(), snapshot)
            return snapshot

    if (WEB / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/nero-signature-mark.svg")
    def logo():
        return FileResponse(WEB / "nero-signature-mark.svg" if (WEB / "nero-signature-mark.svg").is_file()
                            else WEB.parent / "public" / "nero-signature-mark.svg", media_type="image/svg+xml")

    @app.get("/nero-original.webp", include_in_schema=False)
    def compact_logo():
        return FileResponse(WEB / "nero-original.webp" if (WEB / "nero-original.webp").is_file()
                            else WEB.parent / "public" / "nero-original.webp", media_type="image/webp")

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon():
        return FileResponse(WEB / "favicon.ico" if (WEB / "favicon.ico").is_file()
                            else WEB.parent / "public" / "favicon.ico", media_type="image/x-icon")

    @app.get("/", include_in_schema=False)
    def root():
        if (WEB / "index.html").is_file():
            return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})
        return JSONResponse({"detail": "Frontend no compilado. Ejecuta npm run build en web/."}, status_code=503)

    return app

app = create_app()
