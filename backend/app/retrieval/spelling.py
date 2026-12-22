"""Repairs misspelled words in a question, using the words of the document itself."""
import re
from collections import Counter
from difflib import get_close_matches

SHORT_FORMS = {"min": "minimum", "max": "maximum", "sem": "semester", "wat": "what"}
SIMILARITY = 0.84


class Speller:
    def __init__(self, texts: list[str], known: set[str]):
        """`known` holds ordinary English words, which are never changed."""
        counts = Counter(w for t in texts for w in re.findall(r"[a-z]{4,}", t.lower()))
        self._words = [w for w, _ in counts.most_common()]
        self._known = known | set(self._words)

    def correct(self, text: str) -> str:
        return re.sub(r"[A-Za-z]+", self._word, text)

    def _word(self, match: re.Match) -> str:
        word = match[0].lower()
        if word in SHORT_FORMS:
            return SHORT_FORMS[word]
        if len(word) < 4 or word in self._known or word + "s" in self._known:
            return match[0]
        return next(iter(get_close_matches(word, self._words, n=1, cutoff=SIMILARITY)), match[0])
