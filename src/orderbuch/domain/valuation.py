from dataclasses import dataclass
from decimal import Decimal

from orderbuch.domain.model import Purchase, Security


@dataclass(frozen=True)
class OrderCost:
    purchase: Purchase
    cost: Decimal


@dataclass(frozen=True)
class PositionCost:
    security: Security
    orders: list[OrderCost]


def order_cost(p: Purchase) -> Decimal:
    return p.quantity * p.price + p.costs
