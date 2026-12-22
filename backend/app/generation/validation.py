"""Checks on the generated answer. Citations come from chunk metadata, never from the LLM."""
import ast
import operator
import re

from app.generation.prompts import ANSWER_HEADING, NOT_FOUND, grade_points
from app.models.schemas import Chunk

MARKER = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
NUMBER = re.compile(r"\d+(?:\.\d+)?")


NOT_STATED = re.compile(
    r"(?:document|passages?|regulations?)[^.]*(?:do|does) not (?:\w+ )?(?:provide|specify|state|mention|contain|cover|give|include|name)"
    r"|\bnot (?:\w+ )?(?:specified|stated|provided|mentioned|given|named|available|covered)\b", re.I)


def is_refusal(answer: str) -> bool:
    """True for the refusal code, or when every line of the answer says the document lacks it."""
    if NOT_FOUND in answer.upper().replace(" ", "_"):
        return True
    main = visible_part(answer).removeprefix(ANSWER_HEADING).split("**Conditions")[0]
    lines = [line for line in main.split("\n") if line.strip()]
    return bool(lines) and all(NOT_STATED.search(line) for line in lines)


def visible_part(raw: str) -> str:
    """Drop the evidence the model copies out before answering."""
    start = raw.find(ANSWER_HEADING)
    text = raw[start:] if start >= 0 else raw
    text = re.sub(r"(?m)^(\*\*[^*]+\*\*):[ \t]*$", r"\1", text)
    # Drop a conditions part that only says there are none.
    text = re.sub(r"\n\*\*Conditions[^\n]*\n\s*(?:[-*] )?(?:None|N/A|There are no|No (?:additional|further|other))[^\n]*\s*$", "", text)
    return re.sub(r"(?m)^(\s*[-*] )((?:\[\d+\])+) (.+)$", r"\1\3 \2", text)  # "- [1] Rule" -> "- Rule [1]"


def evidence_markers(raw: str) -> set[int]:
    before = raw[:max(raw.find(ANSWER_HEADING), 0)]
    return {int(n) for n in re.findall(r"\[(\d+)\]", normalise_markers(before))}


def normalise_markers(answer: str) -> str:
    """[1, 2] -> [1][2]"""
    return MARKER.sub(lambda m: "".join(f"[{n.strip()}]" for n in m[1].split(",")), answer)


def renumber(answer: str, chunks: list[Chunk]) -> tuple[str, list[Chunk], int]:
    """Drop markers with no matching passage and number the rest by first use."""
    order: list[int] = []
    invalid = 0

    def replace(match: re.Match) -> str:
        nonlocal invalid
        n = int(match[1])
        if not 1 <= n <= len(chunks):
            invalid += 1
            return ""
        if n not in order:
            order.append(n)
        return f"[{order.index(n) + 1}]"

    text = re.sub(r"\[(\d+)\]", replace, normalise_markers(answer))
    return text.strip(), [chunks[n - 1] for n in order], invalid


def attribute(answer: str, question: str, chunks: list[Chunk], evidence: set[int] = frozenset()) -> str:
    """Complete missing citations, sentence by sentence.

    A passage is cited only if it shares most of the sentence's words. Every number must
    be in a cited passage (or the question); if one is not, the sentence is left as it is
    and the number check reports it. Passages the model quoted as evidence are preferred.
    """
    texts = {n: _words(c.search_text) for n, c in enumerate(chunks, 1)}
    numbers = {n: _numbers(c.search_text) for n, c in enumerate(chunks, 1)}
    asked = _numbers(question)

    def repair(sentence: str) -> str:
        cited = {int(n) for n in re.findall(r"\[(\d+)\]", sentence)} & texts.keys()
        plain = re.sub(r"\[\d+\]", "", sentence)
        words = _words(plain)
        missing = _numbers(re.sub(r"^\s*\d+\.\s", "", plain)) - asked - set().union(*(numbers[n] for n in cited))
        if len(words) < 3 or (cited and not missing):
            return sentence
        overlap = {n: len(words & t) / len(words) for n, t in texts.items()}
        ranked = sorted(texts, key=lambda n: -(overlap[n] + 0.15 * (n in evidence) + 0.3 * bool(missing & numbers[n])))
        added = []
        for n in ranked:
            useful = (not cited and not added) or missing & numbers[n]
            if n not in cited and useful and overlap[n] >= (0.35 if added or cited else 0.5):
                added.append(n)
                missing = missing - numbers[n]
        if missing or not added:
            return sentence
        marks = "".join(f"[{n}]" for n in added)
        body = sentence.rstrip()
        return f"{body[:-1]} {marks}{body[-1]}" if body[-1] in ".:;" else f"{body} {marks}"

    lines = []
    for line in normalise_markers(answer).split("\n"):
        if line.startswith(("**Answer", "**Conditions", "|")):
            lines.append(line)
        else:
            lines.append(" ".join(repair(s) for s in re.split(r"(?<=[.!?])\s+(?=[A-Z*])", line)))
    return "\n".join(lines)


def _stems(text: str) -> set[str]:
    return {w[:5] for w in _words(text)}


def filter_conditions(answer: str, chunks: list[Chunk]) -> str:
    """Remove condition bullets that repeat the answer or say more than their cited passage does."""
    main, heading, rest = answer.partition("\n**Conditions")
    if not heading:
        return answer
    title, *bullets = rest.split("\n")
    told, kept = _stems(main), []
    for bullet in bullets:
        words = _stems(bullet)
        if not words:
            continue
        cited = [chunks[int(n) - 1] for n in re.findall(r"\[(\d+)\]", bullet) if 1 <= int(n) <= len(chunks)]
        supported = len(words & _stems(" ".join(c.search_text for c in cited))) / len(words) > 0.75
        repeated = len(words & told) / len(words) > 0.85 and _numbers(bullet) <= _numbers(answer.replace(bullet, ""))
        if supported and not repeated:
            kept.append(bullet)
            told |= words
    return main.rstrip() + ("\n" + heading + "\n".join([title, *kept]) if kept else "")


def add_omitted_rules(answer: str, raw: str, chunks: list[Chunk], limit: int = 2, min_missing: int = 3) -> str:
    """Quote a rule in full when the model used it as evidence but dropped details from its answer.

    The quote is the passage's own text, not the model's copy of it.
    """
    evidence = raw[:max(raw.find(ANSWER_HEADING), 0)]
    used = {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
    told = _stems(answer)
    omitted: dict[str, tuple[int, int]] = {}  # rule -> (details missing, passage number)
    for line in normalise_markers(evidence).split("\n"):
        copied = _stems(line)
        for n in map(int, re.findall(r"\[(\d+)\]", line)):
            if n not in used or not 1 <= n <= len(chunks) or not copied:
                continue
            if chunks[n - 1].content_type == "table" or chunks[n - 1].section == "FAQs":  # FAQs restate other rules
                continue
            rule = max(chunks[n - 1].text.split("\n"), key=lambda r: len(copied & _stems(r)) / (len(_stems(r) | copied) or 1))
            missing = _stems(rule) - told
            if len(copied & _stems(rule)) / len(copied) >= 0.6 and len(missing) >= min_missing:
                omitted[rule] = (len(missing), n)
    quotes = []
    for rule, (_, n) in sorted(omitted.items(), key=lambda item: -item[1][0]):
        if len(quotes) < limit and len(_stems(rule) - told) >= min_missing:
            quotes.append(f"\n- Full rule: “{rule}” [{n}]")
            told |= _stems(rule)
    if not quotes:
        return answer
    heading = "" if "\n**Conditions" in answer else "\n\n**Conditions / Exceptions**"
    return answer.rstrip() + heading + "".join(quotes)


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 3}


def _numbers(text: str) -> set[float]:
    return {float(n) for n in NUMBER.findall(text)}


_OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def _calculate(node: ast.AST) -> float:
    if isinstance(node, ast.Constant):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
        return _OPERATORS[type(node.op)](_calculate(node.left), _calculate(node.right))
    raise ValueError("not simple arithmetic")


def _correct_results(text: str, allowed: set[float]) -> set[float]:
    """Results of sums shown in the answer, if the inputs are allowed and the result is right."""
    results: set[float] = set()
    for left, right in re.findall(r"([\d.()+*/×x\- ]*\d[\d.()+*/×x\- ]*)=\s*(\d+(?:\.\d+)?)", text):
        try:
            value = _calculate(ast.parse(re.sub("[×x]", "*", left).strip(), mode="eval").body)
        except (ValueError, SyntaxError, TypeError, ZeroDivisionError):
            continue
        if _numbers(left) <= allowed | results and abs(value - float(right)) < 1e-9:
            results.add(value)
    return results


def _correct_totals(text: str, allowed: set[float]) -> set[float]:
    """Totals of earlier amounts in the same unit: "3 credits ... 1 credit ... 4 credits"."""
    totals, amounts = set(), {}
    for number, unit in re.findall(r"(\d+(?:\.\d+)?) ([a-z]{4,})", text):
        value, earlier = float(number), amounts.setdefault(unit.rstrip("s"), set())
        if value in allowed:
            earlier.add(value)
        elif len(earlier) > 1 and abs(sum(earlier) - value) < 1e-9:
            totals.add(value)
    return totals


def unsupported_numbers(answer: str, question: str, cited: list[Chunk]) -> list[str]:
    """Numbers in the answer that are in neither the cited passages nor the question."""
    allowed = _numbers(question) | _numbers(" ".join(c.search_text for c in cited))
    body = re.sub(r"\[\d+\]", "", answer)
    body = re.sub(r"(?m)^\s*\d+\.\s", "", body)  # list numbering
    allowed |= _correct_results(body, allowed) | _correct_totals(body, allowed)
    return sorted({n for n in NUMBER.findall(body) if float(n) not in allowed})


def best_excerpt(chunk: Chunk, answer: str, limit: int = 420) -> str:
    """The verbatim lines of the chunk that overlap most with the answer."""
    lines = chunk.text.split("\n")
    words = set(re.findall(r"[a-z0-9.+]+", answer.lower()))
    header = lines[:1] if chunk.content_type == "table" else []
    body = lines[1:] if header else lines

    def overlap(line: str) -> float:
        tokens = set(re.findall(r"[a-z0-9.+]+", line.lower()))
        return len(tokens & words) / (len(tokens) ** 0.5 or 1)

    picked, size = set(), 0
    for i in sorted(range(len(body)), key=lambda i: -overlap(body[i])):
        if picked and size + len(body[i]) > limit:
            break
        picked.add(i)
        size += len(body[i])
    return "\n".join(header + [body[i] for i in sorted(picked)])


_GRADE = r"['\"‘’“”*]*(O|A\+?|B\+?|C|P)(?![\w+])['\"‘’“”*]*"
GRADE_CLAIM = re.compile(
    _GRADE + r",?\s+(?:which\s+)?is\s+(not\s+)?(lower|below|higher|above)\s+than\s+(?:an?\s+)?" + _GRADE)


MONEY_QUESTION = re.compile(r"\bhow much\b[^?.]*\b(?:fees?|fine|cost|charges?|pay)\b|\b(?:in rupees|amount of the (?:fee|fine))\b", re.I)


def lacks_amount(question: str, answer: str) -> bool:
    """True when a question about a sum of money got an answer without one."""
    return bool(MONEY_QUESTION.search(question)) and not re.search(r"(?:Rs\.?|₹|INR)\s*\d|\d[\d,]*\s*(?:rupees|/-)", answer, re.I)


def false_grade_claims(answer: str, chunks: list[Chunk]) -> list[str]:
    """Corrections for statements like "C is not lower than B+", checked against the grading table."""
    points = grade_points(chunks)
    corrections = []
    for first, negated, relation, second in GRADE_CLAIM.findall(answer):
        if first in points and second in points:
            lower = points[first] < points[second]
            true = lower if relation in ("lower", "below") else points[first] > points[second]
            if true == bool(negated):
                word = "lower than" if lower else "higher than" if points[first] > points[second] else "equal to"
                corrections.append(
                    f"It is wrong about the grades: {first} is {word} {second}. A condition asking for a grade "
                    f"lower than {second} is {'met' if lower else 'not met'} by a student with {first}, so reverse that conclusion.")
    return list(dict.fromkeys(corrections))
