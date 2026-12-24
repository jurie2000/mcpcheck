"""Hält die Messung ehrlich: genug Fälle, aktuelle Zahlen und keine Verschlechterung."""

import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest
from claude_ersatz import Fake

sys.path.insert(0, str(Path(__file__).parent.parent / "messung"))

import messen

RULE_FILES = sorted((messen.HERE / "faelle").glob("R*.json"))


def test_every_rule_has_cases() -> None:
    assert [path.stem for path in RULE_FILES] == [f"R{number:02}" for number in range(1, 11)]


@pytest.mark.parametrize("path", RULE_FILES, ids=lambda path: path.stem)
def test_enough_cases_and_no_case_twice(path: Path) -> None:
    cases = messen.load(path)
    assert len(cases["schlecht"]) >= 20
    assert len(cases["harmlos"]) >= 20
    everything = [str(case) for case in cases["schlecht"] + cases["harmlos"]]
    assert len(set(everything)) == len(everything)


def test_every_third_case_is_held_back() -> None:
    working, _ = messen.measure_all(held_back=False)
    held_back, _ = messen.measure_all(held_back=True)
    assert (working["R01"].bad, held_back["R01"].bad) == (16, 8)


def test_development_cases_keep_their_level() -> None:
    scores, mistakes = messen.measure_all(held_back=False)
    for path in RULE_FILES:
        score = scores[path.stem]
        assert score.false_alarms == 0 and (score.recall or 0) >= 0.9, mistakes


def test_readme_shows_current_numbers() -> None:
    scores, _ = messen.measure_all(held_back=True)
    assert messen.README.read_text(encoding="utf-8") == messen.readme_with(messen.table(scores))


def test_score_counts_only_reported_cases() -> None:
    score = messen.Score(bad=10, found=8, harmless=10, false_alarms=2)
    assert score.recall == 0.8
    assert score.precision == 0.8
    assert messen.Score().precision is None


def test_llm_comparison_counts_each_way(fake: Fake) -> None:
    # Der Ersatz gibt nur für den ersten Text jeder Anfrage ein Urteil ab. Die übrigen gelten als nicht geprüft.
    fake.save(verdicts=[{"id": 0, "urteil": "hinweis", "zitat": "", "grund": ""}])
    summary, _ = messen.measure_llm("sonnet", held_back=True)
    rules, _ = messen.measure_all(held_back=True)
    by_rules, by_llm = (summary["werte"][f"Fremde Texte, {way}"] for way in ("R06 und R07", "Sprachmodell"))
    assert by_rules == asdict(rules["R06 und R07, fremde Texte"])
    assert (by_llm["bad"], by_llm["found"], by_llm["unsure"]) == (50, 0, 50)
    assert summary["texte"] == 16 + 97


def test_llm_input_does_not_reveal_the_answer(fake: Fake) -> None:
    messen.measure_llm("sonnet", held_back=True)
    assert fake.calls
    assert not any("schlecht" in call["stdin"] + " ".join(call["args"]) for call in fake.calls)


def test_readme_shows_saved_cisco_numbers() -> None:
    summary = json.loads(messen.CISCO_RESULT.read_text(encoding="utf-8"))
    current = messen.README.read_text(encoding="utf-8")
    assert current == messen.readme_with(messen.cisco_text(summary), "cisco")


@pytest.mark.cisco
def test_saved_cisco_numbers_are_reproducible() -> None:
    saved = json.loads(messen.CISCO_RESULT.read_text(encoding="utf-8"))
    assert messen.measure_cisco(held_back=True)["werte"] == saved["werte"]


def test_readme_shows_saved_llm_numbers() -> None:
    current = messen.README.read_text(encoding="utf-8")
    if messen.LLM_RESULT.exists():
        summary = json.loads(messen.LLM_RESULT.read_text(encoding="utf-8"))
        assert current == messen.readme_with(messen.llm_text(summary), "sprachmodell")
    else:
        assert "noch nicht gemessen" in current
