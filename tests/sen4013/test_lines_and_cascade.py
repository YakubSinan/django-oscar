"""State machine tests for order LINES and the status CASCADE (owner: Hüseyin).

Test groups (IDs as in the report):
- LN: every valid line transition works, every invalid one raises
      InvalidLineStatus, a self-transition is ignored.
- CA: after every valid order transition, each line has the status our
      CASCADE specifies; return statuses are not cascaded; a line whose
      pipeline forbids the cascaded status keeps its status.
- CO: consistency between order status and line statuses.
"""
import pytest

from oscar.apps.order.exceptions import InvalidLineStatus

from .conftest import (
    ALL_LINE_STATUSES,
    CASCADE,
    LINE_INVALID,
    LINE_PIPELINE,
    LINE_VALID,
    VALID,
    put_in_status,
)


def line_of(order):
    return order.lines.get()


def set_line(line, status):
    """Put a line into `status` directly (test setup, bypasses the pipeline)."""
    line.status = status
    line.save()


# ---------------------------------------------------------------- LN: lines


@pytest.mark.parametrize("start,target", LINE_VALID)
def test_ln_valid_line_transition(order, start, target):
    line = line_of(order)
    set_line(line, start)

    line.set_status(target)

    line.refresh_from_db()
    assert line.status == target


@pytest.mark.parametrize("start,target", LINE_INVALID)
def test_ln_invalid_line_transition_is_rejected(order, start, target):
    line = line_of(order)
    set_line(line, start)

    with pytest.raises(InvalidLineStatus):
        line.set_status(target)

    line.refresh_from_db()
    assert line.status == start


@pytest.mark.parametrize("status", ALL_LINE_STATUSES)
def test_ln_self_transition_is_ignored(order, status):
    line = line_of(order)
    set_line(line, status)

    line.set_status(status)  # must not raise

    line.refresh_from_db()
    assert line.status == status


# -------------------------------------------------------------- CA: cascade


def expected_line_status(line_status, new_order_status):
    """Our specification of the cascade for one line."""
    cascaded = CASCADE.get(new_order_status)
    if cascaded is not None and cascaded in LINE_PIPELINE[line_status]:
        return cascaded
    return line_status


@pytest.mark.parametrize("start,target", VALID)
def test_ca_cascade_after_each_order_transition(order, start, target):
    """Order and line start in the same status, then the order moves on."""
    put_in_status(order, start)
    line = line_of(order)
    set_line(line, start)

    order.set_status(target)

    line.refresh_from_db()
    assert line.status == expected_line_status(start, target)


@pytest.mark.parametrize("start,target", [("Delivered", "Return requested"), ("Return requested", "Returned")])
def test_ca_return_statuses_are_not_cascaded(order, start, target):
    put_in_status(order, start)
    line = line_of(order)
    set_line(line, start)

    order.set_status(target)

    line.refresh_from_db()
    assert line.status == start


def test_ca_cancelled_line_is_skipped_by_cascade(two_line_order):
    """Partial cancellation: one item is cancelled, the other is shipped."""
    cancelled, active = two_line_order.lines.order_by("id")
    cancelled.set_status("Cancelled")

    two_line_order.set_status("Being processed")
    two_line_order.set_status("Shipped")

    cancelled.refresh_from_db()
    active.refresh_from_db()
    assert cancelled.status == "Cancelled"
    assert active.status == "Shipped"


def test_ca_cancelling_the_order_cancels_all_open_lines(two_line_order):
    two_line_order.set_status("Cancelled")

    assert {line.status for line in two_line_order.lines.all()} == {"Cancelled"}


# ---------------------------------------------------------- CO: consistency


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="INC-02: order pipeline ignores line statuses",
)
def test_co_order_cannot_be_shipped_when_all_lines_are_cancelled(two_line_order):
    """Our expectation: an order whose items are all cancelled must not be
    shipped. Oscar's order pipeline does not look at the lines at all."""
    for line in two_line_order.lines.all():
        line.set_status("Cancelled")

    two_line_order.set_status("Being processed")
    two_line_order.set_status("Shipped")

    two_line_order.refresh_from_db()
    assert two_line_order.status != "Shipped", (
        "Order was shipped although every line is cancelled (INC-02)"
    )


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="INC-03: line pipeline ignores the order status",
)
def test_co_line_cannot_be_ahead_of_its_order(order):
    """Our expectation: an item cannot be shipped while the order is still
    pending. Oscar's line pipeline does not look at the order at all."""
    line = line_of(order)

    line.set_status("Being processed")
    line.set_status("Shipped")

    line.refresh_from_db()
    assert not (order.status == "Pending" and line.status == "Shipped"), (
        "Line was shipped while its order is still pending (INC-03)"
    )
