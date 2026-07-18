"""Typed exceptions. The CLI maps each to a distinct exit code."""

from __future__ import annotations


class ContentEngineError(Exception):
    """Base class for every error the engine raises deliberately."""

    exit_code = 1


class WorkspaceError(ContentEngineError):
    """The workspace could not be located or loaded."""

    exit_code = 1


class ConfigError(ContentEngineError):
    """engine.yaml is missing required fields or is malformed."""

    exit_code = 2


class BrainError(ContentEngineError):
    """An invalid brain operation (e.g. a non-dotted fact key)."""

    exit_code = 1


class RecipeError(ContentEngineError):
    """The requested recipe does not exist."""

    exit_code = 1


class LLMError(ContentEngineError):
    """The LLM provider is unavailable or misconfigured."""

    exit_code = 3


class RenderError(ContentEngineError):
    """A renderer is unknown or failed."""

    exit_code = 3


class LibraryError(ContentEngineError):
    """An invalid section-library operation (bad id, missing section…)."""

    exit_code = 1
