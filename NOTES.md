# Notes

## Eval log

| date | commit | change | overall | new checks | cost |
|------|--------|--------|---------|------------|------|
| 2026-11-29 | 4014067 | baseline (targeted cases) | 135/144 (93.8%) | 51/60 (85.0%) | $0.17 |
| 2026-11-30 | 241db5a | Fix 1: `company: str \| None` | 140/144 (97.2%) | 56/60 (93.3%) | $0.17 |
| 2026-11-30 | 23c6b23 | Fix 2: define required skills in prompt | 144/144 (100%) | 60/60 (100%) | $0.16 |

Baseline failures (all 9 in new cases; original 84 checks at 84/84):
- company 21/24: posting_6_recruiter returned `''` ×3. Spec gap: `company: str` can't express "not stated". Fix 1.
- required_skills 0/6: include always met (`missing: []`), and every failure was an exclude match. Model error: the prompt doesn't define a skill. Fix 2. Exclude hits over 6 runs: AI tools 6, product managers 4, years 4, ambiguity 0.

Fix 1 result: company 21/24 → 24/24 (posting_6 now null). Credit Fix 1 with +3 only. required_skills also moved 0/6 → 2/6 (posting_2_competitive passed 2 of 3 runs) with no prompt change: run-to-run variation, or a side effect of the schema change. It isn't attributable. Exclude hits over 6 runs: AI tools 4, product managers 3, years 2.

Fix 2 result: required_skills 2/6 → 6/6 (0/6 at baseline), no exclude hits, includes always met. Original 84 checks still 84/84, so no regressions. Overall 144/144: the eval is saturated again, so it needs new cases (Atos DM, posting_6 skills labels, multi-role) before it can measure the next change.

## Measurements (deployed 60b9274 as Fly v7, 2026-12-01, client: Fedora)
Cold start (cold /docs − warm /docs), n=3: 5.08, 4.05, 4.00 s (median 4.05)
  (one extra round discarded: machine was still "stopping", not "stopped")

Warm /extract, posting_2, n=5:

| # | client total | server latency | input | output | cost_usd |
|---|--------------|----------------|-------|--------|----------|
| 1 | 3.249 | 3.078 | 2838 | 90 | 0.006576 |
| 2 | 1.785 | 1.621 | 2838 | 90 | 0.006576 |
| 3 | 1.717 | 1.627 | 2838 | 90 | 0.006576 |
| 4 | 1.826 | 1.734 | 2838 | 90 | 0.006576 |
| 5 | 1.960 | 1.832 | 2838 | 90 | 0.006576 |

Median client total: 1.83 s · median server latency: 1.73 s · server range: 1.62–3.08 s
Client − server (network + proxy) median: 0.13 s
Cost per request: $0.006576 on all 5 (2838 in / 90 out) · $5 cap ≈ 760 calls

README example output: one POST /extract of posting_2 to the deployed service, 2026-12-01T21:30:43Z (Fly v7, 60b9274). Server log: status=200 latency=2.137s input_tokens=2838 output_tokens=90 cost_usd=0.006576. Not part of the n=5 above.

Spend cap: Anthropic workspace spend limit of $5/month, set in Lesson 5; confirmed still set 2026-12-01.

## Eval fields left out for now

## Eval targets (cases to add next)

- **"Competitive salary" only**: no numbers stated. Expect `salary_min`/`salary_max` = null. Tests the "return null" prompt line, which the current eval can't measure (only 3 null labels).
- **Recruiter posting, no company name**: `company` will be `str` or null in the case that no company name is posted. This is common for recruiter messages.
- **Multi-role message: which role does JobLens extract**: should we pick one or just go ahead and reject the posting?
- **Onsite role**: no current case is labelled `onsite`, so that enum value is untested.

### Per-posting omissions

- In posting_1.txt the `location` field was left off because the only stated location is "Remote" plus a list of excluded US states. The model could reasonably return "Remote", "United States", "Remote (US)", or `null` (treating "Remote" as a work mode, not a location).
- In posting_2.txt the `location` field was left off because "Remote - United States" could come back verbatim or as "United States" / "Remote (US)". Both are correct, but exact match would fail one of them.
- In posting_3.txt the `location` field was left off because it lists three cities (Colorado Springs, CO; Aurora, CO; Los Angeles, CA) with no canonical order or separator. The qualifications also contradict the header by saying El Segundo, CA instead of Los Angeles.
- In posting_3.txt the `discipline` field was left off because the title is just "Software Engineer III" and the qualifications ask for "experience with both frontend and backend" (Spring Boot plus React/Vue/Redux). "backend" and "fullstack" are both defensible.
- In posting_4.txt the `location` field was left off because it lists four cities (San Francisco, CA; New York City, NY; Sunnyvale, CA; Seattle, WA). Order, separators, and abbreviations would all have to match exactly.
- In posting_5.txt the `work_mode` field was left off because the role is "available either in an office or a remote location." Office-assigned staff are hybrid (50% in office), but remote staff are fully remote, so "hybrid" and "remote" are both defensible.
- In posting_5.txt the `salary_currency` field was left off because the posting writes "CA$172,000 - CA$258,000" and the schema doesn't require ISO codes. The model could return "CAD" or "CA$".

### required_skills
