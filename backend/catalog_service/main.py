from contextlib import asynccontextmanager
from fastapi import FastAPI
from sqlalchemy import text
from catalog_service.database import engine, Base
from catalog_service.api.router import router as catalog_router

from  catalog_service import models


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
    from catalog_service.service.embedding import embedding_service
    yield

app = FastAPI(
    title="Catalog Service",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(catalog_router)