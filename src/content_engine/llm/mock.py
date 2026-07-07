"""Deterministic offline client — the default when no API key is set.

It parses the ``FACTS:`` block the modules put in the prompt and echoes those
values back as a readable draft. Not clever, but fully offline and stable, which
makes it the backbone of hermetic tests and a zero-setup demo.
"""

from __future__ import annotations


class MockClient:
    def complete(self, system: str, user: str) -> str:  # noqa: ARG002 (system unused)
        facts = _parse_facts(user)
        if not facts:
            return "[TBD]\n\n_(offline draft — set ANTHROPIC_API_KEY for full prose.)_"
        body = " ".join(_as_sentence(v) for _, v in facts)
        return f"{body}\n\n_(offline draft — set ANTHROPIC_API_KEY for full prose.)_"


def _parse_facts(user: str) -> list[tuple[str, str]]:
    facts: list[tuple[str, str]] = []
    in_block = False
    for line in user.splitlines():
        if line.strip() == "FACTS:":
            in_block = True
            continue
        if in_block:
            if not line.strip():
                break
            key, sep, value = line.partition(":")
            if sep and value.strip() and value.strip() != "[TBD]":
                facts.append((key.strip(), value.strip()))
    return facts


def _as_sentence(value: str) -> str:
    value = value.strip()
    if value and value[-1] not in ".!?":
        value += "."
    return value[0].upper() + value[1:] if value else value
