import pytest

import orders
from orders import Ledger, Order, OrderError


def make(total=2500):
    return Order(id="o-1", total_cents=total), Ledger()


def test_full_lifecycle_charges_once():
    order, ledger = make()
    orders.pay(order, ledger)
    orders.ship(order)
    orders.deliver(order)
    assert order.status == "delivered"
    assert ledger.charged == [("o-1", 2500)]


def test_cancel_placed_order_moves_no_money():
    order, ledger = make()
    orders.cancel(order, ledger)
    assert order.status == "cancelled" and ledger.paid_out == []


def test_cancel_paid_order_refunds_in_full():
    order, ledger = make()
    orders.pay(order, ledger)
    orders.cancel(order, ledger)
    assert order.status == "cancelled" and ledger.paid_out == [("o-1", 2500)]


def test_return_after_delivery_refunds_what_was_paid():
    order, ledger = make()
    orders.pay(order, ledger)
    orders.ship(order)
    orders.deliver(order)
    orders.refund(order, ledger)
    assert order.status == "refunded" and ledger.paid_out == [("o-1", 2500)]


def test_cannot_pay_twice():
    order, ledger = make()
    orders.pay(order, ledger)
    with pytest.raises(OrderError):
        orders.pay(order, ledger)


def test_cannot_ship_an_unpaid_order():
    order, _ = make()
    with pytest.raises(OrderError):
        orders.ship(order)


def test_cannot_return_an_undelivered_order():
    order, ledger = make()
    orders.pay(order, ledger)
    with pytest.raises(OrderError):
        orders.refund(order, ledger)
