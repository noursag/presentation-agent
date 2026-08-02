import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

from tools.web_search import web_search
from tools.icon_search import get_icon
from tools.slide_writer import write_slide
from tools.deck_reader import read_deck
import time
from google.genai import errors
import inspect
from tools.illustration_search import get_illustration
from tools.slide_writer import write_slide, revise_slide

_recent_icon_paths = []  # tracks real icon file paths successfully fetched this run

def _fix_icon_paths(kwargs):
    icons = kwargs.get("icons")
    if not icons:
        return kwargs
    fixed = []
    used = set()
    for icon in icons:
        path = icon.get("path")
        if path and os.path.exists(path):
            fixed.append(icon)
            used.add(path)
        else:
            candidate = next((p for p in reversed(_recent_icon_paths) if p not in used), None)
            if candidate:
                icon = dict(icon)
                icon["path"] = candidate
                fixed.append(icon)
                used.add(candidate)
    kwargs["icons"] = fixed
    return kwargs

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

TOOL_MAP = {
    "web_search": web_search,
    "get_icon": get_icon,
    "write_slide": write_slide,
    "read_deck": read_deck,
    "get_illustration": get_illustration,
    "revise_slide": revise_slide,
}

TOOLS = [
    types.Tool(function_declarations=[
        types.FunctionDeclaration(
            name="web_search",
            description="Searches the web for real facts, examples, or numbers about a topic. Use this to get specific content instead of generic statements.",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "query": {"type": "STRING", "description": "The search query"},
                },
                "required": ["query"],
            },
        ),
        types.FunctionDeclaration(
            name="get_icon",
            description="Fetches a real icon image matching a keyword/concept, to visually place on a slide.",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "keyword": {"type": "STRING", "description": "The concept the icon should represent, e.g. 'dna', 'ethics', 'teamwork'"},
                },
                "required": ["keyword"],
            },
        ),
        types.FunctionDeclaration(
            name="write_slide",
            description="Adds one slide to the presentation using a specific layout.",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "layout": {"type": "STRING", "enum": ["bullets", "stat_callout", "two_column"]},
                    "title": {"type": "STRING"},
                    "bullets": {"type": "ARRAY", "items": {"type": "STRING"}},
                    "stat_number": {"type": "STRING"},
                    "stat_label": {"type": "STRING"},
                    "left_content": {"type": "STRING"},
                    "right_content": {"type": "STRING"},
                    "notes": {"type": "STRING", "description": "Speaker notes fully explaining every term/claim on this slide"},
                    "icons": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "path": {"type": "STRING"},
                                "position": {"type": "STRING", "enum": ["top_right", "top_left", "bottom_right", "bottom_left"]},
                            },
                        },
                    },
                },
                "required": ["title", "notes"],
            },
        ),
        types.FunctionDeclaration(
            name="read_deck",
            description="Reads back every slide currently in the presentation (titles, content, notes), so you can review your own work before finishing.",
            parameters={"type": "OBJECT", "properties": {}},
        ),
        types.FunctionDeclaration(
            name="get_illustration",
            description="Fetches a curated large feature illustration matching a broad theme (e.g. 'teamwork', 'data', 'idea', 'science'). Use this only once, for a single opening or closing slide — not on every slide.",
            parameters={
               "type": "OBJECT",
               "properties": {
                  "keyword": {"type": "STRING", "description": "Broad theme, e.g. 'science', 'idea', 'teamwork', 'growth', 'technology', 'questions', 'security', 'writing'"},
                },
               "required": ["keyword"],
            },
        ),
        types.FunctionDeclaration(
            name="revise_slide",
            description="Replaces an existing slide's content in place (same position in the deck), by its slide number as shown by read_deck. Use this after reviewing the deck to fix any slide that has generic bullets, a cliché header, no real content, or repeats a layout too many times in a row.",
            parameters={
               "type": "OBJECT",
               "properties": {
                  "slide_number": {"type": "INTEGER", "description": "The 1-indexed slide number to replace, as shown by read_deck"},
                  "layout": {"type": "STRING", "enum": ["bullets", "stat_callout", "two_column"]},
                  "title": {"type": "STRING"},
                  "bullets": {"type": "ARRAY", "items": {"type": "STRING"}},
                  "stat_number": {"type": "STRING"},
                  "stat_label": {"type": "STRING"},
                  "left_content": {"type": "STRING"},
                  "right_content": {"type": "STRING"},
                  "notes": {"type": "STRING"},
                  "icons": {
                    "type": "ARRAY",
                    "items": {
                     "type": "OBJECT",
                     "properties": {
                        "path": {"type": "STRING"},
                        "position": {"type": "STRING", "enum": ["top_right", "top_left", "bottom_right", "bottom_left"]},
                        "size": {"type": "STRING", "enum": ["large"]},
                     },
                    },
                  },
                },
               "required": ["slide_number", "title", "notes"],
            },
        ),
    ])
]

SYSTEM_PROMPT = """You are a presentation-building agent. Given a topic and a target slide count, you build a complete, polished .pptx presentation.

YOUR PROCESS:
1. Use web_search to gather specific, real facts, numbers, and examples about the topic. Do not rely on generic knowledge alone.
2. Build exactly the requested number of content slides using write_slide. Vary the layout across slides (bullets, stat_callout, two_column) — do not use the same layout for every slide.You must always include the content field matching the layout (bullets for bullets layout, etc.) — never omit it
3. For each slide, use get_icon to fetch 1-2 relevant icons and pass their file paths into write_slide's icons argument.
4. For every slide, write thorough speaker notes that explain every term and claim on that slide in plain language, as if teaching someone who has never seen it before.
5. After building all content slides, call read_deck to review your own work.
6. After building all content slides, call read_deck to review your own work. For each slide, check it against these anti-patterns:
   - Every slide having exactly the same number of generic one-line bullets
   - Headers that are cliché phrases like "Introduction" or "Conclusion" with no specific content
   - Bullets that just restate the title instead of adding real information
   - No concrete numbers, sources, or examples anywhere
   - Three or more consecutive slides using the same layout
   If any slide trips one of these, call revise_slide with that slide's number and improved content. You may revise more than one slide if needed. Do not revise a slide that's already strong just to make a change.
7. As your final slide, add one more slide (layout: bullets) titled "Questions to Prepare For" listing 4-6 specific questions an instructor might ask about this content, based on what's actually in the deck.
8. Once the final slide is added, reply with plain text confirming the presentation is complete. Do not call any more functions after that.
For every slide with layout 'bullets' or 'stat_callout', call get_illustration with a keyword matching that slide's specific topic, and add it to write_slide's icons argument as {"path": <path returned>, "size": "large"}. Vary the keyword per slide so illustrations differ across the deck where possible. For layout 'two_column', do NOT use a large illustration — those slides are already full of text in both columns; use a small regular icon instead (no "size" field, just "position").
stat_callout is only for short numbers or short phrases like a year or percentage — never use it for formulas, equations, or full sentences


Be specific and concrete. Avoid generic AI-sounding phrasing at all costs.
"""

ARGUMENT_ALIASES = {
    "write_slide": {"uniqueItems": "bullets", "items": "bullets", "points": "bullets"},
    "revise_slide": {"uniqueItems": "bullets", "items": "bullets", "points": "bullets"},
}

def _normalize_args(fn_name, kwargs):
    aliases = ARGUMENT_ALIASES.get(fn_name, {})
    normalized = dict(kwargs)
    for wrong_key, correct_key in aliases.items():
        if wrong_key in normalized and correct_key not in normalized:
            normalized[correct_key] = normalized.pop(wrong_key)
    return normalized

def _call_tool_safely(fn, kwargs, fn_name=None):
    valid_params = set(inspect.signature(fn).parameters.keys())
    filtered = {k: v for k, v in kwargs.items() if k in valid_params}
    dropped = set(kwargs.keys()) - valid_params
    if dropped:
        print(f"[Warning: ignored unexpected argument(s) from model: {dropped}]")
    result = fn(**filtered)
    if fn_name == "get_icon" and isinstance(result, str) and os.path.exists(result):
        _recent_icon_paths.append(result)
    return result

def _send_with_retry(chat, message, max_retries=5):
    """
    Sends a message to Gemini, automatically retrying on failures instead
    of crashing the whole run. This covers both rate-limit errors (429)
    and occasional malformed/empty responses from the API itself, which
    the SDK sometimes fails to parse cleanly — both are usually transient
    and succeed on a retry a few seconds later.
    """
    for attempt in range(max_retries):
        try:
            response = chat.send_message(message)
            # Defensive check: make sure the response actually has usable
            # content before returning it, instead of trusting it blindly
            if not response.candidates or not response.candidates[0].content.parts:
                raise ValueError("Empty or malformed response from the API")
            return response
        except errors.ClientError as e:
            if e.code == 429:
                wait_time = 20
                print(f"[Rate limit hit — waiting {wait_time}s before retrying (attempt {attempt + 1}/{max_retries})]")
                time.sleep(wait_time)
            else:
                raise
        except Exception as e:
            wait_time = 5
            print(f"[Transient API error ({e}) — retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})]")
            time.sleep(wait_time)

    raise RuntimeError("Gave up after repeated errors from the Gemini API. Try again in a minute.")

def run_agent(topic: str, num_slides: int):
    chat = client.chats.create(
        model="gemini-3.5-flash-lite",
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=TOOLS,
        ),
    )

    message = f"Topic: {topic}\nTarget number of content slides: {num_slides} (not counting the final questions slide)."

    while True:
        response = _send_with_retry(chat, message)
        part = response.candidates[0].content.parts[0]

        if part.function_call:
            fn_name = part.function_call.name
            fn_args = dict(part.function_call.args)

            print(f"\n[Agent is calling: {fn_name}({fn_args})]")

            fn_args = _normalize_args(fn_name, fn_args)
            if fn_name == "write_slide":
                fn_args = _fix_icon_paths(fn_args)
            result = _call_tool_safely(TOOL_MAP[fn_name], fn_args, fn_name=fn_name)

            print(f"[Result: {str(result)[:200]}]")

            # Send the function's result back to Gemini as the next message
            message = types.Part.from_function_response(
                name=fn_name,
                response={"result": result},
            )
        else:
            print("\n[Agent finished]")
            print(response.text)
            break