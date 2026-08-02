# Presentation Agent

An AI agent that builds a complete `.pptx` presentation end-to-end, using Gemini's function-calling API. Given a topic and a target number of slides, it researches real facts, writes speaker notes explaining every term and claim, fetches real icons and illustrations, builds the slides with varied layouts, reviews its own finished deck and revises any weak slides, and finishes by generating a "Questions to Prepare For" slide.

This was built for a homework assignment on AI agents: the goal was to design something that reflects a real problem (AI-generated presentations that all look alike, and that their own creators don't fully understand), not just wire up a generic demo.

## How it works

The agent follows a reason → act → observe → repeat loop:

1. You give it a topic and a target slide count.
2. Gemini decides what to do next and requests a tool call (e.g. search the web, fetch an icon, write a slide).
3. Python executes that tool and returns the result to Gemini.
4. Gemini reasons over the result and decides the next step.
5. Once all content slides are built, Gemini calls `read_deck` to review its own work, checks each slide against an anti-pattern checklist (generic bullets, cliché headers, repeated layouts, no concrete details), and calls `revise_slide` on any slide that needs fixing — genuinely rewriting it in place, not just noting that it should.
6. It adds a final "Questions to Prepare For" slide based on the finished deck, then confirms it's done.

## Tools

- **`web_search`** — searches the web (via a free, keyless search library) for real facts, numbers, and examples, so slide content is specific rather than generic.
- **`get_icon`** — searches the free Iconify API for a colorful icon matching a keyword, downloads it, converts it to a transparent PNG, and caches it locally. Tries multiple candidate icons and skips any that fail to render, since some third-party SVGs trigger a rendering bug in the underlying conversion library.
- **`get_illustration`** — matches a keyword against a small locally curated folder of unDraw illustrations (no live search API exists for this asset type), converts it to a transparent PNG, and caches it locally. Used for one larger "feature" illustration on relevant slides.
- **`write_slide`** — adds a new slide's content to the deck. Supports three layouts (`bullets`, `stat_callout`, `two_column`), applies a consistent visual theme, and places icons/illustrations. Defensive by design: infers a layout and falls back to available content if the model's arguments are incomplete or malformed.
- **`revise_slide`** — replaces an existing slide's content in place, by its slide number, without disturbing any other slide. This is what makes the agent's self-critique step real rather than cosmetic: after reviewing the deck, it can actually fix a weak slide instead of just noting that it should.
- **`read_deck`** — reads the entire deck back as plain text so the agent can review its own work.

## Frontend

A simple Streamlit web UI (`app.py`) sits on top of the agent — enter a topic and slide count, watch it work, download the finished `.pptx`. It's a thin wrapper: all the actual logic still lives in `agent.py` and `tools/`, the frontend just calls into it and displays the results. The visual design deliberately echoes the same accent color and title-bar treatment used in the generated decks themselves.

## Project structure

```
presentation-agent/
├── agent.py                  # the reasoning loop + tool schemas + system prompt
├── main.py                   # CLI entry point
├── app.py                    # Streamlit web UI entry point
├── .streamlit/
│   └── config.toml           # base Streamlit theme (colors, font)
├── tools/
│   ├── web_search.py
│   ├── icon_search.py
│   ├── illustration_search.py
│   ├── slide_writer.py       # write_slide + revise_slide, deck build/rebuild logic
│   └── deck_reader.py
├── assets/
│   └── illustrations/         # curated unDraw SVGs
│       # icons_cache/ and illustrations_cache/ are generated at runtime
│       # and are NOT committed; they regenerate automatically
├── output/                    # generated .pptx lands here
├── requirements.txt
├── .env                       # holds your Gemini API key
└── .gitignore
```

## Setup

**1. Clone this repo and enter the folder**

```bash
git clone <your-repo-url>
cd presentation-agent
```

**2. Create and activate a virtual environment**

```bash
python -m venv venv
venv\Scripts\activate
```

(On Mac/Linux: `source venv/bin/activate`)

**3. Install dependencies**

```bash
pip install -r requirements.txt
```

**4. Get a free Gemini API key**
Go to [ai.google.dev](https://ai.google.dev), sign in, and create an API key (no credit card required). Then create a file named `.env` in the project root containing:

```
GEMINI_API_KEY=your-key-here
```

**5. Illustrations**
A curated set of unDraw SVGs is already included in `assets/illustrations/`. To add more, download additional SVGs from [undraw.co](https://undraw.co) into that same folder — the agent matches keywords against filenames and falls back to any available illustration if there's no close match, so exact renaming isn't required.

## Run it

**Command line:**

```bash
python main.py
```

You'll be prompted for a topic and a number of content slides.

**Web UI:**

```bash
streamlit run app.py
```

(If `streamlit` isn't recognized as a command, use `python -m streamlit run app.py` instead.)

Either way, the finished presentation is saved to `output/presentation.pptx`.

**Note:** the free Gemini tier is rate-limited. The agent automatically retries on rate limits and on occasional transient API/response errors — this may briefly pause generation, which is expected.

**Note on the web UI specifically:** Streamlit only auto-reloads changes to `app.py` itself. If you edit `agent.py` or anything in `tools/`, fully stop the server (`Ctrl+C`) and restart it with `streamlit run app.py` for the changes to take effect.

## Design notes

A few deliberate choices worth knowing about if you're reading the code:

- Tool arguments from the model aren't trusted blindly — `write_slide`/`revise_slide` infer a layout if one isn't provided, fall back to `notes` content if expected fields are missing, and known model quirks (like substituting the JSON-Schema term `uniqueItems` for the actual `bullets` field) are corrected before the tool runs.
- The deck is rebuilt from a Python-side list of slide specs on every `write_slide`/`revise_slide` call, rather than being opened and mutated in place. This came out of a real bug: `python-pptx`'s slide deletion leaves an orphaned internal part behind, which caused a later slide to silently collide with an existing one's filename inside the `.pptx` and duplicate its content. Rebuilding from a clean list on every change sidesteps that entirely, at the cost of a small amount of redundant work per call.
- Speaker-note attachment is wrapped defensively, since `python-pptx` can intermittently fail to initialize a slide's notes placeholder — handled with a warning instead of a crash.
- Large illustrations are only used on `bullets`/`stat_callout` slides, not `two_column`, since two-column slides are already full of text in both columns.
- Generated cache files (`icons_cache/`, `illustrations_cache/`) and the output `.pptx` are excluded from version control since they're fully reproducible at runtime — only the small curated illustration source set is committed.
