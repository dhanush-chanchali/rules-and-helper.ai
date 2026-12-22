import pytest

from app.core.config import Settings
from app.generation import validation
from app.generation.assistant import Assistant
from app.generation.prompts import NOT_FOUND, UNAVAILABLE_MESSAGE, grade_comparison
from app.generation.providers import ProviderError, create_provider
from app.models.schemas import Chunk, Segment
from app.retrieval.retriever import Hit, split_question
from app.retrieval.spelling import Speller


def chunk(n: int, text: str) -> Chunk:
    return Chunk(id=f"c{n}", section=f"Section {n}", text=text, order=n, segments=[Segment(page=n, bbox=(0, 0, 1, 1))])


CHUNKS = [chunk(1, "Limit is 30 credits."), chunk(2, "Summer limit is 12 credits.")]


class FakeIndex:
    @staticmethod
    def printed_pages(pages):
        return [p + 1 for p in pages]


class FakeRetriever:
    speller = Speller([], set())

    index = FakeIndex()

    def __init__(self, chunks):
        self.chunks = chunks

    def search(self, question):
        return [Hit(c, 1.0) for c in self.chunks]


class FakeProvider:
    name = model = "fake"

    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def stream(self, messages):
        self.calls.append(messages)
        yield self.replies.pop(0)

    def check(self):
        return None


def assistant(provider, chunks=CHUNKS):
    return Assistant(FakeRetriever(chunks), provider, Settings())


def test_citations_are_renumbered_and_invented_ones_removed():
    text, cited, invalid = validation.renumber("Twelve [2]. Thirty [1, 2]. Bogus [9].", CHUNKS)
    assert text == "Twelve [1]. Thirty [2][1]. Bogus ."
    assert [c.id for c in cited] == ["c2", "c1"] and invalid == 1


def test_unsupported_numbers_are_detected():
    assert validation.unsupported_numbers("Up to 45 credits [1]", "I have 78%", CHUNKS[:1]) == ["45"]
    assert validation.unsupported_numbers("78% is fine, limit 30.0 [1]", "I have 78%", CHUNKS[:1]) == []


def test_answer_uses_chunk_metadata_for_its_source():
    r = assistant(FakeProvider("**Answer** The limit is 30 [1].")).ask("What is the limit?")
    assert r.answered and r.citations[0].section == "Section 1"
    assert r.citations[0].pdf_pages == [1] and r.citations[0].printed_pages == [2]


def test_bad_answer_is_retried_once():
    provider = FakeProvider("The limit is 99 [1].", "The limit is 30 [1].")
    r = assistant(provider).ask("What is the limit?")
    assert "30" in r.answer and not r.warnings and len(provider.calls) == 2


def test_refusal_and_uncited_answers_become_the_standard_message():
    for replies in ([NOT_FOUND], ["No sources here.", "Still none."]):
        r = assistant(FakeProvider(*replies)).ask("What is the curfew?")
        assert not r.answered and r.answer == UNAVAILABLE_MESSAGE and not r.citations


def test_llm_is_not_called_without_evidence():
    provider = FakeProvider()
    assert not assistant(provider, []).ask("What is the curfew?").answered
    assert provider.calls == []


def test_follow_up_is_rewritten_before_retrieval():
    provider = FakeProvider("The limit is 30 [1].", "What is the summer limit?", "It is 12 [2].")
    a = assistant(provider)
    first = a.ask("What is the limit?")
    assert a.ask("And in summer?", first.conversation_id).search_query == "What is the summer limit?"


def test_compound_questions_are_split():
    parts = split_question("Can I change my branch? Who is eligible, and from which semester does it apply?")
    assert "from which semester does it apply" in parts


def test_missing_api_key_is_reported():
    provider = create_provider(Settings(_env_file=None, llm_provider="gemini", llm_api_key=""))
    with pytest.raises(ProviderError, match="LLM_API_KEY"):
        list(provider.stream([]))


def test_missing_citations_are_added_only_when_a_passage_supports_the_sentence():
    source = [chunk(1, "Fees are separate."), chunk(2, "Students need 85% attendance for course promotion.")]
    good = validation.attribute("Students need 85% attendance for promotion.", "", source)
    assert good == "Students need 85% attendance for promotion [2]."
    assert "[" not in validation.attribute("Students need 95% attendance for promotion.", "", source)


def test_a_wrong_number_beside_a_real_citation_is_still_reported():
    source = [chunk(1, "Students need 85% attendance for course promotion.")]
    text = validation.attribute("Students need 95% attendance for promotion [1].", "", source)
    assert validation.unsupported_numbers(text, "", source) == ["95"]


def test_evidence_step_is_hidden_from_the_student():
    a = assistant(FakeProvider("**Evidence**\n[1] Limit is 30 credits.\n**Answer**\nThe limit is 30 [1]."))
    events = list(a.stream("What is the limit?"))
    shown = "".join(d for e, d in events if e == "token")
    assert "Evidence" not in shown and "Evidence" not in events[-1][1].answer


def test_empty_conditions_part_is_removed():
    assert validation.visible_part("**Answer**\n- Yes [1].\n\n**Conditions / Exceptions**\n- None.").strip() == "**Answer**\n- Yes [1]."
    kept = "**Answer**\n- Yes [1].\n\n**Conditions / Exceptions**\n- None of the seats is guaranteed [1].\n- Fee applies [1]."
    assert validation.visible_part(kept) == kept


def test_invented_and_repeated_conditions_are_removed():
    source = [chunk(1, "Copying in the exam: expulsion and a fine of Rs. 1000. Outsiders are handed to the police.")]
    text = ("**Answer**\n- Copying in the exam means expulsion and a fine of Rs. 1000 [1].\n\n**Conditions / Exceptions**\n"
            "- The fine is decided by the examination authorities [1].\n- Copying means expulsion [1].\n- Outsiders are handed to the police [1].")
    kept = validation.filter_conditions(text, source)
    assert "authorities" not in kept and "Copying means" not in kept and "Outsiders" in kept


def test_correct_arithmetic_is_accepted_and_wrong_arithmetic_is_not():
    source = [chunk(1, "A lecture hour is 1 credit. A practical hour is 0.5 credits.")]
    question = "3 lecture hours and 2 practical hours?"
    assert validation.unsupported_numbers("3 + (2 × 0.5) = 4 credits", question, source) == []
    assert validation.unsupported_numbers("3 + (2 × 0.5) = 7 credits", question, source) == ["7"]
    spoken = "3 lectures give 3 credits. 2 practicals give 1 credit. Therefore it is worth {} credits."
    assert validation.unsupported_numbers(spoken.format(4), question, source) == []
    assert validation.unsupported_numbers(spoken.format(6), question, source) == ["6"]


def test_answer_that_only_says_not_stated_counts_as_refusal():
    assert validation.is_refusal("**Answer**\n- The exact amount is not specified [1].\n\n**Conditions / Exceptions**\n- X [1].")
    assert not validation.is_refusal("**Answer**\n- The fee applies [1].\n- The amount is not specified [1].")


def test_grade_comparison_is_derived_from_the_table():
    table = chunk(1, "Letter Grade: C | Grade Point: 5\nLetter Grade: B+ | Grade Point: 7\nLetter Grade: F | Grade Point: 0")
    assert "grade C MEETS any condition asking for a grade lower than B+" in grade_comparison("I got a C in a course", [table])
    assert "grade B+ does NOT meet a condition asking for a grade lower than C" in grade_comparison("I got a B+ in maths", [table])
    assert grade_comparison("What is a course handout?", [table]) == ""


def test_false_grade_comparisons_are_caught():
    table = [chunk(1, "Letter Grade: C | Grade Point: 5\nLetter Grade: B+ | Grade Point: 7")]
    assert "C is lower than B+" in validation.false_grade_claims("your grade is a 'C', which is not lower than 'B+' [1].", table)[0]
    assert validation.false_grade_claims("Your 'C' is lower than 'B+'. B+ is higher than C.", table) == []


def test_details_dropped_from_a_quoted_rule_are_added_verbatim():
    rule = "Permission by the Head Librarian is possible for urgent cases with a signed letter."
    source = [chunk(1, "Opening hours vary.\n" + rule)]
    raw = f"**Evidence**\n- [1] {rule}\n\n**Answer**\n- "
    short = "**Answer**\n- Permission is possible for urgent cases [1]."
    assert f"Full rule: “{rule}” [1]" in validation.add_omitted_rules(short, raw, source)
    full = f"**Answer**\n- {rule} [1]"
    assert validation.add_omitted_rules(full, raw, source) == full


def test_a_question_about_money_needs_an_amount():
    assert validation.lacks_amount("How much is the condonation fee in rupees?", "Students will be levied a fee [1].")
    assert not validation.lacks_amount("How much is the fine for copying?", "The fine is Rs. 1000 [1].")
    assert not validation.lacks_amount("How much attendance do I need?", "You need 85% [1].")
