from types import SimpleNamespace as NS

import pytest

from observatory import ask


@pytest.mark.parametrize("question,tool,phrase", [
    ("Did the oat drink promotion work?", "get_product_report", "so it worked"),
    ("Did the berries promo work?", "get_product_report", "inconclusive"),
    ("Any unusual weeks?", "get_anomalies", "Sourdough Loaf 800g, w/c 14 Sep"),
    ("Which products are growing fastest?", "compare_products", "Fastest growing"),
    ("What kinds of customers do we have?", "get_customer_segments", "Family weekly shop"),
    ("repeat rate for sourdough", "get_product_report", "two or more different weeks"),
    ("penetration of plant based mince", "get_product_report", "Plant-based Mince 400g"),
])
def test_offline_router(question, tool, phrase):
    r = ask.ask(question, offline=True)
    assert r.mode == "offline"
    assert tool in [t["tool"] for t in r.trace]
    assert phrase in r.answer
    assert r.ungrounded_numbers == []


def test_offline_router_without_a_match_offers_help():
    r = ask.ask("hello there", offline=True)
    assert "Try:" in r.answer


def test_grounding_check_flags_invented_numbers():
    trace = [{"tool": "get_product_report", "result": {"lift": 36.5, "units": 7012, "week": "14 Sep"}}]
    assert ask.ungrounded_numbers("Uplift was +36.5% on 7,012 units in w/c 14 Sep.", trace) == []
    assert ask.ungrounded_numbers("Uplift was 48% on 7,012 units.", trace) == ["48"]
    assert ask.ungrounded_numbers("Over 13 weeks, 3 promotions.", trace) == []      # small counts are allowed


class FakeClient:
    """Plays back a scripted Claude conversation: one tool call, then a final answer."""
    def __init__(self):
        self.calls = 0
        self.messages = self

    def create(self, **kw):
        self.calls += 1
        if self.calls == 1:
            return NS(content=[NS(type="tool_use", id="t1", name="get_product_report", input={"product_id": "berry"})])
        result = kw["messages"][-1]["content"][0]["content"]
        assert "uplift_95ci_pct" in result                # the tool result went back to the model
        return NS(content=[NS(type="text", text="The berry promotion was inconclusive; its interval spans zero.")])


def test_agent_loop_with_fake_client_is_stored_with_its_trace():
    r = ask.ask("Did the berry promotion work?", agent=ask.AskAgent(client=FakeClient(), model="test-model"))
    assert r.mode == "claude" and r.model == "test-model"
    assert [t["tool"] for t in r.trace] == ["get_product_report"]
    assert r.trace[0]["result"]["name"] == "Frozen Mixed Berries 500g"
    assert ask.history(1)[0].id == r.id


def test_tools_report_bad_input_instead_of_crashing():
    assert "error" in ask.run_tool("get_product_report", {"product_id": "caviar"})
    assert "error" in ask.run_tool("compare_products", {"metric": "vibes"})
    assert "error" in ask.run_tool("drop_tables", {})
