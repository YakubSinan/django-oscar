"""Shared state machine model and fixtures for the SEN4013 tests.

PIPELINE, LINE_PIPELINE and CASCADE are our specification. Every test
derives its expected result from these three dicts.

Specification decisions (see the report):
- A transition into the current status ("self-transition") is neither allowed
  nor rejected: it is ignored and changes nothing (INC-01).
- The cascade only changes a line if the line pipeline allows the cascaded
  status from the line's current status; otherwise the line keeps its status.
"""
from decimal import Decimal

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

INITIAL_STATUS = "Pending"
ALL_STATUSES = list(PIPELINE)
ALL_LINE_STATUSES = list(LINE_PIPELINE)

# Derived from the model: valid transitions, invalid transitions, self-transitions
VALID = [(a, b) for a in ALL_STATUSES for b in PIPELINE[a]]
INVALID = [(a, b) for a in ALL_STATUSES for b in ALL_STATUSES if a != b and b not in PIPELINE[a]]
SELF = [(a, a) for a in ALL_STATUSES]

LINE_VALID = [(a, b) for a in ALL_LINE_STATUSES for b in LINE_PIPELINE[a]]
LINE_INVALID = [
    (a, b)
    for a in ALL_LINE_STATUSES
    for b in ALL_LINE_STATUSES
    if a != b and b not in LINE_PIPELINE[a]
]


def make_order(num_lines=1):
    """Create an order with `num_lines` lines, all in INITIAL_STATUS.

    Needs the database and the `oscar_model` fixture to be active.
    """
    # Imported here: a conftest is loaded before Django is set up.
    from oscar.test.factories import (
        create_basket,
        create_order,
        create_product,
        create_stockrecord,
    )

    basket = create_basket(empty=True)
    for _ in range(num_lines):
        product = create_product()
        create_stockrecord(product, num_in_stock=10, price=Decimal("10.00"))
        basket.add_product(product)
    order = create_order(basket=basket)
    order.status = INITIAL_STATUS
    order.save()
    order.lines.update(status=INITIAL_STATUS)
    return order


def put_in_status(order, status):
    """Move an order (and its lines) into `status` directly, bypassing the
    state machine. Used to set up the start state of a test."""
    order.status = status
    order.save()


@pytest.fixture
def oscar_model(db, monkeypatch):
    """Install our model into Oscar for the duration of one test.

    Oscar reads the pipelines and the cascade from the settings into class
    attributes at import time, so overriding settings has no effect. We patch
    the class attributes instead; monkeypatch restores them after the test.
    Patching the Line class (not one line object) matters, because
    Order.set_status() loads the lines fresh from the database.
    """
    from django.apps import apps
    from oscar.core.loading import get_model

    Order = get_model("order", "Order")
    Line = get_model("order", "Line")
    monkeypatch.setattr(Order, "pipeline", PIPELINE)
    monkeypatch.setattr(Order, "cascade", CASCADE)
    monkeypatch.setattr(Line, "pipeline", LINE_PIPELINE)

    # Oscar's test settings update a Whoosh search index on disk every time a
    # product is saved. Under many fast writes (Hypothesis) Whoosh fails
    # randomly. The search index is outside our scope, so switch it off.
    search_index = apps.get_app_config("haystack").signal_processor
    search_index.teardown()
    yield
    search_index.setup()


@pytest.fixture
def order(oscar_model):
    """A fresh order with one line, order and line in status 'Pending'."""
    return make_order(num_lines=1)


@pytest.fixture
def two_line_order(oscar_model):
    """A fresh order with two lines, order and lines in status 'Pending'."""
    return make_order(num_lines=2)
