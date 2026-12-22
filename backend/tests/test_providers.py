import pytest

from app.generation.providers import FallbackProvider, ProviderError


class Fake:
    def __init__(self, model, tokens, error=None):
        self.name = self.model = model
        self.tokens, self.error = tokens, error

    def stream(self, messages):
        yield from self.tokens
        if self.error:
            raise ProviderError(self.error)

    def check(self):
        return self.error


def test_local_model_takes_over_when_the_cloud_fails():
    p = FallbackProvider(Fake("cloud", [], "503"), Fake("local", ["ok"]))
    assert "".join(p.stream([])) == "ok" and p.model == "local" and p.check() is None


def test_empty_cloud_answer_also_falls_back():
    assert "".join(FallbackProvider(Fake("cloud", [""]), Fake("local", ["ok"])).stream([])) == "ok"


def test_two_models_are_never_mixed_in_one_answer():
    p = FallbackProvider(Fake("cloud", ["half"], "cut off"), Fake("local", ["ok"]))
    with pytest.raises(ProviderError):
        list(p.stream([]))
