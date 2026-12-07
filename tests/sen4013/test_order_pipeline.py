import pytest

from oscar.apps.order.exceptions import InvalidOrderStatus

from .conftest import ALL_STATUSES, PIPELINE

INVALID = [(a, b) for a in ALL_STATUSES for b in ALL_STATUSES if b not in PIPELINE[a]]


def test_tr01_pending_to_being_processed(order):
    order.set_status("Being processed")
    assert order.status == "Being processed"


@pytest.mark.parametrize("start,target", INVALID)
def test_in_invalid_transition_is_rejected(order, start, target):
    order.status = start
    order.save()
    with pytest.raises(InvalidOrderStatus):
        order.set_status(target)
    assert order.status == start
