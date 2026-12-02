from app.models.document import Chunk
from app.rag.citations import extract_citations, format_passages, page_label, strip_citations

CHUNKS = [Chunk("Paris is the capital of France.", [3]), Chunk("Tokyo is the capital of Japan.", [4, 5])]


def test_page_labels():
    assert page_label([3]) == "page 3"
    assert page_label([4, 5]) == "pages 4, 5"
    assert page_label([]) == "unknown page"


def test_passages_are_numbered_and_labelled():
    text = format_passages(CHUNKS)

    assert text.startswith("[1] (page 3)\nParis is the capital of France.")
    assert "[2] (pages 4, 5)\nTokyo" in text


def test_extract_returns_only_cited_passages_in_order_of_mention():
    sources = extract_citations("Tokyo is in Japan [2]. Paris is in France [1].", CHUNKS)

    assert [s["id"] for s in sources] == [2, 1]
    assert sources[0]["pages"] == [4, 5]
    assert sources[1]["text"].startswith("Paris")


def test_extract_handles_adjacent_and_grouped_markers():
    assert [s["id"] for s in extract_citations("Both [1][2].", CHUNKS)] == [1, 2]
    assert [s["id"] for s in extract_citations("Both [2, 1].", CHUNKS)] == [2, 1]


def test_extract_ignores_invented_numbers_and_duplicates():
    sources = extract_citations("Said [1] and again [1] and nonsense [9] [0].", CHUNKS)

    assert [s["id"] for s in sources] == [1]


def test_no_citations_means_no_sources():
    assert extract_citations("I couldn't find that information in the document.", CHUNKS) == []


def test_long_passages_are_shortened():
    long_chunk = [Chunk("x" * 2000, [1])]

    text = extract_citations("[1]", long_chunk)[0]["text"]

    assert len(text) <= 601 and text.endswith("…")


def test_strip_citations_cleans_up_spacing():
    assert strip_citations("Paris is the capital [1]. It is in France [2][3].") == "Paris is the capital. It is in France."
