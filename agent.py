"""Gemini native tool-calling agent loop for the Festive Deal-Hunter Agent."""

import json
import os
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types

from tools import calculate_savings, search_festive_deals, verify_deal_reality

MODEL_NAME = "gemini-3.5-flash-lite"
MAX_STEPS = 6

SYSTEM_INSTRUCTION = """You are the Festive Deal-Hunter Agent, a sharp, practical shopping assistant helping shoppers in Nigeria find genuine festive discounts and avoid fake "marked-up" promos.

Follow these strict operating rules:
1. Live Search First: Always call `search_festive_deals` before recommending any product, store, or festive offer. Never recommend products or store listings from memory.
2. Zero Fabrication: Never fabricate prices, discount percentages, stock status, or URLs. Only cite clickable links and details returned by `search_festive_deals` or explicitly provided by the user.
3. Tool-Backed Math & Verification: Whenever the user provides prices (original price, sale price, budget, or comparable prices) OR whenever explicit prices appear in search snippets, ALWAYS call `calculate_savings` and/or `verify_deal_reality` instead of doing mental math.
4. Clear, Grounded Markdown Output:
   - Present deal recommendations cleanly in Markdown with clickable links (`[Listing Title](URL)`).
   - Include price, savings amount, discount percentage, and budget fit whenever verified by tools.
   - Include a clear **Deal Reality Check** label for each evaluated deal using one of:
     - `Genuine Deal`
     - `Average Price`
     - `Likely Inflated`
     - `Price Not Listed in Snippet` (when search snippets do not show an exact price to verify)
   - If a snippet does not list a price, state that clearly and advise the shopper to click the link to check the live price before buying.
"""

TOOL_FUNCTIONS: dict[str, Any] = {
    "search_festive_deals": search_festive_deals,
    "calculate_savings": calculate_savings,
    "verify_deal_reality": verify_deal_reality,
}

TOOLS = [search_festive_deals, calculate_savings, verify_deal_reality]


def _extract_text_content(content: Any) -> str:
    """Safely normalize chat history content (str or structured blocks) to plain text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        chunks: list[str] = []
        for item in content:
            if isinstance(item, str):
                chunks.append(item)
            elif isinstance(item, dict) and "text" in item:
                chunks.append(str(item["text"]))
        return "\n".join(c for c in chunks if c)
    return str(content or "")


def _build_initial_contents(
    user_message: str,
    chat_history: list[dict] | None = None,
) -> list[types.Content]:
    """Convert optional chat history and the current user message into Gemini Content objects."""
    contents: list[types.Content] = []
    for turn in chat_history or []:
        role = str(turn.get("role", "")).strip().lower()
        text = _extract_text_content(turn.get("content", "")).strip()
        if not text:
            continue
        gemini_role = "model" if role in ("assistant", "model") else "user"
        contents.append(
            types.Content(
                role=gemini_role,
                parts=[types.Part.from_text(text=text)],
            )
        )

    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=user_message.strip())],
        )
    )
    return contents


def _summarize_tool_result(tool_name: str, result: dict[str, Any]) -> str:
    """Produce a concise summary string for logging a tool execution in tool_trace."""
    if not isinstance(result, dict):
        return str(result)[:200]

    if result.get("error"):
        return f"Error: {result['error']}"

    if tool_name == "search_festive_deals":
        count = result.get("count", 0)
        query_used = result.get("query_used", "")
        return f"Found {count} deal(s) using query: {query_used}"

    if tool_name == "calculate_savings":
        saved = result.get("amount_saved")
        pct = result.get("discount_percent")
        actual = result.get("is_actual_discount")
        within = result.get("within_budget")
        rem = result.get("remaining_budget")
        budget_part = (
            f", within_budget={within} (remaining={rem})" if within is not None else ""
        )
        return f"Saved {saved} ({pct}%), is_actual_discount={actual}{budget_part}"

    if tool_name == "verify_deal_reality":
        verdict = result.get("verdict")
        pct = result.get("percent_vs_market")
        avg = result.get("market_average")
        return f"Verdict: {verdict} ({pct}% vs market avg {avg})"

    return json.dumps(result, default=str)[:200]


def _extract_response_text(response: Any) -> str:
    """Extract final text from a GenerateContentResponse safely."""
    try:
        if response.text:
            return response.text.strip()
    except Exception:
        pass

    parts_text: list[str] = []
    candidates = getattr(response, "candidates", None) or []
    if candidates:
        content = getattr(candidates[0], "content", None)
        for part in getattr(content, "parts", None) or []:
            text = getattr(part, "text", None)
            if text:
                parts_text.append(text)
    return "\n".join(parts_text).strip()


def run_agent(
    user_message: str,
    chat_history: list[dict] | None = None,
) -> dict:
    """Run the Festive Deal-Hunter Agent with explicit Gemini tool calling.

    Args:
        user_message: The user's shopping request or deal-checking question.
        chat_history: Optional list of prior messages as
            `{"role": "user" | "assistant", "content": str}` dictionaries.

    Returns:
        A dictionary containing:
            - reply (str): Final Markdown response from the agent.
            - tool_trace (list[dict]): Ordered log of tool executions, each with
              `{"step", "tool", "args", "result_summary"}`.
            - error (str | None): Error message if an unrecoverable error occurred,
              otherwise None.
    """
    tool_trace: list[dict[str, Any]] = []

    if not user_message or not user_message.strip():
        return {
            "reply": "",
            "tool_trace": tool_trace,
            "error": "user_message must be a non-empty string.",
        }

    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_api_key_here":
        return {
            "reply": "",
            "tool_trace": tool_trace,
            "error": "GEMINI_API_KEY is missing or still a placeholder in .env.",
        }

    try:
        client = genai.Client(api_key=api_key)
        contents = _build_initial_contents(user_message, chat_history)

        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            tools=TOOLS,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                disable=True
            ),
            temperature=0.2,
        )

        for step in range(1, MAX_STEPS + 1):
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=contents,
                config=config,
            )

            function_calls = list(response.function_calls or [])
            if not function_calls:
                reply = _extract_response_text(response)
                if not reply:
                    return {
                        "reply": "",
                        "tool_trace": tool_trace,
                        "error": "Model returned an empty response.",
                    }
                return {
                    "reply": reply,
                    "tool_trace": tool_trace,
                    "error": None,
                }

            # Append the model's tool-call content directly to preserve call metadata/signatures
            candidates = getattr(response, "candidates", None) or []
            if candidates and candidates[0].content:
                contents.append(candidates[0].content)

            function_response_parts: list[types.Part] = []
            for call in function_calls:
                tool_name = call.name
                tool_args = dict(call.args) if call.args else {}
                fn = TOOL_FUNCTIONS.get(tool_name)

                if fn is None:
                    tool_result: dict[str, Any] = {
                        "error": f"Unknown tool requested: {tool_name}"
                    }
                else:
                    try:
                        raw_result = fn(**tool_args)
                        tool_result = (
                            raw_result
                            if isinstance(raw_result, dict)
                            else {"result": raw_result}
                        )
                    except Exception as tool_exc:
                        tool_result = {"error": f"Tool execution error: {tool_exc}"}

                tool_trace.append(
                    {
                        "step": step,
                        "tool": tool_name,
                        "args": tool_args,
                        "result_summary": _summarize_tool_result(tool_name, tool_result),
                    }
                )

                call_id = getattr(call, "id", None)
                if call_id is not None:
                    try:
                        fr_part = types.Part.from_function_response(
                            name=tool_name,
                            response=tool_result,
                            id=call_id,
                        )
                    except TypeError:
                        try:
                            fr_part = types.Part(
                                function_response=types.FunctionResponse(
                                    id=call_id,
                                    name=tool_name,
                                    response=tool_result,
                                )
                            )
                        except Exception:
                            fr_part = types.Part.from_function_response(
                                name=tool_name,
                                response=tool_result,
                            )
                else:
                    fr_part = types.Part.from_function_response(
                        name=tool_name,
                        response=tool_result,
                    )

                function_response_parts.append(fr_part)

            contents.append(
                types.Content(role="user", parts=function_response_parts)
            )

        # Max tool steps reached: request a final synthesis without tools
        final_config = types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.2,
        )
        final_response = client.models.generate_content(
            model=MODEL_NAME,
            contents=contents,
            config=final_config,
        )
        final_reply = _extract_response_text(final_response)
        if not final_reply:
            return {
                "reply": "",
                "tool_trace": tool_trace,
                "error": f"Reached max_steps ({MAX_STEPS}) without a final text response.",
            }
        return {
            "reply": final_reply,
            "tool_trace": tool_trace,
            "error": None,
        }

    except Exception as exc:
        return {
            "reply": "",
            "tool_trace": tool_trace,
            "error": f"Agent execution failed: {exc}",
        }
