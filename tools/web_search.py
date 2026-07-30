from ddgs import DDGS

def web_search(query: str, max_results: int = 5) -> str:
    """
    Searches the web for a query and returns short text snippets.
    Used by the agent to gather real facts/examples for slide content.
    """
    results = DDGS().text(query, max_results=max_results)

    if not results:
        return "No results found."

    formatted = []
    for r in results:
        title = r.get("title", "")
        body = r.get("body", "")
        formatted.append(f"- {title}: {body}")

    return "\n".join(formatted)