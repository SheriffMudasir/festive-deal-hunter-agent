"""End-to-end verification tests for Phase 3 Gemini agent loop in agent.py."""

import re
import sys

from agent import run_agent


def test_live_deal_search() -> None:
    print("[1/2] Testing Live Deal Search scenario...")
    prompt = "Find festive deals on electric kettles in Nigeria under 30,000 Naira"
    result = run_agent(prompt)

    assert isinstance(result, dict), "run_agent must return a dict"
    assert result["error"] is None, f"Unexpected agent error: {result['error']}"

    trace = result["tool_trace"]
    assert len(trace) >= 1, f"Expected non-empty tool_trace, got: {trace}"

    tools_called = [entry["tool"] for entry in trace]
    assert "search_festive_deals" in tools_called, (
        f"Expected search_festive_deals in tool_trace, got: {tools_called}"
    )

    reply = result["reply"]
    assert reply and len(reply.strip()) > 0, "Expected non-empty reply"

    urls = re.findall(r"https?://[^\s\)\]>\"']+", reply)
    assert len(urls) >= 1, f"Expected at least one real http URL in reply:\n{reply}"

    print(f"  PASS: Tools triggered: {tools_called}")
    for entry in trace:
        print(f"    Step {entry['step']} -> {entry['tool']}({entry['args']}) => {entry['result_summary']}")
    print(f"  PASS: Found {len(urls)} URL(s) in reply (e.g., {urls[0]})")
    print(f"  Reply preview:\n{reply[:400]}...\n")


def test_math_and_reality_check() -> None:
    print("[2/2] Testing Math + Reality Check scenario...")
    prompt = (
        "A store is selling a 20,000mAh power bank for 18,500 Naira, claiming it was "
        "30,000 Naira. Other stores sell it for 24,000, 26,000, and 25,000 Naira. "
        "My budget is 20,000 Naira. Is this a genuine deal?"
    )
    result = run_agent(prompt)

    assert isinstance(result, dict), "run_agent must return a dict"
    assert result["error"] is None, f"Unexpected agent error: {result['error']}"

    trace = result["tool_trace"]
    tools_called = [entry["tool"] for entry in trace]
    assert "calculate_savings" in tools_called, (
        f"Expected calculate_savings in tool_trace, got: {tools_called}"
    )
    assert "verify_deal_reality" in tools_called, (
        f"Expected verify_deal_reality in tool_trace, got: {tools_called}"
    )

    reply = result["reply"]
    assert reply and len(reply.strip()) > 0, "Expected non-empty reply"
    assert "genuine deal" in reply.lower(), (
        f"Expected 'Genuine Deal' verdict in reply:\n{reply}"
    )
    # 30,000 - 18,500 = 11,500 (38.33% off)
    has_savings_mention = any(
        token in reply for token in ("11,500", "11500", "38.33", "38.3")
    )
    assert has_savings_mention, (
        f"Expected calculated savings/discount (11,500 / 38.33%) in reply:\n{reply}"
    )

    print(f"  PASS: Tools triggered: {tools_called}")
    for entry in trace:
        print(f"    Step {entry['step']} -> {entry['tool']}({entry['args']}) => {entry['result_summary']}")
    print(f"  Reply preview:\n{reply[:400]}...\n")


def main() -> None:
    test_live_deal_search()
    test_math_and_reality_check()
    print("ALL PHASE 3 TESTS PASSED!")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nFAIL: {exc}", file=sys.stderr)
        sys.exit(1)
