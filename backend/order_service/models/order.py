import uuid
from datetime import datetime, timezone
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Integer, DateTime
from sqlalchemy.dialects.postgresql import UUID
from  typing import TYPE_CHECKING, List
from sqlalchemy import Enum as SQLEnum
from order_service.database import Base
from order_service.statuses.order_status import OrderStatus
from order_service.statuses.payment_status import PaymentStatus


if TYPE_CHECKING:
    from order_service.models.order_item import OrderItem
    from order_service.models.payment_transaction import PaymentTransaction

    

class Order(Base):
    __tablename__ = "orders"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    status: Mapped[OrderStatus] = mapped_column(
        SQLEnum(
            OrderStatus, name="order_status", values_callable=lambda x: [e.value for e in x]
            ),
            nullable=False, 
            default=OrderStatus.CREATED
        )
    total_price: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda:  datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
    payment_status: Mapped[PaymentStatus] = mapped_column(
        SQLEnum(
            PaymentStatus, name="payment_status", values_callable=lambda x: [e.value for e in x]
        ),
        nullable=False,
        default=PaymentStatus.PENDING
    )

    items: Mapped[List["OrderItem"]] = relationship(
        "OrderItem",
        back_populates="order",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    transactions: Mapped[List["PaymentTransaction"]] = relationship(
        "PaymentTransaction",
        back_populates="order",
        cascade="all, delete-orphan",
        lazy="selectin",
    )