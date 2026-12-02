"""Helpers for numbered passages and [n] citation markers.

The prompt shows the model numbered passages ("[1] (page 3) ..."). The model
cites them as [1] or [2][3]. After the answer comes back we read those markers
and return only the passages that were actually cited.
"""
import re

_MARKER = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
MAX_SOURCE_CHARS = 600


def page_label(pages):
    if not pages:
        return "unknown page"
    if len(pages) == 1:
        return f"page {pages[0]}"
    return "pages " + ", ".join(str(page) for page in pages)


def format_passages(chunks):
    """Numbered passages for the prompt, each labelled with its page(s)."""
    return "\n\n".join(
        f"[{number}] ({page_label(chunk.pages)})\n{chunk.text}"
        for number, chunk in enumerate(chunks, start=1)
    )


def _shorten(text):
    if len(text) <= MAX_SOURCE_CHARS:
        return text
    return text[:MAX_SOURCE_CHARS].rstrip() + "…"


def extract_citations(answer, chunks):
    """Sources the answer cites, in order of first mention. Numbers that do not
    match a passage (the model invented them) are ignored."""
    cited = []
    for match in _MARKER.finditer(answer):
        for part in match.group(1).split(","):
            number = int(part)
            if 1 <= number <= len(chunks) and number not in cited:
                cited.append(number)

    return [
        {
            "id": number,
            "pages": chunks[number - 1].pages,
            "text": _shorten(chunks[number - 1].text),
        }
        for number in cited
    ]


def strip_citations(text):
    """Remove [n] markers. Used on earlier answers in the chat history, because
    their numbers refer to passages that are not in the current prompt."""
    text = _MARKER.sub("", text)
    text = re.sub(r"[ \t]+([.,;:!?])", r"\1", text)
    return re.sub(r"[ \t]{2,}", " ", text)
