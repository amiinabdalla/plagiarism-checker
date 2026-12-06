"""Offline unit tests for document similarity and web-check helpers."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import webcheck
from similarity import (classify, cosine_score, jaccard_score, ngrams,
                        shared_ngrams, overlap_score, compare_scores, highlight)
from preprocess import tokenize, clean_words

TEXT_A = "Artificial intelligence is changing the world of education and helping students learn faster every day."
TEXT_B = "Volcanic eruptions release molten rock, ash and gases from deep beneath the surface of the planet."


def test_identical_documents_score_100():
    assert round(cosine_score(TEXT_A, TEXT_A) * 100, 1) == 100.0


def test_different_documents_score_near_zero():
    assert cosine_score(TEXT_A, TEXT_B) * 100 < 5


def test_classify_thresholds():
    assert classify(70) == "High Similarity"
    assert classify(40) == "Moderate Similarity"
    assert classify(39.9) == "Low Similarity"


def test_jaccard_identical_is_one():
    assert jaccard_score(TEXT_A, TEXT_A) == 1.0


def test_strip_refs_removes_citation_markers():
    assert webcheck.strip_refs("Madeira[1] is an island[A].") == "Madeira  is an island ."


def test_shared_ngrams_finds_common_phrase():
    a = "the quick brown fox jumps over the lazy dog"
    b = "yesterday the quick brown fox jumps again"
    assert "the quick brown fox" in shared_ngrams(a, b, 4)
    assert len(ngrams(a.split(), 4)) == 6


def test_web_verdict_wording_has_no_plagiarized_label():
    for pct in (5, 20, 80):
        assert "plagiarized" not in webcheck.verdict(pct).lower()
    assert webcheck.verdict(5).startswith("Low")
    assert webcheck.verdict(20).startswith("Moderate")
    assert webcheck.verdict(80).startswith("High")


def test_check_text_uses_database_documents(monkeypatch):
    monkeypatch.setattr(webcheck, "search_web", lambda q: [])
    docs = [("old.txt", "2026-01-01", TEXT_A)]
    assert webcheck.check_text(TEXT_A, docs)["pct"] > 90
    assert webcheck.check_text(TEXT_B, docs)["pct"] == 0


def test_compare_scores_identical():
    cosine, jaccard, overlap, shared = compare_scores(TEXT_A, TEXT_A)
    assert (cosine, jaccard, overlap) == (1.0, 1.0, 1.0)
    assert shared == shared_ngrams(TEXT_A, TEXT_A, 4)


def test_compare_scores_different():
    cosine, jaccard, overlap, shared = compare_scores(TEXT_A, TEXT_B)
    assert cosine < 0.05
    assert overlap == 0
    assert not shared
    assert jaccard == pytest.approx(jaccard_score(TEXT_A, TEXT_B))


def test_compare_scores_partial_match():
    a = "robotics research improves classroom learning outcomes"
    b = "robotics research improves classroom agricultural production"
    cosine, jaccard, overlap, shared = compare_scores(a, b, 4)
    assert 0 < cosine < 1
    assert cosine == pytest.approx(cosine_score(a, b))
    assert jaccard == pytest.approx(jaccard_score(a, b))
    assert overlap == pytest.approx(overlap_score(a, b, 4))
    assert shared == {"robotics research improves classroom"}


def test_compare_scores_empty():
    assert compare_scores("", "") == (0.0, 0.0, 0.0, set())
    assert compare_scores("", TEXT_A) == (0.0, 0.0, 0.0, set())


@pytest.mark.parametrize("score, expected", [
    (0, "Low Similarity"), (39.9, "Low Similarity"),
    (40, "Moderate Similarity"), (69.9, "Moderate Similarity"),
    (70, "High Similarity"), (100, "High Similarity"),
])
def test_classification_boundaries(score, expected):
    assert classify(score) == expected


def test_preprocessing_english_and_somali_stopwords():
    assert tokenize("HELLO, World!") == ["hello", "world"]
    assert clean_words("the iyo oo running") == ["run"]


def test_highlight_escapes_html():
    result = highlight("<script>alert(1)</script>", set())
    assert "<script>" not in result
    assert "&lt;script&gt;" in result


def test_web_matching_mocked_source(monkeypatch):
    url = "https://example.test/source"
    monkeypatch.setattr(webcheck, "search_web", lambda q: [url])
    monkeypatch.setattr(webcheck, "fetch_text", lambda u: TEXT_A)
    result = webcheck.check_text(TEXT_A, [])
    assert result["pct"] == 100.0
    assert result["pages_checked"] == 1
    assert result["sources"][0]["url"] == url
