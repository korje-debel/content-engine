"""A workspace is a company's data folder: engine.yaml + brain/ + content/.

The engine operates on a workspace; it never contains company data itself. This
module locates and loads one, and scaffolds a new one.
"""

from __future__ import annotations

from pathlib import Path

from content_engine.brain import Brain
from content_engine.config import CONFIG_FILENAME, EngineConfig, load_config
from content_engine.errors import WorkspaceError
from content_engine.library import LibraryStore
from content_engine.theme import Theme, load_theme


class Workspace:
    def __init__(self, root: Path, config: EngineConfig):
        self.root = Path(root)
        self.config = config
        self.brain = Brain(self.root / "brain")
        self.library = LibraryStore(self.root / "library")
        self._theme: Theme | None = None

    @property
    def name(self) -> str:
        return self.config.name

    @property
    def stage(self) -> str:
        return self.config.stage

    @property
    def theme(self) -> Theme:
        """The company's design tokens (brand/theme.yaml, else the default)."""

        if self._theme is None:
            self._theme = load_theme(self.root / "brand")
        return self._theme

    @classmethod
    def load(cls, path: Path | str | None = None) -> Workspace:
        """Load the workspace containing *path* (searching upward), or cwd."""

        root = _find_root(Path(path) if path else Path.cwd())
        config = load_config(root / CONFIG_FILENAME)
        return cls(root, config)


def _find_root(start: Path) -> Path:
    start = start.resolve()
    candidates = [start, *start.parents] if start.is_dir() else [start.parent, *start.parents]
    for candidate in candidates:
        if (candidate / CONFIG_FILENAME).exists():
            return candidate
    raise WorkspaceError(
        f"No {CONFIG_FILENAME} found in {start} or any parent. "
        f"Run 'ce init <name>' to create a workspace."
    )


STARTER_CONFIG = """\
schema_version: 1
name: {name}
stage: idea

# Brand is consumed by renderers in later phases.
brand:
  primary: "#0B5FFF"
  font: "Inter"

# Guided intake for `ce brain ask`. Each answer becomes a fact with provenance
# source "founder". Add or edit freely.
intake:
  base:
    - id: company_name
      question: What is the company name?
      key: company.name
      visibility: external_safe
    - id: tagline
      question: One-line tagline (what you do in ~10 words)?
      key: company.tagline
      visibility: external_safe
    - id: problem
      question: What problem are you solving? (2-3 sentences)
      key: problem.headline
      visibility: external_safe
    - id: solution
      question: How does your product solve it? (2-3 sentences)
      key: solution.description
      visibility: external_safe
    - id: target_customer
      question: Who is your target customer?
      key: market.target_customer
      visibility: external_safe
"""

STARTER_GITIGNORE = """\
**/output/
**/.state.json
*.pdf
.env
"""


def scaffold(root: Path, name: str) -> Path:
    """Create a new workspace at *root*. Returns the engine.yaml path."""

    root = Path(root)
    config_path = root / CONFIG_FILENAME
    if config_path.exists():
        raise WorkspaceError(f"A workspace already exists at {config_path}.")
    (root / "brain").mkdir(parents=True, exist_ok=True)
    (root / "content").mkdir(parents=True, exist_ok=True)
    config_path.write_text(STARTER_CONFIG.format(name=name), encoding="utf-8")
    (root / ".gitignore").write_text(STARTER_GITIGNORE, encoding="utf-8")
    return config_path
