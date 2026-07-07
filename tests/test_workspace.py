"""Workspace scaffolding, loading, upward discovery, and config validation."""

from __future__ import annotations

import pytest

from content_engine.config import load_config
from content_engine.errors import ConfigError, WorkspaceError
from content_engine.workspace import CONFIG_FILENAME, Workspace, scaffold


def test_scaffold_then_load(tmp_path):
    scaffold(tmp_path / "acme", "Acme Robotics")
    ws = Workspace.load(tmp_path / "acme")
    assert ws.name == "Acme Robotics"
    assert ws.stage == "idea"
    assert ws.config.intake  # starter questions present


def test_load_finds_config_upward(tmp_path):
    scaffold(tmp_path / "acme", "Acme")
    nested = tmp_path / "acme" / "brain"
    ws = Workspace.load(nested)  # start below the root
    assert ws.name == "Acme"


def test_scaffold_refuses_existing(tmp_path):
    scaffold(tmp_path / "acme", "Acme")
    with pytest.raises(WorkspaceError):
        scaffold(tmp_path / "acme", "Acme")


def test_load_without_workspace_raises(tmp_path):
    with pytest.raises(WorkspaceError):
        Workspace.load(tmp_path)


def test_config_requires_name(tmp_path):
    (tmp_path / CONFIG_FILENAME).write_text("stage: seed\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(tmp_path / CONFIG_FILENAME)


def test_config_rejects_unknown_schema_version(tmp_path):
    (tmp_path / CONFIG_FILENAME).write_text("schema_version: 99\nname: Acme\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(tmp_path / CONFIG_FILENAME)


def test_intake_roundtrips_through_scaffold(tmp_path):
    scaffold(tmp_path / "acme", "Acme")
    ws = Workspace.load(tmp_path / "acme")
    keys = {q.key for q in ws.config.intake}
    assert "company.name" in keys and "problem.headline" in keys
