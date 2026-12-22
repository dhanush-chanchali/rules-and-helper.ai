import io

import docx
import pytest

from app.generation.prompts import SYSTEM_PROMPT, answer_messages
from app.generation.summary import drop_unfinished, is_jumbled, keep_supported, split_parts, summarise
from app.ingestion.extract import UnreadablePdf, extract
from app.ingestion.word import word_to_pdf
from app.models.schemas import Chunk, Segment


def chunk(n, words, section="S"):
    return Chunk(id=f"c{n}", section=section, text=" ".join(["word"] * words), order=n,
                 segments=[Segment(page=n + 1, bbox=(0, 0, 1, 1))])


class FakeProvider:
    name = model = "fake"

    def stream(self, messages):
        yield "**Overview**\nShort.\n\n**Practice questions**\n1. Why?" if "notes" in messages[0]["content"] else "- **A:** text"


def test_word_file_keeps_headings_and_table_rows(tmp_path, settings):
    d = docx.Document()
    d.add_heading("Scheduling", 1)
    d.add_paragraph("A scheduler picks the next process to run on the CPU.")
    t = d.add_table(rows=2, cols=2)
    for cell, text in zip([c for r in t.rows for c in r.cells], ["Algorithm", "Problem", "FCFS", "Convoy effect"]):
        cell.text = text
    buffer = io.BytesIO()
    d.save(buffer)
    pdf, skipped = word_to_pdf(buffer.getvalue())
    (tmp_path / "a.pdf").write_bytes(pdf)
    units = extract(tmp_path / "a.pdf", settings.tables_path).units
    text = " ".join(u.text for u in units).replace("\ufb00", "ff")
    assert units[0].section == "Scheduling" and "Algorithm: FCFS | Problem: Convoy effect" in text and skipped == 0


def test_broken_word_file_is_explained():
    with pytest.raises(UnreadablePdf):
        word_to_pdf(b"PK\x03\x04 broken")


def test_parts_cover_every_passage_once():
    chunks = [chunk(n, 150, f"S{n // 5}") for n in range(60)]
    parts = split_parts(chunks)
    assert [c.id for p in parts for c in p] == [c.id for c in chunks] and len(parts) > 1


def test_summary_drops_numbers_the_document_does_not_contain():
    assert keep_supported("- Quantum is 10 ms\n- Quantum is 99 ms", "The quantum is 10 ms") == "- Quantum is 10 ms"


def test_jumbled_table_text_is_not_summarised():
    assert is_jumbled("FCFS No Convoy effect SJF Either Starvation Round Robin Yes Context switches")
    assert not is_jumbled("Algorithm: FCFS | Preemptive: No | Main problem: Convoy effect")
    assert not is_jumbled("Round Robin gives each process a fixed time quantum before moving on")


def test_cut_off_bullet_is_dropped():
    assert drop_unfinished("- **A:** Done.\n- **B:** A lecture is a formal") == "- **A:** Done."
    assert drop_unfinished("- **A:** Done.\n- **B:** Also done.") == "- **A:** Done.\n- **B:** Also done."


def test_summary_ends_with_overview_and_questions():
    events = list(summarise([chunk(0, 10)], FakeProvider()))
    assert events[-1][0] == "final" and events[-1][1]["questions"] == ["Why?"] and len(events[-1][1]["parts"]) == 1


def test_official_document_keeps_its_own_prompt():
    assert answer_messages("q", [])[0]["content"] == SYSTEM_PROMPT
