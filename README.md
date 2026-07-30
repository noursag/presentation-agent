# Presentation Agent

An AI agent that builds a complete `.pptx` presentation end-to-end, using Gemini's function-calling API. Given a topic and a target number of slides, it researches real facts, writes speaker notes explaining every term and claim, fetches real icons and illustrations, builds the slides with varied layouts, and finishes by reading back its own deck to generate a "Questions to Prepare For" slide.

This was built for a homework assignment on AI agents: the goal was to design something that reflects a real problem (AI-generated presentations that all look alike, and that their own creators don't fully understand), not just wire up a generic demo.

## How it works

The agent follows a reason → act → observe → repeat loop:

1. You give it a topic and a target slide count.
2. Gemini decides what to do next and requests a tool call (e.g. search the web, fetch an icon, write a slide).
3. Python executes that tool and returns the result to Gemini.
4. Gemini reasons over the result and decides the next step.
5. This repeats until Gemini has built all the slides, read back the finished deck, added a review-questions slide, and confirms it's done.

## Tools

- **`web_search`** — searches the web (via a free, keyless search library) for real facts, numbers, and examples, so slide content is specific rather than generic.
- **`get_icon`** — searches the free Iconify API for a colorful icon matching a keyword, downloads it, converts it to a transparent PNG, and caches it locally.
- **`get_illustration`** — matches a keyword against a small locally curated folder of unDraw illustrations (no live search API exists for this asset type), converts it to a transparent PNG, and caches it locally. Used for one larger "feature" illustration per relevant slide.
- **`write_slide`** — builds one slide inside the `.pptx` file. Supports three layouts (`bullets`, `stat_callout`, `two_column`), applies a consistent visual theme (accent color, font, spacing), and places icons/illustrations.
- **`read_deck`** — reads the entire deck back as plain text so the agent can review its own work before finishing.

## Project structure

```
presentation-agent/
├── agent.py                  # the reasoning loop + tool schemas + system prompt
├── main.py                   # entry point, run this
├── tools/
│   ├── web_search.py
│   ├── icon_search.py
│   ├── illustration_search.py
│   ├── slide_writer.py
│   └── deck_reader.py
├── assets/
│   ├── illustrations/         # curated unDraw SVGs
│   ├── icons_cache/            # auto-created, downloaded icons cache here
│   └── illustrations_cache/    # auto-created, converted illustrations cache here
├── output/
│   └── presentation.pptx      # the generated deck lands here
├── requirements.txt
├── .env                       # holds  Gemini API key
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

**5. Add some unDraw illustrations (recommended)**
Go to [undraw.co](https://undraw.co), optionally set an accent color, and download a handful of SVGs (e.g. `teamwork`, `data`, `idea`, `technology`, `growth`, `security`, `education`). Put them directly in `assets/illustrations/`. The agent matches keywords against these filenames, and falls back to any available illustration if there's no exact match — so exact renaming isn't required.

## Run it

```bash
python main.py
```

You'll be prompted for a topic and a number of content slides. The agent will print each tool call as it works, and the finished presentation will be saved to `output/presentation.pptx`.

**Note:** the free Gemini tier is rate-limited. The agent automatically retries with a short wait if it hits a rate limit — this may occasionally pause generation for ~20 seconds, which is expected.

## Design notes

A few deliberate choices worth knowing about if you're reading the code:

- Tool arguments from the model aren't trusted blindly — `write_slide` infers a layout if one isn't provided, falls back to `notes` content if expected fields are missing, and known model quirks (like substituting the JSON-Schema term `uniqueItems` for the actual `bullets` field) are corrected before the tool runs.
- `get_icon` tries multiple candidate icons in order and skips any that fail to render, since some third-party SVGs trigger a rendering bug in the `svglib` library.
- Large illustrations are only used on `bullets`/`stat_callout` slides, not `two_column`, since two-column slides are already full of text in both columns.
