"""Pre-flight deployment verification tests for Phase 5."""

import os
import re
import sys
from pathlib import Path

import gradio as gr
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent
DEPLOYABLE_FILES = [
    "app.py",
    "agent.py",
    "tools.py",
    "requirements.txt",
    "README.md",
]
REQUIRED_FILES = DEPLOYABLE_FILES + [".gitignore"]


def test_required_files_present() -> None:
    print("[1/4] Checking required files exist and are non-empty...")
    for filename in REQUIRED_FILES:
        path = ROOT / filename
        assert path.is_file(), f"Missing required file: {filename}"
        size = path.stat().st_size
        assert size > 0, f"Required file is empty: {filename}"
    print(f"  PASS: All {len(REQUIRED_FILES)} required files exist and are non-empty.")


def test_hf_spaces_frontmatter() -> None:
    print("[2/4] Validating Hugging Face Spaces YAML frontmatter in README.md...")
    content = (ROOT / "README.md").read_text(encoding="utf-8")
    lines = content.splitlines()
    assert len(lines) >= 5 and lines[0].strip() == "---", (
        "README.md must start with '---' YAML frontmatter delimiter."
    )

    closing_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            closing_idx = idx
            break
    assert closing_idx is not None, "README.md YAML frontmatter is missing closing '---'."

    frontmatter = "\n".join(lines[1:closing_idx])
    assert re.search(r"^sdk:\s*gradio\s*$", frontmatter, re.MULTILINE), (
        "Frontmatter must contain 'sdk: gradio'."
    )
    assert re.search(r"^app_file:\s*app\.py\s*$", frontmatter, re.MULTILINE), (
        "Frontmatter must contain 'app_file: app.py'."
    )
    sdk_ver_match = re.search(r"^sdk_version:\s*([^\s]+)\s*$", frontmatter, re.MULTILINE)
    assert sdk_ver_match is not None, "Frontmatter must contain 'sdk_version:'."

    declared_version = sdk_ver_match.group(1)
    installed_version = gr.__version__
    assert declared_version == installed_version, (
        f"README.md sdk_version ({declared_version}) != installed gradio ({installed_version})"
    )
    print(
        f"  PASS: Valid YAML frontmatter found (sdk: gradio, sdk_version: {declared_version}, app_file: app.py)."
    )


def test_secret_leak_scan() -> None:
    print("[3/4] Running secret leak scan on deployable files and .gitignore...")
    env_path = ROOT / ".env"
    actual_key = ""
    if env_path.is_file():
        env_vals = dotenv_values(env_path)
        candidate = str(env_vals.get("GEMINI_API_KEY") or "").strip()
        if candidate and candidate != "your_api_key_here":
            actual_key = candidate
    if not actual_key:
        candidate = os.getenv("GEMINI_API_KEY", "").strip()
        if candidate and candidate != "your_api_key_here":
            actual_key = candidate

    for filename in DEPLOYABLE_FILES:
        text = (ROOT / filename).read_text(encoding="utf-8")
        assert "AIza" not in text, f"Potential hardcoded Google API key prefix ('AIza') found in {filename}!"
        if actual_key:
            assert actual_key not in text, f"Actual GEMINI_API_KEY value leaked into {filename}!"

    gitignore_lines = [
        line.strip()
        for line in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    ]
    assert ".env" in gitignore_lines, ".env must be listed in .gitignore!"
    print("  PASS: Zero hardcoded secrets found in deployable files; .env is ignored in .gitignore.")


def test_final_smoke_check() -> None:
    print("[4/4] Running final smoke check on app.handle_chat...")
    import app

    prompt = (
        "A blender is on festive promo for 22,000 Naira (down from 30,000 Naira). "
        "Other stores sell it for 28,000 and 30,000 Naira. My budget is 25,000 Naira. "
        "Is it a genuine deal?"
    )
    cleared, updated_history, trace_md = app.handle_chat(prompt, [])

    assert cleared == "", f"Expected cleared input box, got: {cleared!r}"
    assert len(updated_history) == 2, f"Expected 2 chat messages, got: {len(updated_history)}"
    reply = updated_history[1]["content"]
    assert reply and len(reply.strip()) > 0, "Expected non-empty assistant reply"
    assert "Something went wrong" not in reply and "Unexpected UI error" not in reply, (
        f"Smoke check returned an error reply:\n{reply}"
    )
    assert any(
        tool in trace_md
        for tool in ("calculate_savings", "verify_deal_reality", "search_festive_deals")
    ), f"Expected tool call in trace_md:\n{trace_md}"

    print("  PASS: app imported cleanly and handle_chat completed with zero errors.")
    print(f"  Reply preview: {reply[:200].replace(chr(10), ' ')}...")


def main() -> None:
    test_required_files_present()
    test_hf_spaces_frontmatter()
    test_secret_leak_scan()
    test_final_smoke_check()
    print("\nALL 4 PHASE 5 PRE-FLIGHT CHECKS PASSED!")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nFAIL: {exc}", file=sys.stderr)
        sys.exit(1)
