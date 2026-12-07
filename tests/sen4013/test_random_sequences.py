"""Model-based random testing with Hypothesis (owner: Yakub).

Hypothesis generates long random sequences of status changes on an order with
two lines. After every step it compares Oscar's state with the state our model
(PIPELINE, LINE_PIPELINE, CASCADE) predicts. If they ever differ, Hypothesis
shrinks the sequence to the shortest one that still shows the difference.

Test group RS in the report.
"""
from hypothesis import HealthCheck, settings
from hypothesis import strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine,
    initialize,
    invariant,
    rule,
    run_state_machine_as_test,
)

from oscar.apps.order.exceptions import InvalidLineStatus, InvalidOrderStatus

from .conftest import (
    ALL_LINE_STATUSES,
    ALL_STATUSES,
    CASCADE,
    INITIAL_STATUS,
    LINE_PIPELINE,
    PIPELINE,
    make_order,
)

NUM_LINES = 2


class OrderStateMachine(RuleBasedStateMachine):
    """Runs Oscar and our model side by side."""

    @initialize()
    def new_order(self):
        self.order = make_order(num_lines=NUM_LINES)
        self.line_ids = list(self.order.lines.order_by("id").values_list("id", flat=True))
        # --- the model ---
        self.model_order = INITIAL_STATUS
        self.model_lines = [INITIAL_STATUS] * NUM_LINES
        self.model_changes = 0  # expected number of status history entries

    def fresh_line(self, index):
        # Always load the line from the database: the cascade changes lines
        # behind our back, so a cached line object would be stale.
        return self.order.lines.get(id=self.line_ids[index])

    @rule(new_status=st.sampled_from(ALL_STATUSES))
    def change_order_status(self, new_status):
        current = self.model_order
        if new_status == current:
            expected = "ignored"
        elif new_status in PIPELINE[current]:
            expected = "changed"
        else:
            expected = "rejected"

        try:
            self.order.set_status(new_status)
            outcome = "ignored" if new_status == current else "changed"
        except InvalidOrderStatus:
            outcome = "rejected"

        assert outcome == expected, f"order {current} -> {new_status}: {outcome}, expected {expected}"

        if expected == "changed":
            self.model_order = new_status
            self.model_changes += 1
            cascaded = CASCADE.get(new_status)
            if cascaded is not None:
                self.model_lines = [
                    cascaded if cascaded in LINE_PIPELINE[s] else s for s in self.model_lines
                ]

    @rule(index=st.integers(0, NUM_LINES - 1), new_status=st.sampled_from(ALL_LINE_STATUSES))
    def change_line_status(self, index, new_status):
        current = self.model_lines[index]
        if new_status == current:
            expected = "ignored"
        elif new_status in LINE_PIPELINE[current]:
            expected = "changed"
        else:
            expected = "rejected"

        try:
            self.fresh_line(index).set_status(new_status)
            outcome = "ignored" if new_status == current else "changed"
        except InvalidLineStatus:
            outcome = "rejected"

        assert outcome == expected, f"line {index} {current} -> {new_status}: {outcome}, expected {expected}"

        if expected == "changed":
            self.model_lines[index] = new_status

    @invariant()
    def oscar_matches_model(self):
        if not hasattr(self, "order"):  # before initialisation
            return
        self.order.refresh_from_db()
        assert self.order.status == self.model_order
        assert [self.fresh_line(i).status for i in range(NUM_LINES)] == self.model_lines
        assert self.order.status_changes.count() == self.model_changes


def test_rs_random_sequences_match_model(oscar_model):
    run_state_machine_as_test(
        OrderStateMachine,
        settings=settings(
            max_examples=100,
            stateful_step_count=20,
            deadline=None,
            suppress_health_check=[HealthCheck.too_slow],
        ),
    )
