"""Docs contract: scoring anti-all-archive rule + no Forger self-add setup URL."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FORGER_SELF_ADD = "forge add https://github.com/aungminnkhant94/Forger"
ANTI_ARCHIVE_MARKERS = (
    "all science = archive",
    "do NOT park every on-profile paper",
)
SETUP_DELETE_MARKERS = (
    "Delete the setup-check bookmark",
    "do not leave",
    "forge delete",
)
SCORE_SPREAD_MARKERS = (
    "exact same",
    "worth_score",
    "Batch spread",
)


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_readme_and_skill_avoid_forger_self_add_url():
    readme = _read("README.md")
    skill = _read("skills/forger/SKILL.md")
    setup = _read("skills/forger/references/setup.md")
    assert FORGER_SELF_ADD not in readme
    assert FORGER_SELF_ADD not in skill
    assert "Never" in skill and "aungminnkhant94/Forger" in skill
    assert "Never" in setup and "aungminnkhant94/Forger" in setup
    assert "en.wikipedia.org" in readme or "pubmed" in readme.lower()


def test_setup_docs_require_delete_after_verify():
    """Setup verify must prove scrape, then delete the check bookmark."""
    readme = _read("README.md")
    setup = _read("skills/forger/references/setup.md")
    for text in (readme, setup):
        assert any(m.lower() in text.lower() for m in SETUP_DELETE_MARKERS), text[:240]
    assert "Delete the setup-check bookmark" in readme or "delete the setup-check bookmark" in readme.lower()
    assert "Delete the setup-check bookmark" in setup
    assert "forge delete" in readme.lower()
    assert "forge delete" in setup.lower()
    assert "no `forge delete` yet" not in readme.lower()
    assert "no `forge delete` yet" not in setup.lower()
    assert "do not keep" in readme.lower() or "do not leave" in setup.lower()


def test_analysis_and_skill_mention_anti_all_archive_rule():
    analysis = _read("skills/forger/references/analysis.md")
    skill = _read("skills/forger/SKILL.md")
    for text in (analysis, skill):
        assert any(m in text for m in ANTI_ARCHIVE_MARKERS), text[:200]
    assert "test_this_week" in analysis and "worth" in analysis.lower()
    assert "build_later" in analysis
    assert "6.5" in analysis or "~6.5" in analysis
    assert "PCR" in analysis or "assay" in analysis.lower() or "biomed" in analysis.lower()


def test_analysis_and_skill_require_worth_score_spread():
    analysis = _read("skills/forger/references/analysis.md")
    skill = _read("skills/forger/SKILL.md")
    for text in (analysis, skill):
        for marker in SCORE_SPREAD_MARKERS:
            assert marker in text, f"missing {marker!r} in docs"
        assert "~1.5" in text or "~8 / ~6.5 / ~4 / ~1.5" in text
