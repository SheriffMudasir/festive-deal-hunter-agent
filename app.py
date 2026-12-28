"""Gradio 6.x web interface for the Festive Deal-Hunter Agent."""

import json
from typing import Any

import gradio as gr

from agent import run_agent

try:
    import spaces

    @spaces.GPU
    def _zerogpu_startup_check():
        return None
except ImportError:
    pass

PRESET_PROMPTS = [
    (
        "1. Electric Kettles < ₦30k",
        "Find festive deals on electric kettles in Nigeria under 30,000 Naira",
    ),
    (
        "2. Power Bank Reality Check",
        (
            "A store is selling a 20,000mAh power bank for 18,500 Naira "
            "(was 30,000 Naira). Other stores sell it for 24,000, 26,000, "
            "and 25,000 Naira. My budget is 20,000 Naira. Is this a genuine deal?"
        ),
    ),
    (
        "3. Non-Stick Cookware Sets",
        "Search for discounted non-stick cookware sets in Nigeria",
    ),
]

DEFAULT_TRACE_MD = (
    "*Send a message or click a preset above to inspect the agent's live tool calls.*"
)

THEME = gr.themes.Soft(
    primary_hue="emerald",
    secondary_hue="amber",
)

CUSTOM_CSS = """
.app-header {
    margin-bottom: 0.5rem;
}
.preset-row button {
    font-size: 0.9rem;
}
"""


def format_tool_trace(tool_trace: list[dict[str, Any]] | None) -> str:
    """Format the latest turn's tool_trace into clean Markdown for display."""
    if not tool_trace:
        return "No tools were called on this turn."

    lines = [f"### Latest Turn — {len(tool_trace)} Tool Call(s)\n"]
    for idx, entry in enumerate(tool_trace, start=1):
        step = entry.get("step", idx)
        tool_name = entry.get("tool", "unknown_tool")
        args = entry.get("args", {})
        summary = entry.get("result_summary", "")

        try:
            args_str = json.dumps(args, ensure_ascii=False)
        except Exception:
            args_str = str(args)

        lines.append(f"**Step {step} — `{tool_name}`**")
        lines.append(f"- **Arguments:** `{args_str}`")
        lines.append(f"- **Result:** {summary}\n")

    return "\n".join(lines).strip()


def handle_chat(
    user_message: str,
    history: list[dict[str, Any]] | None,
) -> tuple[str, list[dict[str, Any]], str]:
    """Process a user chat turn, invoke run_agent, and return updated UI state.

    Args:
        user_message: The text submitted by the user (or preset button).
        history: Existing Gradio chatbot history as a list of role/content dicts.

    Returns:
        Tuple of (cleared_input_text, updated_history, formatted_tool_trace_markdown).
    """
    prior_history = list(history or [])
    cleaned_message = (user_message or "").strip()

    if not cleaned_message:
        return "", prior_history, DEFAULT_TRACE_MD

    try:
        result = run_agent(cleaned_message, chat_history=prior_history)
        tool_trace = result.get("tool_trace") or []
        trace_md = format_tool_trace(tool_trace)

        error = result.get("error")
        if error is not None:
            assistant_reply = (
                "⚠️ **Something went wrong while checking deals:**\n\n"
                f"`{error}`\n\n"
                "Please try again in a moment."
            )
        else:
            assistant_reply = (result.get("reply") or "").strip()
            if not assistant_reply:
                assistant_reply = (
                    "I could not generate a response for that request. "
                    "Please try rephrasing with a specific product or price."
                )
    except Exception as exc:
        trace_md = "No tools were called on this turn."
        assistant_reply = (
            "⚠️ **Unexpected UI error:**\n\n"
            f"`{exc}`\n\n"
            "Please try again."
        )

    updated_history = prior_history + [
        {"role": "user", "content": cleaned_message},
        {"role": "assistant", "content": assistant_reply},
    ]
    return "", updated_history, trace_md


def clear_chat() -> tuple[str, list[dict[str, Any]], str]:
    """Reset the input box, conversation history, and tool trace panel."""
    return "", [], DEFAULT_TRACE_MD


with gr.Blocks(title="Festive Deal-Hunter Agent 🎅") as demo:
    gr.Markdown(
        "# Festive Deal-Hunter Agent 🎅\n"
        "Searches live Nigerian deals, computes real Naira savings, and runs a "
        "**Deal Reality Check** to separate genuine festive discounts from inflated promos.",
        elem_classes=["app-header"],
    )

    with gr.Row():
        with gr.Column(scale=3):
            chatbot = gr.Chatbot(
                label="Deal-Hunter Chat",
                height=480,
                placeholder="Ask for festive deals in Nigeria or paste prices to verify if a discount is genuine.",
                buttons=["copy"],
            )

            with gr.Row():
                msg_input = gr.Textbox(
                    placeholder="e.g., Find festive deals on electric kettles in Nigeria under 30,000 Naira...",
                    show_label=False,
                    scale=5,
                    lines=1,
                )
                send_btn = gr.Button("Send", variant="primary", scale=1)
                clear_btn = gr.Button("Clear", variant="secondary", scale=1)

            gr.Markdown("**Quick Judge Presets (One-Click Demo):**")
            with gr.Row(elem_classes=["preset-row"]):
                preset_buttons: list[tuple[gr.Button, str]] = []
                for label, prompt_text in PRESET_PROMPTS:
                    btn = gr.Button(label, variant="secondary")
                    preset_buttons.append((btn, prompt_text))

        with gr.Column(scale=2):
            with gr.Accordion("Agent Tool Trace (Live Decisions)", open=True):
                tool_trace_md = gr.Markdown(value=DEFAULT_TRACE_MD)

    # Wire Enter key and Send button
    msg_input.submit(
        fn=handle_chat,
        inputs=[msg_input, chatbot],
        outputs=[msg_input, chatbot, tool_trace_md],
    )
    send_btn.click(
        fn=handle_chat,
        inputs=[msg_input, chatbot],
        outputs=[msg_input, chatbot, tool_trace_md],
    )
    clear_btn.click(
        fn=clear_chat,
        inputs=None,
        outputs=[msg_input, chatbot, tool_trace_md],
    )

    # Wire 3 one-click presets: populate input then immediately invoke handle_chat
    for btn, prompt_text in preset_buttons:
        btn.click(
            fn=lambda text=prompt_text: text,
            inputs=None,
            outputs=msg_input,
        ).then(
            fn=handle_chat,
            inputs=[msg_input, chatbot],
            outputs=[msg_input, chatbot, tool_trace_md],
        )


if __name__ == "__main__":
    demo.launch(theme=THEME, css=CUSTOM_CSS)
