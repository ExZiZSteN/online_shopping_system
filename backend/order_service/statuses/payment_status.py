from enum import Enum


class PaymentStatus(Enum):
    PAID = "Оплачен"
    PENDING = "Ожидает оплаты"
    CANCELED = "Отменен"
    REFUNDED = "Возвращен"