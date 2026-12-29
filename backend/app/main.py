import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.db import engine
from app.routers import health, public, staff, ws
from app.seed import init_db
from app.services import clock
from app.services.errors import Conflict, NotFound
from app.websocket.manager import manager

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("queuelive")


async def _broadcast_at_midnight() -> None:
    while True:
        await asyncio.sleep(clock.seconds_until_next_day() + 1)
        await manager.broadcast_all()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    if "change-me" in settings.jwt_secret or "change-me" in settings.staff_password:
        logger.warning("STAFF_PASSWORD or JWT_SECRET is still the example value. Change it before real use.")
    await init_db(engine)
    midnight = asyncio.create_task(_broadcast_at_midnight())
    yield
    midnight.cancel()
    await engine.dispose()


app = FastAPI(title="QueueLive", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)


@app.exception_handler(NotFound)
async def _not_found(_: Request, exc: NotFound) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, 404)


@app.exception_handler(Conflict)
async def _conflict(_: Request, exc: Conflict) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, 409)


for r in (health.router, public.router, staff.auth_router, staff.router, ws.router):
    app.include_router(r)
