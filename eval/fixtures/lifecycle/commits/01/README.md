# OrderDesk — order lifecycle (spec of record)

A small order service for a shop. **This README is the requirement spec** the code and tests
must satisfy. Money is whole cents; the payment provider sits behind `Ledger`.

## Lifecycle

1. **An order only moves forward:** `placed` → `paid` → `shipped` → `delivered`.
2. **Cancelling:** a `placed` order can be cancelled; a `paid` order can be cancelled and is
   refunded in full. A `shipped` or `delivered` order cannot be cancelled.
3. **Returns:** a `delivered` order can be returned; the refund is the amount paid.
4. **Each order is refunded at most once.** A return moves the order to `refunded`.
5. **Closed is closed:** a `cancelled` or `refunded` order takes no further payment, shipment
   or refund.

## Running

```bash
python3 -m pytest -q
```
