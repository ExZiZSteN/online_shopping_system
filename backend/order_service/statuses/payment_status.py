from enum import Enum


class PaymentStatus(Enum):
    PAID = "Оплачен"
    PENDING = "Ожидает оплаты"
    CANCELLED = "Отменен"
    REFUNDED = "Возвращен"
    SUCCEEDED = "Успешно"