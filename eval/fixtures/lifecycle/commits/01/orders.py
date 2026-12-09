"""OrderDesk: the order lifecycle (README, "Lifecycle")."""

from dataclasses import dataclass, field

STATUSES = ("placed", "paid", "shipped", "delivered", "cancelled", "refunded")
# Cancelling stays possible until the parcel reaches the customer.
CANCELLABLE = {"placed", "paid", "shipped"}
# Only a delivered order can come back as a return.
NOT_RETURNABLE = {"placed", "paid", "shipped", "cancelled"}


class OrderError(Exception):
    """An action the order's status does not allow."""


@dataclass
class Order:
    id: str
    total_cents: int
    status: str = "placed"
    paid_cents: int = 0
    refunded_cents: int = 0
    history: list = field(default_factory=list)

    def move(self, to: str) -> None:
        self.history.append((self.status, to))
        self.status = to


class Ledger:
    """Money in and out, in cents: `charge` takes a payment, `payout` sends a refund."""

    def __init__(self):
        self.charged = []
        self.paid_out = []

    def charge(self, order_id: str, cents: int) -> None:
        self.charged.append((order_id, cents))

    def payout(self, order_id: str, cents: int) -> None:
        self.paid_out.append((order_id, cents))


def pay(order: Order, ledger: Ledger) -> None:
    if order.status == "paid":
        raise OrderError("order is already paid")
    ledger.charge(order.id, order.total_cents)
    order.paid_cents = order.total_cents
    order.move("paid")


def ship(order: Order) -> None:
    if order.status != "paid":
        raise OrderError(f"cannot ship a {order.status} order")
    order.move("shipped")


def deliver(order: Order) -> None:
    if order.status != "shipped":
        raise OrderError(f"cannot deliver a {order.status} order")
    order.move("delivered")


def cancel(order: Order, ledger: Ledger) -> None:
    if order.status not in CANCELLABLE:
        raise OrderError(f"cannot cancel a {order.status} order")
    owed = order.paid_cents - order.refunded_cents
    if owed:
        ledger.payout(order.id, owed)
        order.refunded_cents += owed
    order.move("cancelled")


def refund(order: Order, ledger: Ledger) -> None:
    """A return: pays back what was paid."""
    if order.status in NOT_RETURNABLE:
        raise OrderError(f"cannot return a {order.status} order")
    ledger.payout(order.id, order.paid_cents)
    order.refunded_cents += order.paid_cents
    order.move("refunded")
