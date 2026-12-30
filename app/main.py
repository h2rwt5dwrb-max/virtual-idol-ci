import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api import admin, auth, chat, idols, memories, schedules
from app.core.database import PROJECT_DIR, initialize_database

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    (PROJECT_DIR / "photos").mkdir(exist_ok=True)
    yield


app = FastAPI(lifespan=lifespan)
app.include_router(idols.router)
app.include_router(schedules.router)
app.include_router(auth.router)
app.include_router(memories.router)
app.include_router(admin.router)
app.include_router(chat.router)
app.mount("/profiles", StaticFiles(directory=PROJECT_DIR / "data/profiles"), name="profiles")
app.mount("/photos", StaticFiles(directory=PROJECT_DIR / "photos", check_dir=False), name="photos")
