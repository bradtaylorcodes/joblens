"""Tests for the eval grader; no API calls."""

from evals.run import Run, score
from joblens.schema import JobPosting


def posting(**overrides) -> JobPosting:
    fields = dict(
        work_mode="remote",
        company="Acme",
        location=None,
        salary_min=None,
        salary_max=None,
        salary_currency=None,
        required_skills=[],
        discipline="backend",
    )
    return JobPosting(**(fields | overrides))


def run(expected: dict, posting: JobPosting | None, error: str | None = None) -> Run:
    return Run("f.txt", expected, posting, error, None, 0.0)


def skills_score(spec: dict, skills: list[str]):
    expected = {"required_skills": spec}
    return score([run(expected, posting(required_skills=skills))])["required_skills"]


SPEC = {"include": ["typescript", "React"], "exclude": ["years", "AI tools"]}


def test_skills_pass_on_case_insensitive_substrings():
    s = skills_score(SPEC, ["TypeScript 5", "react.js", "GraphQL"])
    assert (s.passes, s.total, s.failures) == (1, 1, [])


def test_skills_fail_reports_only_missing_includes():
    s = skills_score(SPEC, ["TypeScript", "GraphQL"])
    assert s.passes == 0
    assert s.failures == [("f.txt", {"missing": ["React"], "excluded": []})]


def test_skills_fail_reports_only_matched_excludes():
    s = skills_score(SPEC, ["TypeScript", "React", "5+ years Python"])
    assert s.passes == 0
    assert s.failures == [("f.txt", {"missing": [], "excluded": ["years"]})]


def test_skills_fail_reports_both():
    s = skills_score(SPEC, ["React", "Using ai Tools"])
    assert s.failures == [
        ("f.txt", {"missing": ["typescript"], "excluded": ["AI tools"]})
    ]


def test_skills_empty_list_fails_includes():
    s = skills_score(SPEC, [])
    assert s.failures == [
        ("f.txt", {"missing": ["typescript", "React"], "excluded": []})
    ]


def test_skills_empty_spec_passes():
    s = skills_score({"include": [], "exclude": []}, ["anything"])
    assert s.passes == 1


def test_skills_error_run_fails():
    expected = {"required_skills": SPEC}
    s = score([run(expected, None, "<error: boom>")])["required_skills"]
    assert s.passes == 0
    assert s.failures == [("f.txt", SPEC, "<error: boom>")]


def test_other_fields_keep_exact_match():
    expected = {"company": "acme", "discipline": "frontend"}
    scores = score([run(expected, posting())])
    assert scores["company"].passes == 1
    assert scores["discipline"].passes == 0
