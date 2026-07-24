"""Brand identity — the verbal half of the design system.

The theme holds how the company looks; this holds who it is when it
speaks: archetypes, personality tenets, naming rules, and voice. It lives
in ``brand/identity.yaml`` beside the theme, and the brand book renders
from it. Completeness is measured, not guessed — the studio chat asks for
exactly what is missing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from content_engine.fsutil import atomic_write

IDENTITY_FILENAME = "identity.yaml"

#: Tenets carry the personality; each needs a name, a line, and tips.
MAX_TENETS = 5


@dataclass(frozen=True)
class Tenet:
    name: str
    line: str = ""  # one sentence of what it means
    verbal_tips: list[str] = field(default_factory=list)
    visual_tips: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "line": self.line,
            "verbal_tips": self.verbal_tips,
            "visual_tips": self.visual_tips,
        }

    @classmethod
    def from_dict(cls, body: dict) -> Tenet:
        return cls(
            name=str(body.get("name", "")),
            line=str(body.get("line", "")),
            verbal_tips=[str(t) for t in body.get("verbal_tips", [])],
            visual_tips=[str(t) for t in body.get("visual_tips", [])],
        )


@dataclass(frozen=True)
class BrandIdentity:
    #: e.g. {"caregiver": 70, "hero": 30} — the archetype mix.
    archetypes: dict[str, int] = field(default_factory=dict)
    tenets: list[Tenet] = field(default_factory=list)
    #: The everyday name plus the never-list ("Digaf Systems, Inc." etc.).
    everyday_name: str = ""
    never_names: list[str] = field(default_factory=list)
    #: Voice rules, as do/don't pairs.
    voice_do: list[str] = field(default_factory=list)
    voice_dont: list[str] = field(default_factory=list)
    updated: str = ""

    def to_dict(self) -> dict:
        return {
            "archetypes": self.archetypes,
            "tenets": [t.to_dict() for t in self.tenets],
            "everyday_name": self.everyday_name,
            "never_names": self.never_names,
            "voice_do": self.voice_do,
            "voice_dont": self.voice_dont,
            "updated": self.updated,
        }

    @classmethod
    def from_dict(cls, body: dict) -> BrandIdentity:
        return cls(
            archetypes={str(k): int(v) for k, v in (body.get("archetypes") or {}).items()},
            tenets=[Tenet.from_dict(t) for t in body.get("tenets", [])][:MAX_TENETS],
            everyday_name=str(body.get("everyday_name", "")),
            never_names=[str(n) for n in body.get("never_names", [])],
            voice_do=[str(v) for v in body.get("voice_do", [])],
            voice_dont=[str(v) for v in body.get("voice_dont", [])],
            updated=str(body.get("updated", "")),
        )


def identity_path(brand_dir: Path) -> Path:
    return Path(brand_dir) / IDENTITY_FILENAME


def load_identity(brand_dir: Path) -> BrandIdentity | None:
    path = identity_path(brand_dir)
    if not path.exists():
        return None
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return BrandIdentity.from_dict(raw)


def save_identity(brand_dir: Path, identity: BrandIdentity) -> BrandIdentity:
    from content_engine.library.model import utc_now_iso

    Path(brand_dir).mkdir(parents=True, exist_ok=True)
    stamped = BrandIdentity(
        archetypes=identity.archetypes,
        tenets=identity.tenets,
        everyday_name=identity.everyday_name,
        never_names=identity.never_names,
        voice_do=identity.voice_do,
        voice_dont=identity.voice_dont,
        updated=utc_now_iso(),
    )
    atomic_write(
        identity_path(brand_dir),
        yaml.safe_dump(stamped.to_dict(), sort_keys=False, allow_unicode=True),
    )
    return stamped


def brand_completeness(
    brand_dir: Path, has_logo: bool, has_book: bool
) -> dict:
    """The studio's meter: what the brand system has, what it still needs."""

    identity = load_identity(brand_dir)
    theme_set = (Path(brand_dir) / "theme.yaml").exists()
    tenet_count = len(identity.tenets) if identity else 0
    voice_set = bool(identity and (identity.voice_do or identity.voice_dont))
    name_set = bool(identity and identity.everyday_name)
    archetypes_set = bool(identity and identity.archetypes)

    parts = {
        "logo": has_logo,
        "palette": theme_set,
        "tenets": tenet_count >= 3,
        "archetypes": archetypes_set,
        "name_rules": name_set,
        "voice": voice_set,
        "book": has_book,
    }
    done = sum(1 for v in parts.values() if v)
    return {
        "parts": parts,
        "tenet_count": tenet_count,
        "completeness": round(done / len(parts), 2),
    }
