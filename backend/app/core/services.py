"""Wires the application's long-lived objects together once, at startup."""
from dataclasses import dataclass

from app.core.config import Settings, get_settings
from app.evaluation.runner import EvaluationRunner
from app.generation.providers import Provider, create_provider
from app.retrieval.library import Library


@dataclass
class Services:
    settings: Settings
    library: Library
    provider: Provider
    evaluator: EvaluationRunner


def build_services() -> Services:
    settings = get_settings()
    provider = create_provider(settings)
    library = Library(settings, provider)
    return Services(settings, library, provider, EvaluationRunner(library.official.assistant, settings))
