"""Tests for `forge delete <bookmark_id>` and `delete_bookmark_by_id`."""
from __future__ import annotations

import argparse
import sys

import forge
from forger import bookmark_workflow as wf
from forger.models import AnalysisResult, Bookmark


def _sample_bookmark(bid: str, title: str = "Sample Article") -> Bookmark:
    return Bookmark(
        id=bid,
        source="web",
        url=f"https://example.org/{bid}",
        text="Substantive article text about local bookmark workflows.",
        title=title,
        bookmarked_at="2026-12-11T04:00:00+00:00",
    )


def _sample_analysis(bid: str) -> AnalysisResult:
    return AnalysisResult.from_dict(
        {
            "bookmark_id": bid,
            "summary": "A short summary.",
            "recommendation_reason": "Useful test fixture.",
            "key_insights": ["One insight"],
            "scoring_inputs": {},
            "worth_score": 6.5,
            "effort_score": 2.0,
            "priority_score": 5.0,
            "recommendation_bucket": "build_later",
            "analysis_source": "agent",
            "analyzed_at": "2026-12-11T04:05:00+00:00",
        }
    )


def _patch_storage(monkeypatch, tmp_path):
    """Isolate storage paths and lock file inside *tmp_path*."""
    from forger import storage

    bookmarks_path = tmp_path / "bookmarks_raw.json"
    analyses_path = tmp_path / "analysis_results.json"
    seen_path = tmp_path / "seen_bookmarks.json"
    stats_path = tmp_path / "stats_summary.json"
    lock_path = tmp_path / ".forger.lock"

    monkeypatch.setenv("FORGER_STORAGE_BACKEND", "json")
    monkeypatch.setattr(storage, "BOOKMARKS_RAW_PATH", bookmarks_path)
    monkeypatch.setattr(storage, "ANALYSIS_RESULTS_PATH", analyses_path)
    monkeypatch.setattr(storage, "SEEN_BOOKMARKS_PATH", seen_path)
    monkeypatch.setattr(storage, "_STATS_PATH", stats_path)
    monkeypatch.setattr(storage, "LOCK_PATH", lock_path)
    monkeypatch.setattr(forge, "DATA_DIR", tmp_path)

    sync_calls: list[bool] = []
    monkeypatch.setattr(wf, "_sync_dashboard", lambda: sync_calls.append(True))
    storage.invalidate_cache()
    return storage, seen_path, sync_calls


def test_delete_removes_bookmark_analysis_seen_and_pending(monkeypatch, tmp_path):
    storage, seen_path, sync_calls = _patch_storage(monkeypatch, tmp_path)
    target_id = "bookmark_0123456789ab"
    keep_id = "bookmark_fedcba987654"

    storage.save_bookmarks([_sample_bookmark(target_id, "Delete Me"), _sample_bookmark(keep_id, "Keep Me")])
    storage.save_analysis_results([_sample_analysis(target_id), _sample_analysis(keep_id)])
    storage.save_known_bookmark_ids({target_id, keep_id})
    storage.save_seen_bookmark_ids({target_id, keep_id})

    pending_dir = tmp_path / "pending"
    pending_dir.mkdir()
    (pending_dir / f"{target_id}.content.md").write_text("content", encoding="utf-8")
    (pending_dir / f"{target_id}.analysis.json").write_text("{}", encoding="utf-8")
    keep_pending = pending_dir / f"{keep_id}.content.md"
    keep_pending.write_text("keep", encoding="utf-8")

    openai_loaded_before = "openai" in sys.modules
    rc = forge.cmd_delete(argparse.Namespace(bookmark_id=target_id))

    assert rc == 0
    assert [b.id for b in storage.load_bookmarks(fresh=True)] == [keep_id]
    assert [a.bookmark_id for a in storage.load_analysis_results(fresh=True)] == [keep_id]
    assert storage.load_known_bookmark_ids_fresh() == {keep_id}
    assert storage.load_seen_bookmark_ids_fresh() == {keep_id}
    assert seen_path.exists()
    assert not (pending_dir / f"{target_id}.content.md").exists()
    assert not (pending_dir / f"{target_id}.analysis.json").exists()
    assert keep_pending.exists()
    assert len(sync_calls) == 1
    assert ("openai" in sys.modules) == openai_loaded_before


def test_delete_pending_only_setup_bookmark(monkeypatch, tmp_path):
    storage, seen_path, sync_calls = _patch_storage(monkeypatch, tmp_path)
    bid = "bookmark_abcdef012345"

    storage.save_bookmarks([_sample_bookmark(bid, "Setup Check")])
    pending_dir = tmp_path / "pending"
    pending_dir.mkdir()
    pending_file = pending_dir / f"{bid}.content.md"
    pending_file.write_text("# Setup Check", encoding="utf-8")

    ok, msg = wf.delete_bookmark_by_id(bid, pending_dir=pending_dir)

    assert ok is True
    assert bid in msg
    assert storage.load_bookmarks(fresh=True) == []
    assert not pending_file.exists()
    assert not seen_path.exists()
    assert len(sync_calls) == 1


def test_delete_missing_id_returns_nonzero(monkeypatch, tmp_path):
    storage, _, sync_calls = _patch_storage(monkeypatch, tmp_path)
    keep_id = "bookmark_111122223333"
    storage.save_bookmarks([_sample_bookmark(keep_id, "Keep Me")])

    rc = forge.cmd_delete(argparse.Namespace(bookmark_id="bookmark_999988887777"))

    assert rc == 1
    assert [b.id for b in storage.load_bookmarks(fresh=True)] == [keep_id]
    assert sync_calls == []


def test_delete_rejects_unsafe_bookmark_ids(monkeypatch, tmp_path):
    _patch_storage(monkeypatch, tmp_path)
    victim = tmp_path / "keep.content.md"
    victim.write_text("important", encoding="utf-8")

    for bad_id in ("../keep", "bookmark_short", "", "bookmark_ZZZZZZZZZZZZ"):
        ok, msg = wf.delete_bookmark_by_id(bad_id, pending_dir=tmp_path / "pending")
        assert ok is False
        assert "Invalid bookmark id" in msg
    assert victim.exists()


def test_cli_parser_wires_delete_command():
    parser = forge.create_parser()
    args = parser.parse_args(["delete", "bookmark_0123456789ab"])
    assert args.command == "delete"
    assert args.bookmark_id == "bookmark_0123456789ab"
    assert args.func is forge.cmd_delete
