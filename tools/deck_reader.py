import os
from pptx import Presentation

OUTPUT_PATH = "output/presentation.pptx"


def read_deck() -> str:
    """
    Reads the current presentation and returns a plain-text transcript of
    every slide: title, body text, and speaker notes.

    Used by the agent to inspect its own output — this is what powers the
    anti-pattern critique (checking for generic AI-style bullets) and the
    anticipated-questions generation, since both require the agent to
    actually re-read what it produced instead of just remembering what it
    intended to write.
    """
    if not os.path.exists(OUTPUT_PATH):
        return "No presentation exists yet."

    prs = Presentation(OUTPUT_PATH)

    if len(prs.slides) == 0:
        return "The presentation has no slides yet."

    transcript = []
    for i, slide in enumerate(prs.slides, start=1):
        lines = [f"--- Slide {i} ---"]

        for shape in slide.shapes:
            if shape.has_text_frame and shape.text_frame.text.strip():
                lines.append(shape.text_frame.text.strip())

        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                lines.append(f"[Speaker notes: {notes}]")

        transcript.append("\n".join(lines))

    return "\n\n".join(transcript)