from enum import Enum

class OrderStatus(Enum):
    CREATED = "Создан"
    SHIPPED = "Отправлен"
    DELIVERED = "Доставлен"
    CANCELLED = "Отменен"
    PAID = "Оплачен"
    CONFIRMED = "Подтвержден"
    REFUNDED = "Возвращен"