"""State machine tests for the ORDER status (owner: Yakub).

Test groups (IDs as in the report):
- SC/TR: every valid transition once (transition coverage, 0-switch).
         Covering all transitions also visits every status (state coverage).
- TP:    every pair of consecutive valid transitions (1-switch coverage).
- IN:    every invalid transition is rejected with InvalidOrderStatus.
- SF:    a transition into the current status is ignored (INC-01).
"""
import pytest

from oscar.apps.order.exceptions import InvalidOrderStatus

from .conftest import INVALID, PIPELINE, SELF, VALID, put_in_status

# 1-switch coverage: all sequences a -> b -> c of two valid transitions
PAIRS = [(a, b, c) for (a, b) in VALID for c in PIPELINE[b]]


@pytest.mark.parametrize("start,target", VALID)
def test_tr_valid_transition(order, start, target):
    put_in_status(order, start)

    order.set_status(target)

    order.refresh_from_db()
    assert order.status == target
    # Oscar must record exactly one entry in the status history
    change = order.status_changes.get()
    assert (change.old_status, change.new_status) == (start, target)


@pytest.mark.parametrize("start,middle,target", PAIRS)
def test_tp_transition_pair(order, start, middle, target):
    put_in_status(order, start)

    order.set_status(middle)
    order.set_status(target)

    order.refresh_from_db()
    assert order.status == target
    history = list(order.status_changes.order_by("date_created", "id"))
    assert [(h.old_status, h.new_status) for h in history] == [
        (start, middle),
        (middle, target),
    ]


@pytest.mark.parametrize("start,target", INVALID)
def test_in_invalid_transition_is_rejected(order, start, target):
    put_in_status(order, start)

    with pytest.raises(InvalidOrderStatus):
        order.set_status(target)

    order.refresh_from_db()
    assert order.status == start
    assert order.status_changes.count() == 0


@pytest.mark.parametrize("start,target", SELF)
def test_sf_self_transition_is_ignored(order, start, target):
    put_in_status(order, start)

    order.set_status(target)  # must not raise

    order.refresh_from_db()
    assert order.status == start
    assert order.status_changes.count() == 0
