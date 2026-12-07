import uuid
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from fastapi import HTTPException
import httpx
from order_service.statuses.order_status import OrderStatus
from order_service.statuses.payment_status import PaymentStatus
from order_service.models.cart_item import CartItem
from order_service.models.order import Order
from order_service.schemas.cart import CartItemAdd, CartItemUpdate
from order_service.service.cart import CartService
from order_service.service.order import (
    CartNotEmptyHandler,
    CatalogValidationHandler,
    CheckoutContext,
    ConfirmedOrderState,
    CreatedOrderState,
    OrderPersistenceHandler,
    OrderService,
    PaidOrderState,
    PriceCalculationHandler,
    TerminalOrderState
)

def _mock_scalar_one_or_none(value):
    result = AsyncMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


def _mock_scalars_all(values):
    scalars_mock = MagicMock()
    scalars_mock.all.return_value = values
    result = MagicMock()
    result.scalars.return_value = scalars_mock
    return result

# Тестирование CartService

@pytest.mark.asyncio
async def test_get_empty_cart(mock_db, user_id):
    mock_db.execute.return_value = _mock_scalars_all([])
    service = CartService(mock_db)

    summary = await service.get_user_cart(user_id)
    
    assert summary.items == []
    assert summary.total_items == 0
    assert summary.total_price == 0


@pytest.mark.asyncio
async def test_add_to_cart_boundary_exact_stock(mock_db, user_id, product_id):
    mock_db.execute.return_value = _mock_scalar_one_or_none(None)
    service = CartService(mock_db)

    catalog_response = MagicMock()
    catalog_response.status_code = 200
    catalog_response.json.return_value = {
        "id": str(product_id),
        "price": 1500,
        "stock_quantity": 3,
    }

    with patch("order_service.service.cart.httpx.AsyncClient") as mock_client_cls:
        client_instance = AsyncMock()
        client_instance.get.return_value = catalog_response
        mock_client_cls.return_value.__aenter__.return_value = client_instance

        item = await service.add_to_cart(user_id, CartItemAdd(product_id=product_id, quantity=3))

    assert item.quantity == 3
    assert item.price == 1500
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_add_to_cart_insufficient_stock_raises_400(mock_db, user_id, product_id):
    mock_db.execute.return_value = _mock_scalar_one_or_none(None)
    service = CartService(mock_db)

    catalog_response = MagicMock()
    catalog_response.status_code = 200
    catalog_response.json.return_value = {
        "id": str(product_id),
        "price": 1500,
        "stock_quantity": 3,
    }

    with patch("order_service.service.cart.httpx.AsyncClient") as mock_client_cls:
        client_instance = AsyncMock()
        client_instance.get.return_value = catalog_response
        mock_client_cls.return_value.__aenter__.return_value = client_instance

        with pytest.raises(HTTPException) as exc_info:
            await service.add_to_cart(user_id, CartItemAdd(product_id=product_id, quantity=4))

    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_fetch_product_catalog_unavailable_raises_503(mock_db, product_id):
    service = CartService(mock_db)

    with patch("order_service.service.cart.httpx.AsyncClient") as mock_client_cls:
        client_instance = AsyncMock()
        client_instance.get.side_effect = httpx.RequestError("Connection refused")
        mock_client_cls.return_value.__aenter__.return_value = client_instance

        with pytest.raises(HTTPException) as exc_info:
            await service._fetch_product_from_catalog(product_id)

    assert exc_info.value.status_code == 503


@pytest.mark.asyncio
async def test_update_cart_item_not_found_raises_404(mock_db, user_id):
    mock_db.execute.return_value = _mock_scalar_one_or_none(None)
    service = CartService(mock_db)

    with pytest.raises(HTTPException) as exc_info:
        await service.update_quantity(user_id, uuid.uuid4(), CartItemUpdate(quantity=2))

    assert exc_info.value.status_code == 404


# Тесты при оформлении заказа


@pytest.mark.asyncio
async def test_checkout_empty_cart_raises_400(mock_db, user_id):
    mock_db.execute.return_value = _mock_scalars_all([])
    ctx = CheckoutContext(user_id=user_id, db=mock_db, catalog_service_url="http://catalog:8000")

    handler = CartNotEmptyHandler()
    with pytest.raises(HTTPException) as exc_info:
        await handler.handle(ctx)

    assert exc_info.value.status_code == 400
    assert "пуста" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_checkout_chain_success_calculates_total(mock_db, user_id, product_id):
    cart_item = CartItem(
        id=uuid.uuid4(),
        user_id=user_id,
        product_id=product_id,
        price=1000,
        quantity=2,
    )

    ctx = CheckoutContext(
        user_id=user_id,
        db=mock_db,
        catalog_service_url="http://catalog:8000",
        cart_items=[cart_item],
    )

    catalog_resp = MagicMock()
    catalog_resp.status_code = 200
    catalog_resp.json.return_value = {
        "id": str(product_id),
        "title": "Футблока",
        "price": 1200,
        "stock_quantity": 2,
    }

    h2 = CatalogValidationHandler()
    h3 = PriceCalculationHandler()
    h4 = OrderPersistenceHandler()
    h2.set_next(h3).set_next(h4)

    with patch("order_service.service.order.httpx.AsyncClient") as mock_client_cls:
        client_instance = AsyncMock()
        client_instance.get.return_value = catalog_resp
        mock_client_cls.return_value.__aenter__.return_value = client_instance

        result_ctx = await h2.handle(ctx)

    assert result_ctx.total_price == 2400
    assert result_ctx.created_order is not None
    assert result_ctx.created_order.total_price == 2400
    assert len(result_ctx.created_order.items) == 1
    assert result_ctx.created_order.items[0].price_at_purchase == 1200


# Тесты на переходы и запрещенные операции

def test_order_state_valid_payment_and_confirmation():
    order = Order(user_id=uuid.uuid4(), total_price=5000, status=OrderStatus.CREATED, payment_status=PaymentStatus.PENDING)
    state = CreatedOrderState()

    state.pay(order)
    assert order.status == OrderStatus.PAID
    assert order.payment_status == PaymentStatus.PAID

    PaidOrderState().confirm(order)
    assert order.status == OrderStatus.CONFIRMED


def test_order_state_cannot_confirm_unpaid_order():
    order = Order(user_id=uuid.uuid4(), total_price=5000, status=OrderStatus.CREATED, payment_status=PaymentStatus.PENDING)
    with pytest.raises(HTTPException) as exc_info:
        CreatedOrderState().confirm(order)
    assert exc_info.value.status_code == 400


def test_order_state_cannot_cancel_confirmed_order_without_refund():
    order = Order(user_id=uuid.uuid4(), total_price=5000, status=OrderStatus.CONFIRMED, payment_status=PaymentStatus.SUCCEEDED)
    with pytest.raises(HTTPException) as exc_info:
        ConfirmedOrderState().cancel(order)
    assert exc_info.value.status_code == 400

test_order_status = [OrderStatus.CANCELLED, OrderStatus.REFUNDED]
test_payment_status = [PaymentStatus.CANCELLED, PaymentStatus.REFUNDED]

@pytest.mark.parametrize("order_status, payment_status", [(test_order_status, test_payment_status)])
def test_terminal_order_state_blocks_all_transaction(order_status, payment_status):
    """Терминальные статусы (CANCELLED / REFUNDED) отклоняют любые дальнейшие действия."""
    order = Order(user_id=uuid.uuid4(), total_price=5000, status=order_status, payment_status=payment_status)
    terminal = TerminalOrderState()

    for action in (
        lambda: terminal.pay(order),
        lambda: terminal.confirm(order),
        lambda: terminal.cancel(order),
        lambda: terminal.refund(order)
    ):
        with pytest.raises(HTTPException) as exc_info:
            action()
        assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_order_service_get_missing_order_raises_404(mock_db, user_id):
    mock_db.execute.return_value = _mock_scalar_one_or_none(None)
    service = OrderService(mock_db)

    with pytest.raises(HTTPException) as exc_info:
        await service.get_order_by_id(uuid.uuid4(), user_id=user_id)

    assert exc_info.value.status_code == 404