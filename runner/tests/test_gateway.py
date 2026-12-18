"""Gateway contract tests with a fake Control Worker and a fake provider (no network, no money)."""
from akif.gateway import PollResult, run_operation


class FakeControl:
    def __init__(self, begin):
        self.begin = begin
        self.calls = []

    def call(self, path, payload=None):
        self.calls.append(path)
        if path == "/api/ops/begin":
            return self.begin
        return {"ok": True}


class FakeProvider:
    name = "fake"

    def __init__(self, polls=None, submit_error=None):
        self.submits = 0
        self.polls = list(polls or [PollResult("SUCCEEDED", output=b"x", actual={"AZN": 0.1})])
        self.submit_error = submit_error

    def submit(self, params):
        self.submits += 1
        if self.submit_error:
            raise self.submit_error
        return "req-1"

    def poll(self, request_id):
        return self.polls.pop(0)


def run(ctl, prov):
    return run_operation(ctl, prov, key="k", kind="clip", month="2026-12", params={}, store=lambda out: "asset-1", poll_every=0)


def test_happy_path_order():
    ctl, prov = FakeControl({"action": "run", "op_id": "op1"}), FakeProvider()
    out = run(ctl, prov)
    assert out.action == "done" and out.asset_id == "asset-1" and prov.submits == 1
    assert ctl.calls == ["/api/ops/begin", "/api/ops/submitting", "/api/ops/submitted", "/api/ops/succeed"]


def test_cached_result_is_never_paid_again():
    ctl, prov = FakeControl({"action": "cached", "op_id": "op1", "result_asset_id": "a"}), FakeProvider()
    assert run(ctl, prov).action == "cached" and prov.submits == 0


def test_poll_after_crash_does_not_resubmit():
    ctl, prov = FakeControl({"action": "poll", "op_id": "op1", "provider_request_id": "req-9"}), FakeProvider()
    assert run(ctl, prov).action == "done" and prov.submits == 0


def test_paused_budget_does_not_call_provider():
    ctl, prov = FakeControl({"action": "paused", "op_id": "op1", "approval_token": "t"}), FakeProvider()
    assert run(ctl, prov).action == "paused" and prov.submits == 0


def test_submit_exception_goes_to_reconciliation():
    ctl, prov = FakeControl({"action": "run", "op_id": "op1"}), FakeProvider(submit_error=TimeoutError("cut"))
    assert run(ctl, prov).action == "needs_human"
    assert ctl.calls[-1] == "/api/ops/fail"


def test_unknown_state_leaves_request_for_next_runner():
    ctl, prov = FakeControl({"action": "run", "op_id": "op1"}), FakeProvider(polls=[PollResult("UNKNOWN")])
    out = run(ctl, prov)
    assert out.action == "wait" and "/api/ops/succeed" not in ctl.calls and "/api/ops/fail" not in ctl.calls
