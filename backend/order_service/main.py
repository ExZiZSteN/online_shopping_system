from contextlib import asynccontextmanager
from fastapi import FastAPI

from order_service.api.router import router as order_router
from order_service.database import Base, engine

import order_service.models

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(
    title="Order & Cart Service",
    version="1.0.0",
    description="Сервис корзины, оформления заказов и платежных транзакций",
    lifespan=lifespan
)

app.include_router(order_router)