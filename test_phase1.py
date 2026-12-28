import os
import sys


def main() -> None:
    # 1. Verify all 4 dependencies import without errors
    print("[1/4] Testing dependency imports...")
    import google.genai as genai
    import duckduckgo_search
    import gradio
    import dotenv

    print(
        f"  PASS: Imported google.genai, duckduckgo_search, gradio ({gradio.__version__}), dotenv"
    )

    # 2. Verify GEMINI_API_KEY loads from .env
    print("[2/4] Loading GEMINI_API_KEY from .env...")
    dotenv.load_dotenv(override=True)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_api_key_here":
        raise RuntimeError(
            "GEMINI_API_KEY is missing or still set to placeholder in .env"
        )
    print(f"  PASS: GEMINI_API_KEY loaded (length={len(api_key)})")

    # 3. Verify live Gemini API call (gemini-2.5-flash is deprecated for new users; use gemini-3.5-flash-lite)
    model_name = "gemini-3.5-flash-lite"
    print(f"[3/4] Running live Gemini API call ({model_name})...")
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model_name,
        contents="Reply with a short one-sentence confirmation that the API connection works.",
    )
    text = (response.text or "").strip()
    if not text:
        raise RuntimeError("Gemini API returned an empty response")
    print(f"  PASS: Gemini responded: {text}")

    # 4. Verify live DuckDuckGo search query
    print('[4/4] Running live DuckDuckGo search ("blender discount Nigeria")...')
    with duckduckgo_search.DDGS() as ddgs:
        results = list(ddgs.text("blender discount Nigeria", max_results=3))
    if not results:
        raise RuntimeError("DuckDuckGo search returned no results")

    first = results[0]
    title = (first.get("title") or "").strip()
    url = (first.get("href") or first.get("url") or "").strip()
    if not title or not url:
        raise RuntimeError(f"First DuckDuckGo result missing title or URL: {first}")

    print(f"  PASS: Returned {len(results)} result(s). Top result:")
    print(f"        Title: {title}")
    print(f"        URL:   {url}")

    print("\nALL 4 PHASE 1 CHECKS PASSED!")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nFAIL: {exc}", file=sys.stderr)
        sys.exit(1)
