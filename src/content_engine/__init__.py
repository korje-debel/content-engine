"""content-engine — a company brain plus generators that project it.

This module is the stable public API. Submodule paths may change between minor
versions; these exports do not without a major bump.
"""

from content_engine.brain import (
    Assertion,
    Brain,
    Confidence,
    Fact,
    SetResult,
    StageReport,
    Visibility,
)
from content_engine.engine import (
    ConflictProposal,
    Engine,
    GenerateResult,
    ResearchOutcome,
)
from content_engine.errors import (
    BrainError,
    ConfigError,
    ContentEngineError,
    LLMError,
    RecipeError,
    RenderError,
    WorkspaceError,
)
from content_engine.llm import LLMClient, MockClient, OpenRouterClient
from content_engine.recipes import Recipe, get_recipe, list_recipes
from content_engine.research import (
    FactRequest,
    MockResearcher,
    ResearchedFact,
    WebResearcher,
)
from content_engine.theme import Theme, build_theme, default_theme, theme_to_css
from content_engine.workspace import Workspace

__version__ = "0.1.0"

__all__ = [
    "Assertion",
    "Brain",
    "BrainError",
    "Confidence",
    "ConfigError",
    "ConflictProposal",
    "ContentEngineError",
    "Engine",
    "Fact",
    "FactRequest",
    "GenerateResult",
    "LLMClient",
    "LLMError",
    "MockClient",
    "MockResearcher",
    "OpenRouterClient",
    "Recipe",
    "RecipeError",
    "RenderError",
    "ResearchOutcome",
    "ResearchedFact",
    "SetResult",
    "StageReport",
    "Theme",
    "Visibility",
    "WebResearcher",
    "Workspace",
    "WorkspaceError",
    "build_theme",
    "default_theme",
    "get_recipe",
    "list_recipes",
    "theme_to_css",
    "__version__",
]
