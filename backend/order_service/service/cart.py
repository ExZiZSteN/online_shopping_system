import os
import uuid
import httpx
from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from order_service.models.cart_item import CartItem
from order_service.schemas.cart import CartItemAdd, CartItemOut, CartItemUpdate, CartSummaryOut

CATALOG_SERVICE_URL = os.getenv("CATALOG_SERVICE_URL")


class CartService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _fetch_product_from_catalog(self, product_id: uuid.UUID):
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(f"{CATALOG_SERVICE_URL}/products/{product_id}")
            except httpx.HTTPError:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Сервис каталога временно недоступен",
                )

            if response.status_code != 200:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Товар не найден",
                )

            return response.json()

    async def add_to_cart(self, user_id: uuid.UUID, data: CartItemAdd) -> CartItem:
        product_data = await self._fetch_product_from_catalog(data.product_id)

        stmt = select(CartItem).where(
            CartItem.user_id == user_id,
            CartItem.product_id == data.product_id,
        )

        result = await self.db.execute(stmt)
        existing_item = result.scalar_one_or_none()

        new_quantity = (existing_item.quantity + data.quantity) if existing_item else data.quantity
        if product_data["stock_quantity"] < new_quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Недостаточно товара на складе. Доступно: {product_data['stock_quantity']}",
            )

        if existing_item:
            existing_item.quantity = new_quantity
            existing_item.price = product_data["price"]
            await self.db.commit()
            await self.db.refresh(existing_item)
            return existing_item

        cart_item = CartItem(
            user_id=user_id,
            product_id=data.product_id,
            price=product_data["price"],
            quantity=data.quantity,
        )
        self.db.add(cart_item)
        await self.db.commit()
        await self.db.refresh(cart_item)
        return cart_item


    async def get_user_cart(self, user_id: uuid.UUID) -> CartSummaryOut:
        res = await self.db.execute(select(CartItem).where(CartItem.user_id == user_id))
        items = list(res.scalars().all())
        total_items = sum(item.quantity for item in items)
        total_price = sum(item.price * item.quantity for item in items)

        return CartSummaryOut(
            items=[CartItemOut.model_validate(i) for i in items],
            total_items=total_items,
            total_price=total_price,
        )


    async def update_quantity(self, user_id: uuid.UUID, item_id: uuid.UUID, data: CartItemUpdate) -> CartItem:
        res = await self.db.execute(
            select(CartItem).where(CartItem.id == item_id, CartItem.user_id == user_id)
        )
        item = res.scalar_one_or_none()
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Товар в корзине не найден",
            )

        product_data = await self._fetch_product_from_catalog(item.product_id)
        if product_data["stock_quantity"] < data.quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Недостаточно товара на складе",
            )

        item.quantity = data.quantity
        item.price = product_data["price"]
        await self.db.commit()
        await self.db.refresh(item)
        return item

    async def remove_item(self, user_id: uuid.UUID, item_id: uuid.UUID):
        res = await self.db.execute(
            delete(CartItem).where(CartItem.id == item_id, CartItem.user_id == user_id)
        )
        if res.rowcount == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Позиция в корзине не найдена",
            )
        await self.db.commit()