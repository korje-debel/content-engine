"""Brand identity — the verbal half of the design system.

The theme holds how the company looks; this holds who it is: archetypes
(a mix plus a NAMED primary), personality traits, the story (vision,
purpose, mission, values), essence and tagline, tenets, naming rules,
voice (named tones with rules, a say/avoid pair, do/don't lists) and the
imagery brief. It lives in ``brand/identity.yaml`` beside the theme; the
brand book renders from it, chapter by chapter, in the class of a studio
guideline (reference: the ArtEthio / Digaf books).

Saves merge partially — the studio chat locks one chapter at a time —
and completeness is measured, not guessed.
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
class Value:
    """One named value with a single line of meaning."""

    name: str
    line: str = ""

    def to_dict(self) -> dict:
        return {"name": self.name, "line": self.line}

    @classmethod
    def from_dict(cls, body: dict) -> Value:
        return cls(name=str(body.get("name", "")), line=str(body.get("line", "")))


@dataclass(frozen=True)
class VoiceTone:
    """A named tone of voice with its rule — 'WARM: speak with genuine
    welcome, not scripted friendliness.'"""

    name: str
    rule: str = ""

    def to_dict(self) -> dict:
        return {"name": self.name, "rule": self.rule}

    @classmethod
    def from_dict(cls, body: dict) -> VoiceTone:
        return cls(name=str(body.get("name", "")), rule=str(body.get("rule", "")))


@dataclass(frozen=True)
class BrandIdentity:
    # ── who we are ──────────────────────────────────────────────────────
    #: e.g. {"creator": 60, "host": 40} — the archetype mix.
    archetypes: dict[str, int] = field(default_factory=dict)
    #: The NAMED primary archetype ("The Creator-Host") and its meaning.
    archetype_name: str = ""
    archetype_meaning: str = ""
    #: Personality trait chips, e.g. ["Culturally rooted", "Warm", ...].
    personality: list[str] = field(default_factory=list)
    # ── the story ───────────────────────────────────────────────────────
    vision: str = ""
    purpose: str = ""
    mission: str = ""
    values: list[Value] = field(default_factory=list)
    # ── essence ─────────────────────────────────────────────────────────
    essence: str = ""  # "Ethiopian art, lived every day."
    descriptor: str = ""  # "Ethiopian art, coffee and hospitality."
    tagline: str = ""
    tagline_note: str = ""  # where/how the tagline is used
    # ── tenets ──────────────────────────────────────────────────────────
    tenets: list[Tenet] = field(default_factory=list)
    # ── name rules ──────────────────────────────────────────────────────
    everyday_name: str = ""
    never_names: list[str] = field(default_factory=list)
    # ── voice ───────────────────────────────────────────────────────────
    voice_tones: list[VoiceTone] = field(default_factory=list)
    say_example: str = ""  # one exemplary line
    avoid_note: str = ""  # what the voice never does, in prose
    voice_do: list[str] = field(default_factory=list)
    voice_dont: list[str] = field(default_factory=list)
    # ── imagery ─────────────────────────────────────────────────────────
    imagery_essence: str = ""  # one line of visual essence
    imagery_rules: list[str] = field(default_factory=list)
    updated: str = ""

    def to_dict(self) -> dict:
        return {
            "archetypes": self.archetypes,
            "archetype_name": self.archetype_name,
            "archetype_meaning": self.archetype_meaning,
            "personality": self.personality,
            "vision": self.vision,
            "purpose": self.purpose,
            "mission": self.mission,
            "values": [v.to_dict() for v in self.values],
            "essence": self.essence,
            "descriptor": self.descriptor,
            "tagline": self.tagline,
            "tagline_note": self.tagline_note,
            "tenets": [t.to_dict() for t in self.tenets],
            "everyday_name": self.everyday_name,
            "never_names": self.never_names,
            "voice_tones": [t.to_dict() for t in self.voice_tones],
            "say_example": self.say_example,
            "avoid_note": self.avoid_note,
            "voice_do": self.voice_do,
            "voice_dont": self.voice_dont,
            "imagery_essence": self.imagery_essence,
            "imagery_rules": self.imagery_rules,
            "updated": self.updated,
        }

    @classmethod
    def from_dict(cls, body: dict) -> BrandIdentity:
        return cls(
            archetypes={str(k): int(v) for k, v in (body.get("archetypes") or {}).items()},
            archetype_name=str(body.get("archetype_name", "")),
            archetype_meaning=str(body.get("archetype_meaning", "")),
            personality=[str(p) for p in body.get("personality", [])],
            vision=str(body.get("vision", "")),
            purpose=str(body.get("purpose", "")),
            mission=str(body.get("mission", "")),
            values=[Value.from_dict(v) for v in body.get("values", [])],
            essence=str(body.get("essence", "")),
            descriptor=str(body.get("descriptor", "")),
            tagline=str(body.get("tagline", "")),
            tagline_note=str(body.get("tagline_note", "")),
            tenets=[Tenet.from_dict(t) for t in body.get("tenets", [])][:MAX_TENETS],
            everyday_name=str(body.get("everyday_name", "")),
            never_names=[str(n) for n in body.get("never_names", [])],
            voice_tones=[VoiceTone.from_dict(t) for t in body.get("voice_tones", [])],
            say_example=str(body.get("say_example", "")),
            avoid_note=str(body.get("avoid_note", "")),
            voice_do=[str(v) for v in body.get("voice_do", [])],
            voice_dont=[str(v) for v in body.get("voice_dont", [])],
            imagery_essence=str(body.get("imagery_essence", "")),
            imagery_rules=[str(r) for r in body.get("imagery_rules", [])],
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
    body = identity.to_dict()
    body["updated"] = utc_now_iso()
    stamped = BrandIdentity.from_dict(body)
    atomic_write(
        identity_path(brand_dir),
        yaml.safe_dump(stamped.to_dict(), sort_keys=False, allow_unicode=True),
    )
    return stamped


def brand_completeness(brand_dir: Path, has_logo: bool, has_book: bool) -> dict:
    """The studio's meter: what the brand system has, what it still needs."""

    identity = load_identity(brand_dir)
    theme_set = (Path(brand_dir) / "theme.yaml").exists()
    tenet_count = len(identity.tenets) if identity else 0
    voice_set = bool(
        identity and (identity.voice_tones or identity.voice_do or identity.voice_dont)
    )
    name_set = bool(identity and identity.everyday_name)
    archetypes_set = bool(identity and (identity.archetypes or identity.archetype_name))
    story_set = bool(
        identity
        and (identity.vision or identity.purpose or identity.mission or identity.values)
    )
    essence_set = bool(identity and (identity.essence or identity.tagline))

    parts = {
        "logo": has_logo,
        "palette": theme_set,
        "archetypes": archetypes_set,
        "tenets": tenet_count >= 3,
        "story": story_set,
        "essence": essence_set,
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
