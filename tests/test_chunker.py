from app.models.document import Block, Document, Page
from app.rag.chunker import chunk_text


def block(text, page, top, bold=False, size=11):
    return Block(type="text", text=text, page=page, bbox=(0, top, 100, top + 12), font_size=size, is_bold=bold)


def test_chunks_remember_their_pages():
    document = Document(title="", author="", pages=[
        Page(1, [block("Intro", 1, 0, bold=True), block("First page text.", 1, 15)]),
        Page(2, [block("Details", 2, 0, bold=True), block("Second page text.", 2, 15)]),
    ])

    chunks = chunk_text(document)

    assert [c.pages for c in chunks] == [[1], [2]]
    assert "First page text." in chunks[0].text


def test_chunk_spanning_two_pages_lists_both():
    document = Document(title="", author="", pages=[
        Page(1, [block("The paragraph starts here", 1, 700)]),
        Page(2, [block("and continues on the next page.", 2, 5)]),
    ])

    chunks = chunk_text(document)

    assert len(chunks) == 1
    assert chunks[0].pages == [1, 2]
