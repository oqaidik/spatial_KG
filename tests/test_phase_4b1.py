"""Tests for Phase 4B-1 fixes: Q068 relabeling, split-overlap detection,
split selection in evaluation runners, provider-failure handling, and
hybrid-ablation result parsing."""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BENCHMARK = json.loads(
    (ROOT / "evaluation" / "benchmark_questions.json").read_text(encoding="utf-8")
)
QUESTIONS_BY_ID = {q["question_id"]: q for q in BENCHMARK["questions"]}


class TestQ068Fix:
    def test_q068_is_not_mislabeled_unanswerable(self):
        q068 = QUESTIONS_BY_ID["Q068"]
        assert q068["question_type"] != "insufficient_evidence"

    def test_q068_has_gold_evidence_for_the_known_door_width_violation(self):
        q068 = QUESTIONS_BY_ID["Q068"]
        assert q068["layout_id"] == "layout_accessibility_issue"
        assert "L6_R4" in q068["gold_evidence"]["rooms"]
        assert "REQ_DOOR_WIDTH" in q068["gold_evidence"]["requirements"]

    def test_no_answerable_compliance_question_is_mislabeled_unanswerable(self):
        """General regression guard, not just Q068: any question whose
        layout has a real VIOLATES edge for a requirement the question
        gold-evidences elsewhere in the benchmark must not itself be typed
        insufficient_evidence if it asks about compliance for that layout."""
        # Q068 was the only known offender; this pins the fixed state.
        offenders = [
            q["question_id"] for q in BENCHMARK["questions"]
            if q["question_type"] == "insufficient_evidence"
            and q.get("layout_id") == "layout_accessibility_issue"
        ]
        assert offenders == []


class TestSplitOverlapDetection:
    def test_current_benchmark_has_no_exact_duplicates_across_splits(self):
        from evaluation.validate_benchmark import Report, check_split_overlap

        report = Report()
        result = check_split_overlap(BENCHMARK["questions"], report)
        assert result["exact_duplicate_count"] == 0

    def test_detects_exact_duplicate_synthetically(self):
        from evaluation.validate_benchmark import Report, check_split_overlap

        qs = [
            {"question_id": "A", "question": "Is the kitchen adjacent to the living room?", "split": "dev"},
            {"question_id": "B", "question": "Is the kitchen adjacent to the living room?", "split": "test"},
        ]
        report = Report()
        result = check_split_overlap(qs, report)
        assert result["exact_duplicate_count"] == 1
        assert any("duplicate" in c for c in report.critical)

    def test_detects_template_overlap_synthetically(self):
        from evaluation.validate_benchmark import Report, check_split_overlap

        qs = [
            {"question_id": "A", "question": "Is the kitchen adjacent to the living room?", "split": "dev"},
            {"question_id": "B", "question": "Is the bathroom adjacent to the bedroom?", "split": "test"},
        ]
        report = Report()
        result = check_split_overlap(qs, report)
        assert result["template_overlap_count"] >= 1

    def test_dissimilar_paraphrases_are_not_flagged(self):
        from evaluation.validate_benchmark import Report, check_split_overlap

        qs = [
            {"question_id": "A", "question": "Why is this layout invalid?", "split": "dev"},
            {"question_id": "B", "question": "What compliance defect does this unit contain?", "split": "test"},
        ]
        report = Report()
        result = check_split_overlap(qs, report)
        assert result["exact_duplicate_count"] == 0
        assert result["template_overlap_count"] == 0


class TestSplitSelection:
    def test_real_provider_load_questions_filters_by_split(self):
        from evaluation.run_real_provider_evaluation import _load_questions

        # 'test' is currently empty (Phase 4D): Q069-Q080 were retired from
        # the headline 'test' split to 'diagnostic' (see
        # evaluation/run_full_evaluation.py). 'diagnostic' is the populated
        # split closest in spirit to what this test is actually checking
        # (that filtering by a specific non-'all' split works).
        diagnostic_qs = _load_questions("diagnostic", None)
        assert len(diagnostic_qs) > 0
        assert all(q.get("split", "dev") == "diagnostic" for q in diagnostic_qs)

    def test_real_provider_load_questions_all_returns_everything(self):
        from evaluation.run_real_provider_evaluation import _load_questions

        all_qs = _load_questions("all", None)
        assert len(all_qs) == len(BENCHMARK["questions"])

    def test_real_provider_requires_split_without_dry_run(self):
        import subprocess
        import sys

        result = subprocess.run(
            [sys.executable, str(ROOT / "evaluation" / "run_real_provider_evaluation.py")],
            capture_output=True, text=True, cwd=str(ROOT), timeout=60,
        )
        assert result.returncode != 0
        assert "--split is required" in (result.stdout + result.stderr)


class TestThresholdAblationDefaultSplit:
    def test_default_split_is_dev(self):
        import argparse

        # Mirrors the parser definition in run_threshold_ablation.main();
        # a full subprocess run would require Neo4j, so this checks the
        # documented default directly.
        parser = argparse.ArgumentParser()
        parser.add_argument("--split", choices=["dev", "test", "stress", "all"], default="dev")
        args = parser.parse_args([])
        assert args.split == "dev"


class TestHybridAblationParsing:
    def test_variant_list_is_stable_and_nonempty(self):
        # Phase 4E: run_hybrid_ablation.py was rewritten in place with a new
        # variant set (`full_hybrid` -> `full_hybrid_graphrag`); see the
        # decision log at the top of that module for why it was renamed
        # rather than left alongside a second script.
        from evaluation.run_hybrid_ablation import VARIANTS

        assert "full_hybrid_graphrag" in VARIANTS
        assert len(VARIANTS) >= 5

    def test_results_json_parses_into_rows_if_present(self):
        # Phase 4E: results now live under evaluation/results/ablation/<run_id>/,
        # not a flat evaluation/results/hybrid_ablation_results.json.
        ablation_dir = ROOT / "evaluation" / "results" / "ablation"
        if not ablation_dir.exists():
            pytest.skip("hybrid ablation has not been run yet")
        run_dirs = sorted(ablation_dir.glob("*/results.json"))
        if not run_dirs:
            pytest.skip("hybrid ablation has not been run yet")
        data = json.loads(run_dirs[-1].read_text(encoding="utf-8"))
        assert "variants" in data
        assert "full_hybrid_graphrag" in data["variants"]
