import uuid
from typing import List, Optional

from fastapi import HTTPException, status

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from catalog_service.models.category import Category
from catalog_service.models.product import Product
from catalog_service.schemas.category import CategoryCreate
from catalog_service.service.product import ProductService

class CategoryService:
    """Сервис управления категориями и справочниками каталога."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.product_service = ProductService(db=db)

    
    async def get_all_categories(self) -> List[Category]:
        stmt = select(Category).order_by(Category.id)
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def get_category_by_id(self, category_id: int) -> Optional[Category]:
        stmt = select(Category).where(Category.id == category_id)
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def create_category(self, data: CategoryCreate) -> Category:
        normalized_name = data.name.strip()

        stmt = select(Category).where(Category.name.ilike(normalized_name))
        existing = await self.db.execute(stmt)
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Категория с названием '{normalized_name}' уже существует",
            )

        new_category = Category(name=normalized_name)
        self.db.add(new_category)
        await self.db.commit()
        await self.db.refresh(new_category)
        return new_category

    async def delete_category(self, category_id: int) -> None:
        category = await self.get_category_by_id(category_id)

        if not category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Категория не найдена",
            )

        stmt_products = select(Product).where(Product.category_id == category_id)
        res_product= await self.db.execute(stmt_products)
        print(list(res_product.scalars().all()))
        if list(res_product.scalars().all()) != []:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Нельзя удалить категорию, к которой привязаны товары."
            )

        await self.db.delete(category)
        await self.db.commit()


    async def change_product_category(
            self,
            product_id: uuid.UUID,
            new_category_id: int,
            current_user_id: uuid.UUID
    ) -> Product:
        new_category = await self.get_category_by_id(new_category_id)
        if not new_category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Указанная новая категория не найдена",
            )

        product = await self.product_service.get_product_by_id(product_id)
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Товар не найден",
            )

        if product.seller_id != current_user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Вы не можете менять категорию у чужого товара"
            )

        product.category_id = new_category_id
        await self.db.commit()
        await self.db.refresh(product)
        return product