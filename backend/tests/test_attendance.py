from app.models.schemas import Chunk, Segment
from app.retrieval.attendance import attendance_limits


def test_limits_match_the_official_document(chunks):
    limits = attendance_limits(chunks)
    percent, source = limits["minimum"]
    assert percent == 85 and source.pages == [11]
    weights, source = limits["weights"]
    assert weights == {"Lecture": 100, "Practical": 50, "Skilling": 25} and source.pages == [3]
    assert limits["condonation"][0] == 10 and limits["condonation"][1].pages == [11]


def test_no_limit_is_assumed_when_the_document_has_none():
    chunk = Chunk(id="a", section="Library", text="Fines are 5% of the price.", order=0,
                  segments=[Segment(page=1, bbox=(0, 0, 1, 1))])
    assert attendance_limits([chunk]) is None
