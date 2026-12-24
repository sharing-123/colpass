# Contributing

```
pip install -e ".[test]"
pytest
```

An operation counts as supported once `tests/test_frame.py` runs it on all four engines and checks both the values and the passport. If a unit cannot be known, the answer is no unit. A guess that is right most of the time is still a bug.

Every refusal needs a test that triggers it and a nearby case that stays quiet. Error messages name the column, both units and where each came from.

The format in `docs/spec-v1.md` changes only with a new version number. Numbers in the README come from `showcase/evidence.py`, so change the script and rerun it instead of editing the text.
