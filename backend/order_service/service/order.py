import os
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import httpx
from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from order_service.models.cart_item import CartItem
from order_service.models.order import Order
from order_service.statuses.payment_status import PaymentStatus
from order_service.statuses.order_status import OrderStatus
from order_service.models.order_item import OrderItem
from order_service.models.payment_transaction import PaymentTransaction

CATALOG_SERVICE_URL = os.getenv("CATALOG_SERVICE_URL")

@dataclass
class CheckoutContext:
    user_id: uuid.UUID
    db: AsyncSession
    catalog_service_url: str
    cart_items: List[CartItem] = field(default_factory=list)
    validated_products: Dict[uuid.UUID, Dict[str, Any]] = field(default_factory=dict)
    order_items: List[OrderItem] = field(default_factory=list)
    total_price: int = 0
    created_order: Optional[Order] = None


class CheckoutHandler(ABC):
    def __init__(self):
        self._next: Optional["CheckoutHandler"] = None

    def set_next(self, handler: "CheckoutHandler") -> "CheckoutHandler":
        self._next = handler
        return handler

    async def handle(self, context: CheckoutContext) -> CheckoutContext:
        await self._process(context)
        if self._next:
            return await self._next.handle(context)
        return context

    @abstractmethod
    async def _process(self, context: CheckoutContext):
        pass


class CartNotEmptyHandler(CheckoutHandler):
    async def _process(self, context: CheckoutContext) -> None:
        res = await context.db.execute(select(CartItem).where(CartItem.user_id == context.user_id))
        items = list(res.scalars().all())
        if not items:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Корзина пуста")
        context.cart_items = items


class CatalogValidationHandler(CheckoutHandler):
    async def _process(self, context: CheckoutContext):
        async with httpx.AsyncClient(timeout=5) as client:
            for item in context.cart_items:
                response = await client.get(f"{context.catalog_service_url}/products/{item.product_id}")
                if response.status_code != 200:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Товар {item.product_id} недоступен",
                    )
                product_data = response.json()
                if product_data["stock_quantity"] < item.quantity:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Недостаточно товара {product_data['title']}"
                    )
                context.validated_products[item.product_id] = product_data


class PriceCalculationHandler(CheckoutHandler):
    async def _process(self, context: CheckoutContext):
        total = 0
        for item in context.cart_items:
            product = context.validated_products[item.product_id]
            total += product["price"] * item.quantity
            context.order_items.append(
                OrderItem(
                    product_id=item.product_id,
                    quantity=item.quantity,
                    price_at_purchase=product["price"],
                )
            )
        context.total_price = total


class OrderPersistenceHandler(CheckoutHandler):
    async def _process(self, context: CheckoutContext):
        order = Order(
            user_id=context.user_id,
            total_price=context.total_price,
            status=OrderStatus.CREATED,
            payment_status=PaymentStatus.PENDING,
            items=context.order_items,
        )
        context.db.add(order)
        await context.db.execute(delete(CartItem).where(CartItem.user_id == context.user_id))
        await context.db.commit()
        await context.db.refresh(order)
        context.created_order = order


class OrderState(ABC):
    @abstractmethod
    def pay(self, order: Order):
        pass

    @abstractmethod
    def confirm(self, order: Order):
        pass

    @abstractmethod
    def cancel(self, order: Order):
        pass

    @abstractmethod
    def refund(self, order: Order):
        pass

    @abstractmethod
    def ship(self, order: Order):
        pass

    @abstractmethod
    def deliver(self, order: Order):
        pass

class CreatedOrderState(OrderState):
    def pay(self, order: Order):
        order.status = OrderStatus.PAID
        order.payment_status = PaymentStatus.PAID

    def confirm(self, order: Order):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Нельзя подтвердить неоплаченный заказ")
    
    def cancel(self, order: Order):
        order.status = OrderStatus.CANCELLED
        order.payment_status = PaymentStatus.CANCELLED

    def refund(self, order: Order) -> None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Нельзя вернуть средства за неоплаченный заказ")

    def ship(self, order: Order):
        order.status = OrderStatus.SHIPPED

    def deliver(self, order: Order):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Нельзя доаствить неотправленный заказ")

class PaidOrderState(OrderState):
    def pay(self, order: Order) -> None:
        raise HTTPException(status_code=400, detail="Заказ уже оплачен")

    def confirm(self, order: Order) -> None:
        order.status = OrderStatus.CONFIRMED

    def cancel(self, order: Order) -> None:
        order.status = OrderStatus.CANCELLED
        order.payment_status = PaymentStatus.REFUNDED

    def refund(self, order: Order) -> None:
        order.status = OrderStatus.REFUNDED
        order.payment_status = PaymentStatus.REFUNDED

    def ship(self, order: Order):
        if (order.status != OrderStatus.SHIPPED):
            order.status = OrderStatus.SHIPPED
        else:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Заказ уже в статусе {order.status}")

    def deliver(self, order: Order):
        if (order.status == OrderStatus.SHIPPED):
            order.status = OrderStatus.DELIVERED
        else:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Нельзя доствить неотправленный заказ")

class ConfirmedOrderState(OrderState):
    def pay(self, order: Order) -> None:
        raise HTTPException(status_code=400, detail="Заказ уже оплачен")

    def confirm(self, order: Order) -> None:
        raise HTTPException(status_code=400, detail="Заказ уже подтвержден продавцом")

    def cancel(self, order: Order) -> None:
        raise HTTPException(status_code=400, detail="Нельзя отменить подтвержденный заказ без возврата")

    def refund(self, order: Order) -> None:
        order.status = OrderStatus.REFUNDED
        order.payment_status = PaymentStatus.REFUNDED

    def ship(self, order: Order):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Заказ уже доставлен")

    def deliver(self, order: Order):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Заказ уже доставлен")


class TerminalOrderState(OrderState):
    def pay(self, order: Order) -> None:
        raise HTTPException(status_code=400, detail=f"Операция недоступна в статусе {order.status}")

    def confirm(self, order: Order) -> None:
        raise HTTPException(status_code=400, detail=f"Операция недоступна в статусе {order.status}")

    def cancel(self, order: Order) -> None:
        raise HTTPException(status_code=400, detail=f"Заказ уже в статусе {order.status}")

    def refund(self, order: Order) -> None:
        raise HTTPException(status_code=400, detail=f"Возврат недоступен в статусе {order.status}")

    def ship(self, order: Order):
        raise HTTPException(status_code=400, detail=f"Операция недоступна  в статусе {order.status}")

    def deliver(self, order: Order):
        raise HTTPException(status_code=400, detail=f"Операция недоступна в статусе {order.status}")


class ShippedOrderState(OrderState):
    def pay(self, order: Order):
        order.payment_status = PaymentStatus.PAID

    def confirm(self, order: Order):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Заказ может подтвердить только продовец")

    def cancel(self, order: Order):
        order.status = OrderStatus.CANCELLED
        order.payment_status = (PaymentStatus.CANCELLED if order.pow == PaymentStatus.PAID else PaymentStatus.CANCELLED)
        
    def refund(self, order: Order):
        if order.payment_status == PaymentStatus.PAID:
            order.status = OrderStatus.REFUNDED
            order.payment_status = PaymentStatus.REFUNDED
        else:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Нельзя вернуть средства за неоплаченный заказ")

    def ship(self, order: Order):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Заказ уже отправлен")

    def deliver(self, order: Order):
        order.status = OrderStatus.DELIVERED


class DeliveredOrderState(OrderState):
    def pay(self, order: Order):
        if order.payment_status == PaymentStatus.PAID:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Заказ уже оплачен")
        order.payment_status = PaymentStatus.PAID
    
    def confirm(self, order: Order) -> None:
        order.status = OrderStatus.CONFIRMED
        
    def cancel(self, order: Order) -> None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Нельзя отменить доставленный заказ, оформите возврат")

    def refund(self, order: Order) -> None:
        if order.payment_status != PaymentStatus.PAID:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Нельзя вернуть средства за неоплаченный заказ")
        order.status = OrderStatus.REFUNDED
        order.payment_status = PaymentStatus.REFUNDED

    def ship(self, order: Order) -> None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Заказ уже доставлен")

    def deliver(self, order: Order) -> None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Заказ уже отмечен как доставленный")


STATE_MAP: Dict[str, OrderState] = {
    "Создан": CreatedOrderState(),
    "Отправлен": ShippedOrderState(),
    "Доставлен": DeliveredOrderState(),
    "Оплачен": PaidOrderState(),
    "Подтвержден": ConfirmedOrderState(),
    "Отменен": TerminalOrderState(),
    "Возвращен": TerminalOrderState(),
    
}


class OrderService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _get_state(self, order: Order) -> OrderState:
        return STATE_MAP.get(order.status.value, TerminalOrderState())

    async def checkout(self, user_id: uuid.UUID) -> Order:
        h1 = CartNotEmptyHandler()
        h2 = CatalogValidationHandler()
        h3 = PriceCalculationHandler()
        h4 = OrderPersistenceHandler()

        h1.set_next(h2).set_next(h3).set_next(h4)

        ctx = CheckoutContext(user_id=user_id, db=self.db, catalog_service_url=CATALOG_SERVICE_URL)
        result_ctx = await h1.handle(ctx)
        return result_ctx.created_order

    async def get_user_orders(self, user_id: uuid.UUID) -> List[Order]:
        stmt = select(Order).where(Order.user_id == user_id).order_by(Order.created_at.desc())
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_order_by_id(self, order_id: uuid.UUID, user_id: Optional[uuid.UUID] = None) -> Order:
        query = select(Order).where(Order.id == order_id)
        if user_id:
            query = query.where(Order.user_id == user_id)
        result = await self.db.execute(query)
        order = result.scalar_one_or_none()
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Заказ не найден")
        return order

    async def confirm_order(self, order_id: uuid.UUID) -> Order:
        order = await self.get_order_by_id(order_id)
        self._get_state(order).confirm(order)
        await self.db.commit()
        await self.db.refresh(order)
        return order

    async def cancel_order(self, order_id: uuid.UUID, user_id: uuid.UUID) -> Order:
        order = await self.get_order_by_id(order_id, user_id=user_id)
        self._get_state(order).cancel(order)
        await self.db.commit()
        await self.db.refresh(order)
        return order

    async def refund_order(self, order_id: uuid.UUID, user_id: uuid.UUID) -> Order:
        order = await self.get_order_by_id(order_id, user_id=user_id)
        self._get_state(order).refund(order)
        await self.db.commit()
        await self.db.refresh(order)
        return order

    async def ship_order(self, order_id: uuid.UUID) -> Order:
        order = await self.get_order_by_id(order_id)
        self._get_state(order).ship(order)
        await self.db.commit()
        await self.db.refresh(order)
        return order

    async def deliver_order(self, order_id: uuid.UUID) -> Order:
        order = await self.get_order_by_id(order_id)
        self._get_state(order).deliver(order)
        await self.db.commit()
        await self.db.refresh(order)
        return order

    async def process_payment(self, order_id: uuid.UUID, user_id: uuid.UUID, currency: str = "RUB") -> PaymentTransaction:
        order = await self.get_order_by_id(order_id, user_id=user_id)
        self._get_state(order).pay(order)

        transaction = PaymentTransaction(
            order=order,
            external_transaction_id=f"ext_{uuid.uuid4().hex[:16]}",
            currency=currency,
            price=order.total_price,
        )
        self.db.add(transaction)
        await self.db.commit()
        await self.db.refresh(transaction)
        return transaction