"""Verification tests for Phase 4 Gradio UI in app.py."""

import subprocess
import sys
import time
import urllib.error
import urllib.request

import gradio as gr


def test_import_and_exports() -> object:
    print("[1/4] Testing app.py import and exports...")
    import app

    assert hasattr(app, "demo"), "app.py must expose module-level `demo`"
    assert isinstance(app.demo, gr.Blocks), f"Expected gr.Blocks, got {type(app.demo)}"
    assert hasattr(app, "handle_chat") and callable(app.handle_chat), (
        "app.py must expose callable `handle_chat`"
    )
    print("  PASS: app.py imported cleanly; `demo` (gr.Blocks) and `handle_chat` verified.")
    return app


def test_empty_input_safety(app_module: object) -> None:
    print("[2/4] Testing empty-input safety...")
    cleared, updated_history, trace_md = app_module.handle_chat("   ", [])
    assert cleared == "", f"Expected empty input string, got: {cleared!r}"
    assert updated_history == [], f"Expected unchanged empty history, got: {updated_history}"
    assert isinstance(trace_md, str) and len(trace_md.strip()) > 0
    print("  PASS: Empty/whitespace input handled safely without calling the API.")


def test_handler_end_to_end(app_module: object) -> None:
    print("[3/4] Testing end-to-end UI handler with Preset 2...")
    preset_prompt = app_module.PRESET_PROMPTS[1][1]
    cleared, updated_history, trace_md = app_module.handle_chat(preset_prompt, [])

    assert cleared == "", f"Expected cleared input box, got: {cleared!r}"
    assert isinstance(updated_history, list) and len(updated_history) == 2, (
        f"Expected 2 chat messages, got: {updated_history}"
    )
    assert updated_history[0]["role"] == "user"
    assert updated_history[1]["role"] == "assistant"

    reply = updated_history[1]["content"]
    assert isinstance(reply, str) and len(reply.strip()) > 0, "Assistant reply must be non-empty"
    assert "Something went wrong" not in reply, f"Handler returned error reply:\n{reply}"

    known_tools = ("search_festive_deals", "calculate_savings", "verify_deal_reality")
    assert any(tool in trace_md for tool in known_tools), (
        f"Expected formatted tool trace to mention at least one tool name:\n{trace_md}"
    )
    print("  PASS: Assistant replied and tool trace formatted cleanly.")
    print(f"  Tool Trace preview:\n{trace_md[:350]}...")
    print(f"  Reply preview:\n{reply[:250]}...")


def test_live_server_startup() -> None:
    print("[4/4] Testing live Gradio server startup on http://127.0.0.1:7860...")
    proc = subprocess.Popen(
        [sys.executable, "app.py"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    url = "http://127.0.0.1:7860"
    status_code = None
    last_err = None
    deadline = time.time() + 30

    try:
        while time.time() < deadline:
            if proc.poll() is not None:
                stdout, stderr = proc.communicate(timeout=5)
                raise RuntimeError(
                    f"app.py exited prematurely with code {proc.returncode}.\n"
                    f"STDOUT:\n{stdout}\nSTDERR:\n{stderr}"
                )
            try:
                with urllib.request.urlopen(url, timeout=3) as resp:
                    status_code = resp.status
                    if status_code == 200:
                        break
            except (urllib.error.URLError, ConnectionError, TimeoutError) as exc:
                last_err = exc
                time.sleep(0.75)

        assert status_code == 200, (
            f"Server did not respond with HTTP 200 within 30s (last error: {last_err})"
        )
        print(f"  PASS: {url} responded with HTTP {status_code}.")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
        print("  PASS: Gradio server subprocess terminated cleanly.")


def main() -> None:
    app_module = test_import_and_exports()
    test_empty_input_safety(app_module)
    test_handler_end_to_end(app_module)
    test_live_server_startup()
    print("\nALL 4 PHASE 4 TESTS PASSED!")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nFAIL: {exc}", file=sys.stderr)
        sys.exit(1)
