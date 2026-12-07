"""Shared state machine model and fixtures for the SEN4013 tests.

PIPELINE, LINE_PIPELINE and CASCADE are our specification. Every test
derives its expected result from these three dicts.
"""
import pytest

# Order state machine: status -> statuses that may follow it
PIPELINE = {
    "Pending": ("Being processed", "Cancelled"),
    "Being processed": ("Shipped", "Cancelled"),
    "Shipped": ("Delivered",),
    "Delivered": ("Return requested",),
    "Return requested": ("Returned",),
    "Returned": (),
    "Cancelled": (),
}

# Line (order item) state machine: items can be cancelled or returned one by one
LINE_PIPELINE = {
    "Pending": ("Being processed", "Cancelled"),
    "Being processed": ("Shipped", "Cancelled"),
    "Shipped": ("Delivered",),
    "Delivered": ("Return requested",),
    "Return requested": ("Returned",),
    "Returned": (),
    "Cancelled": (),
}

# Order status -> line status that Oscar sets on every line.
# Returns are per item, so return statuses are deliberately not cascaded.
CASCADE = {
    "Being processed": "Being processed",
    "Shipped": "Shipped",
    "Delivered": "Delivered",
    "Cancelled": "Cancelled",
}

ALL_STATUSES = list(PIPELINE)
ALL_LINE_STATUSES = list(LINE_PIPELINE)


@pytest.fixture
def order(db, monkeypatch):
    """A fresh order in status 'Pending' whose lines are all 'Pending'.

    Oscar reads the pipelines and the cascade from the settings into class
    attributes at import time, so overriding settings has no effect. We patch
    the class attributes instead; monkeypatch restores them after each test.
    Patching the Line class (not one line object) matters, because
    Order.set_status() loads the lines fresh from the database.
    """
    # Imported here: a conftest is loaded before Django is set up.
    from oscar.core.loading import get_model
    from oscar.test.factories import create_order

    Order = get_model("order", "Order")
    Line = get_model("order", "Line")
    monkeypatch.setattr(Order, "pipeline", PIPELINE)
    monkeypatch.setattr(Order, "cascade", CASCADE)
    monkeypatch.setattr(Line, "pipeline", LINE_PIPELINE)

    order = create_order()
    order.status = "Pending"
    order.save()
    order.lines.update(status="Pending")
    return order
