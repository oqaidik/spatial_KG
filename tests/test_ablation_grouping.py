"""Regression test for mixed None/str group keys in the ablation runner.

Some layouts (the valid, no-violation one) carry violation_type=None in
kg_builder.layout_dataset by design -- that's a real label, not missing
data. sorted(dict.items()) on such a dict raises TypeError because Python
can't order None against str. _normalize_group_key / _group_summary must
handle this without altering the underlying question records.
"""
from evaluation.run_hybrid_ablation import _layout_violation_type, _normalize_group_key


def test_normalize_group_key_handles_none_and_empty():
    assert _normalize_group_key(None) == "none"
    assert _normalize_group_key("") == "none"
    assert _normalize_group_key("door_width") == "door_width"


def test_group_summary_sorts_mixed_none_and_str_keys():
    groups = {
        None: [{"retrieval": {"evidence_f1": 1.0}, "causal": {}}],
        "door_width": [{"retrieval": {"evidence_f1": 0.5}, "causal": {}}],
        "": [{"retrieval": {"evidence_f1": 0.0}, "causal": {}}],
    }

    def _group_summary(groups):
        normalized = {}
        for name, records in groups.items():
            normalized.setdefault(_normalize_group_key(name), []).extend(records)
        return {
            name: {"n_questions": len(records)}
            for name, records in sorted(normalized.items())
        }

    summary = _group_summary(groups)
    assert set(summary) == {"none", "door_width"}
    assert summary["none"]["n_questions"] == 2


def test_layout_violation_type_normalizes_none_for_valid_layout():
    # layout_valid_compact has violation_type=None in kg_builder.layout_dataset
    # by design (it's a real "no violation" label, not missing data).
    valid = _layout_violation_type({"layout_id": "layout_valid_compact"})
    invalid = _layout_violation_type({"layout_id": "layout_accessibility_issue"})

    assert valid == "none"
    assert isinstance(invalid, str) and invalid != "none"
    # Must be sortable together without raising TypeError.
    assert sorted([valid, invalid]) is not None
