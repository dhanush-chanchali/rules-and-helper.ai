"""Reading PDFs other than the official one."""
import pymupdf
import pytest

from app.ingestion.extract import UnreadablePdf, extract


def make_pdf(path, lines):
    doc = pymupdf.open()
    page = doc.new_page()
    y = 80
    for text, size, font in lines:
        page.insert_text((60, y), text, fontsize=size, fontname=font)
        y += size * 2.5
    doc.save(path)
    return path


def test_unknown_layout_keeps_sections(tmp_path, settings):
    pdf = make_pdf(tmp_path / "a.pdf", [
        ("1. Borrowing", 16, "hebo"), ("Students may borrow up to 6 books for 21 days at a time.", 10, "helv"),
        ("2. Late returns", 16, "hebo"), ("The fine for a late book is 5 rupees for each day.", 10, "helv")])
    units = extract(pdf, settings.tables_path).units
    assert [(u.section, "6 books" in u.text) for u in units] == [("1. Borrowing", True), ("2. Late returns", False)]


def test_changed_rule_in_a_new_klh_pdf_is_read(tmp_path, settings):
    doc = pymupdf.open(settings.pdf_path)
    page = doc[10]
    page.add_redact_annot(page.search_for("85%")[0], "80%", fontsize=9)  # the minimum attendance rule
    page.apply_redactions(images=0)
    doc.save(tmp_path / "new.pdf")
    text = " ".join(u.text for u in extract(tmp_path / "new.pdf", settings.tables_path).units if u.rects[0][0] == 11)
    assert "Minimum Attendance: 80%" in text and "Minimum Attendance: 85%" not in text


def test_unusable_files_are_explained(tmp_path, settings):
    fake = tmp_path / "fake.pdf"
    fake.write_text("hello")
    with pytest.raises(UnreadablePdf):
        extract(fake, settings.tables_path)
    locked = tmp_path / "locked.pdf"
    pymupdf.open(settings.pdf_path).save(locked, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="a", owner_pw="b")
    with pytest.raises(UnreadablePdf, match="password"):
        extract(locked, settings.tables_path)
