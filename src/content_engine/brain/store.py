"""File-backed brain storage — one YAML file per domain, written atomically.

Layout::

    brain/
      company.yaml     # company.name, company.tagline, ...
      market.yaml      # market.size, market.competition, ...

Within a file, facts are keyed by their entry (the part after the domain). Writes
go to a temp file and are ``os.replace``-d into place, so a crash never leaves a
half-written brain.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import yaml

from content_engine.brain.model import Fact


class BrainStore:
    def __init__(self, root: Path):
        self.root = Path(root)

    def _domain_path(self, domain: str) -> Path:
        return self.root / f"{domain}.yaml"

    def domains(self) -> list[str]:
        if not self.root.exists():
            return []
        return sorted(p.stem for p in self.root.glob("*.yaml"))

    def load_domain(self, domain: str) -> dict[str, Fact]:
        path = self._domain_path(domain)
        if not path.exists():
            return {}
        with path.open(encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
        return {entry: Fact.from_dict(f"{domain}.{entry}", body) for entry, body in raw.items()}

    def load_all(self) -> dict[str, Fact]:
        facts: dict[str, Fact] = {}
        for domain in self.domains():
            for fact in self.load_domain(domain).values():
                facts[fact.key] = fact
        return facts

    def save_domain(self, domain: str, facts: dict[str, Fact]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        path = self._domain_path(domain)
        if not facts:
            path.unlink(missing_ok=True)
            return
        body = {entry: fact.to_dict() for entry, fact in sorted(facts.items())}
        _atomic_write(path, yaml.safe_dump(body, sort_keys=False, allow_unicode=True))


def _atomic_write(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
