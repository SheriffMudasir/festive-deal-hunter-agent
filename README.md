---
title: Festive Deal-Hunter Agent
emoji: 🎅
colorFrom: red
colorTo: green
sdk: gradio
sdk_version: 6.34.0
app_file: app.py
pinned: false
---

# Festive Deal-Hunter Agent 🎅

## Project Overview
Built for the **3MTT DeepTech_Ready Data Santa Challenge (AI Agents & Chatbots Track)**, the **Festive Deal-Hunter Agent** helps shoppers in Nigeria discover live festive discounts and avoid inflated "fake" promo deals. Instead of relying on static memory or mental math, the agent searches live Nigerian e-commerce listings, computes deterministic Naira savings, and benchmarks listed sale prices against comparable market prices.

## Agentic Architecture
The application runs an explicit, bounded tool-calling loop (`max_steps = 6`) in `agent.py` powered by **`gemini-3.5-flash-lite`** via the `google-genai` SDK (`automatic_function_calling` disabled so every step is controlled and logged transparently).

The agent orchestrates 3 standalone Python tools defined in `tools.py`:
1. **`search_festive_deals`**: Queries DuckDuckGo (`duckduckgo-search`) for live Nigerian product offers—prioritizing stores such as `jumia.com.ng`, `konga.com`, and `slot.ng`, with automatic broader Nigeria shopping fallbacks and product-relevance filtering.
2. **`calculate_savings`**: Deterministically calculates `amount_saved`, `discount_percent`, `is_actual_discount`, and optional `within_budget` / `remaining_budget` fit in Naira.
3. **`verify_deal_reality`**: Computes the market mean, median, and percentage variance against comparable store prices to issue a grounded verdict.

## Key Feature — Deal Reality Check
Festive sales often inflate "original" prices to create the illusion of steep discounts. Every evaluated offer receives a clear **Deal Reality Check** label:
- **`Genuine Deal`** — Listed sale price is at least **10% below** the comparable market average.
- **`Average Price`** — Listed sale price falls within **±10%** of the comparable market average.
- **`Likely Inflated`** — Listed sale price is **more than 10% above** the comparable market average.
- **`Price Not Listed in Snippet`** — Used honestly when live search snippets do not display an exact price, preventing hallucinated numbers.

## How to Test
Use any of the **3 One-Click Judge Presets** right below the chat window:
1. **`Find festive deals on electric kettles in Nigeria under 30,000 Naira`** — Triggers live Nigerian store search and returns clickable links without fabricating missing snippet prices.
2. **`A store is selling a 20,000mAh power bank for 18,500 Naira (was 30,000 Naira). Other stores sell it for 24,000, 26,000, and 25,000 Naira. My budget is 20,000 Naira. Is this a genuine deal?`** — Triggers both `calculate_savings` and `verify_deal_reality` to verify a **Genuine Deal** within budget.
3. **`Search for discounted non-stick cookware sets in Nigeria`** — Demonstrates live multi-store deal discovery across Nigerian retailers.

While testing, inspect the collapsible **Agent Tool Trace (Live Decisions)** accordion beside the chat to see every tool step, JSON argument payload, and result summary in real time.

## Local Setup
```bash
# 1. Create and activate a virtual environment
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Set your Gemini API key (copy .env.example to .env and add your key)
# GEMINI_API_KEY=your_real_api_key

# 4. Launch the Gradio app
python app.py
```

## Deploying to Hugging Face Spaces
Upload only these **5 files** to a Gradio Space (keep `.env` and local `test_phase*.py` scripts strictly local):
- `app.py`
- `agent.py`
- `tools.py`
- `requirements.txt`
- `README.md`

Then add `GEMINI_API_KEY` under **Space Settings → Variables and secrets → New secret**.
