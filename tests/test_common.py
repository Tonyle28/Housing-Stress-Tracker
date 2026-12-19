"""Tests for the shared extractor plumbing (SYNTHETIC content, no network)."""

import importlib

import pandas as pd
import pytest

from extractors import common, run


def _fetcher(raw_dir, content):
    return lambda: common.save_raw(raw_dir, content, "demo", ".csv", {"source_url": "synthetic"})


def _parse(path):
    return pd.DataFrame({"text": [path.read_text()]})


def test_save_raw_keeps_one_copy_of_unchanged_content(tmp_path):
    first, changed1 = common.save_raw(tmp_path, b"a", "demo", ".csv", {})
    # pretend the earlier download happened on another day
    renamed = first.with_name("demo_old_20200101.csv")
    first.rename(renamed)
    manifest = common.read_manifest(tmp_path)
    (tmp_path / "manifest.json").write_text(__import__("json").dumps({**manifest, "file": renamed.name}))

    again, changed2 = common.save_raw(tmp_path, b"a", "demo", ".csv", {})
    assert changed1 and not changed2 and again == renamed
    assert len(list(tmp_path.glob("*.csv"))) == 1


def test_run_source_skips_when_unchanged_and_reloads_when_changed(tmp_path):
    raw, out = tmp_path / "raw", tmp_path / "landing" / "demo.parquet"
    calls = []

    def parse(path):
        calls.append(path)
        return _parse(path)

    common.run_source(_fetcher(raw, b"v1"), parse, raw, out)
    common.run_source(_fetcher(raw, b"v1"), parse, raw, out)
    assert len(calls) == 1
    df = common.run_source(_fetcher(raw, b"v2"), parse, raw, out)
    assert len(calls) == 2 and df["text"].tolist() == ["v2"]
    common.run_source(_fetcher(raw, b"v2"), parse, raw, out, force=True)
    assert len(calls) == 3


def test_failed_parse_is_retried_next_run(tmp_path):
    raw, out = tmp_path / "raw", tmp_path / "demo.parquet"
    common.run_source(_fetcher(raw, b"v1"), _parse, raw, out)

    def broken(path):
        raise ValueError("layout changed")

    with pytest.raises(ValueError):
        common.run_source(_fetcher(raw, b"v2"), broken, raw, out)
    # the old Parquet must not be treated as up to date for the new file
    df = common.run_source(_fetcher(raw, b"v2"), _parse, raw, out)
    assert df["text"].tolist() == ["v2"]


def test_every_active_source_has_a_module_with_the_three_functions():
    active = [s for s in common.load_sources() if s["status"] == "active"]
    assert {s["id"] for s in active} >= {"S01", "S04"}
    for source in active:
        module = importlib.import_module(source["module"])
        assert all(callable(getattr(module, name)) for name in ("fetch", "parse", "run"))


def test_run_all_continues_after_a_failure(monkeypatch):
    seen = []

    class Module:
        def __init__(self, name):
            self.name = name

        def run(self, force=False):
            seen.append(self.name)
            if self.name == "bad":
                raise RuntimeError("boom")

    sources = [
        {"id": "X1", "name": "x1", "status": "active", "module": "bad"},
        {"id": "X2", "name": "x2", "status": "active", "module": "good"},
        {"id": "X3", "name": "x3", "status": "planned"},
    ]
    monkeypatch.setattr(run, "load_sources", lambda: sources)
    monkeypatch.setattr(run.importlib, "import_module", Module)
    assert run.run_all() == ["X1"]
    assert seen == ["bad", "good"]
