from app.retrieval.highlight import example_rules


def test_examples_start_with_attendance_and_are_on_different_pages(chunks):
    rules = example_rules(chunks)
    assert rules[0][0].pages == [11] and rules[0][1].startswith("Minimum Attendance: 85%")
    pages = [c.pages[0] for c, _ in rules]
    assert len(rules) == 6 and len(set(pages)) == 6
    assert all(line in c.text for c, line in rules)


def test_no_examples_without_rules(chunks):
    assert example_rules([c for c in chunks if c.pages == [1]]) == []
