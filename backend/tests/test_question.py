from app.generation.prompts import attendance_comparison
from app.retrieval.spelling import Speller


def test_misspelled_words_are_matched_to_the_document(chunks):
    speller = Speller([c.search_text for c in chunks], {"curfew", "write"})
    assert speller.correct("wat is min attendence?") == "what is minimum attendance?"
    assert speller.correct("MOOC credits") == "MOOC credits"
    assert speller.correct("hostel curfew for KLEF, 78%") == "hostel curfew for KLEF, 78%"


def test_attendance_is_compared_with_the_minimum_in_the_passages(chunks):
    rules = [c for c in chunks if 11 in c.pages]
    assert "NOT meet" in (note := attendance_comparison("My attendance is 76%", rules)) and "within the 10%" in note
    assert "MORE than the 10%" in attendance_comparison("Can I write with 72% attendance?", rules)
    assert "MEETS" in attendance_comparison("I have 85% attendance", rules)
    assert attendance_comparison("I scored 50% in the exam. What attendance do I need?", rules) == ""
