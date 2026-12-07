import uuid
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from fastapi import HTTPException
import httpx
from catalog_service.models.category import Category
from catalog_service.models.file import ProductFile
from catalog_service.models.product import Product
from catalog_service.models.product_variant import ProductVariant
from catalog_service.schemas.category import CategoryCreate
from catalog_service.schemas.product import ProductCreateSchema, VariantCreateSchema
from catalog_service.service.product import ProductFlyweight, ProductFlyweightFactory, ProductService
from catalog_service.service.category import CategoryService




def _mock_scalar_one_or_none(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


def _mock_scalars_all(values):
    scalars_mock = MagicMock()
    scalars_mock.all = MagicMock(return_value=values)
    result = MagicMock()
    result.scalars = MagicMock(return_value=scalars_mock)
    return result


@pytest.mark.asyncio
async def test_create_product_boundary_zero_stock_and_quantity(mock_db, user_id):
    service = ProductService(mock_db, factory=ProductFlyweightFactory())
    payload = ProductCreateSchema(
        category_id=2,
        title="Тестим",
        description="testim",
        price=3,
        stock_quantity=0,
        variants=None
    )

    created = await service.create_product(user_id, payload)

    assert created.seller_id == user_id
    assert created.stock_quantity == 0
    assert created.is_active == True
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_product_with_variants(mock_db, user_id):
    service = ProductService(mock_db, factory=ProductFlyweightFactory())
    payload = ProductCreateSchema(
        category_id=42,
        title="Тестим",
        description="testim",
        price=3,
        stock_quantity=15,
        variants=[
            VariantCreateSchema(
                article=1001, size="S", color="blue", stock_quantity=3, price=3
            ),
            VariantCreateSchema(
                article=1002, size="L", color="red", stock_quantity=4, price=3
            )
        ]
    )

    created = await service.create_product(user_id, payload)

    assert created.title == "Тестим"
    assert mock_db.add.call_count == 3
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_product_with_same_variants(mock_db, user_id):
    service = ProductService(mock_db, factory=ProductFlyweightFactory())
    payload = ProductCreateSchema(
        category_id=42,
        title="Тестим",
        description="testim",
        price=3,
        stock_quantity=15,
        variants=[
            VariantCreateSchema(
                article=1001, size="S", color="blue", stock_quantity=3, price=3
            ),
            VariantCreateSchema(
                article=1001, size="S", color="blue", stock_quantity=3, price=3
            )
        ]
    )

    created = await service.create_product(user_id, payload)

    assert created.title == "Тестим"
    assert mock_db.add.call_count == 2
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_flyweight_factory_reuses_instance_and_displays_variants(product_id, user_id):
    factory = ProductFlyweightFactory()
    product = Product(
        id=product_id,
        seller_id=user_id,
        category_id=1,
        title="Худи",
        description="Хлопок",
        price=2500.0,
        stock_quantity=10,
        is_active=True,
    )

    fw1 = factory.get_flyweight(product)
    fw2 = factory.get_flyweight(product)

    assert fw1 is fw2
    assert factory.total_flyweight == 1

    rendered = fw1.display(size="M", color="black", price=2500, stock_quantity=4)
    assert rendered["title"] == "Худи"
    assert rendered["size"] == "M"
    assert rendered["stock_quantity"] == 4


@pytest.mark.asyncio
async def test_list_products(mock_db, user_id):
    service = ProductService(mock_db)
    product = Product(
        id=uuid.uuid4(),
        seller_id=user_id,
        category_id=42,
        title="Тестим",
        description="testim",
        price=3,
        stock_quantity=15,
        variants=[
            ProductVariant(
                article=1001, size="S", color="blue", stock_quantity=3, price=3
            ),
            ProductVariant(
                article=1001, size="S", color="blue", stock_quantity=3, price=3
            )
        ]
    )
    mock_db.execute.return_value = _mock_scalars_all([product])

    listed = await service.list_product()
    assert len(listed) == 1
    assert listed[0].title == "Тестим"
    assert len(listed[0].variants) == 2


@pytest.mark.asyncio
async def test_list_empty_products(mock_db):
    service = ProductService(mock_db)
    mock_db.execute.return_value = _mock_scalars_all([])
    listed = await service.list_product()
    assert listed == []


@pytest.mark.asyncio
async def test_render_variants_missing_product_raises_404(mock_db, product_id):

    mock_db.execute.return_value = _mock_scalar_one_or_none(None)
    service = ProductService(mock_db, factory=ProductFlyweightFactory())

    with pytest.raises(HTTPException) as exc_info:
        await service.render_product_variants_flyweight(product_id)

    assert exc_info.value.status_code == 404



@pytest.mark.asyncio
async def test_get_all_categories_empty(mock_db):
    mock_db.execute.return_value = _mock_scalars_all([])
    service = CategoryService(mock_db)

    categories = await service.get_all_categories()

    assert categories == []


@pytest.mark.asyncio
async def test_create_category(mock_db):
    service = CategoryService(mock_db)
    mock_db.execute.return_value = _mock_scalar_one_or_none(None)
    category = CategoryCreate(name="Тест2")

    created = await service.create_category(category)

    assert created.name == "Тест2"
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_existing_category(mock_db):
    service = CategoryService(mock_db)
    category = Category(name="Тест2")
    mock_db.execute.return_value = _mock_scalar_one_or_none(category)

    with pytest.raises(HTTPException) as exc_info:
        await service.create_category(CategoryCreate(name="Тест2"))

    assert exc_info.value.status_code == 400
    assert "существует" in exc_info.value.detail 


@pytest.mark.asyncio
async def test_delete_category(mock_db):
    service = CategoryService(mock_db)
    category = Category(id=1, name="Тест")

    mock_db.execute.side_effect = [
        _mock_scalar_one_or_none(category),
        _mock_scalar_one_or_none(None)
    ]

    await service.delete_category(1)
    mock_db.delete.assert_awaited_once_with(category)
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_missing_category_raises_404(mock_db):
    """Исключение 404 при удалении несуществующей категории."""
    mock_db.execute.return_value = _mock_scalar_one_or_none(None)
    service = CategoryService(mock_db)

    with pytest.raises(HTTPException) as exc_info:
        await service.delete_category(category_id=123)

    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_change_product_category_forbidden_for_non_owner(mock_db, product_id, user_id):
    """Исключение 403 при попытке изменить категорию чужого товара."""
    target_cat = Category(id=2, name="Аксессуары")
    foreign_product = Product(
        id=product_id,
        seller_id=uuid.uuid4(),
        category_id=1,
        title="Рюкзак",
        description="Ткань",
        price=2000.0,
        stock_quantity=5,
    )
    mock_db.execute.side_effect = [
        _mock_scalar_one_or_none(target_cat),
        _mock_scalar_one_or_none(foreign_product),
    ]
    service = CategoryService(mock_db)

    with pytest.raises(HTTPException) as exc_info:
        await service.change_product_category(
            product_id=product_id,
            new_category_id=2,
            current_user_id=user_id,
        )

    assert exc_info.value.status_code == 403