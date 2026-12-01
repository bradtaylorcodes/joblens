# JobLens

JobLens is an HTTP API that turns a pasted job posting into structured JSON: company, location, work mode, salary range, required skills, and discipline.

```bash
jq -Rs '{text: .}' tests/fixtures/posting_2.txt |
  curl -s https://joblens.fly.dev/extract \
    -H "X-API-Key: $JOBLENS_KEY" \
    -H "Content-Type: application/json" \
    -d @-
```

```json
{
  "work_mode": "remote",
  "company": "Honeycomb",
  "location": "United States",
  "salary_min": 160000,
  "salary_max": 180000,
  "salary_currency": "USD",
  "required_skills": [
    "Go",
    "Python",
    "TypeScript",
    "React"
  ],
  "discipline": "fullstack"
}
```

## Results

| What | Result | Sample |
|------|--------|--------|
| Targeted eval checks | 51/60 → **60/60**, no regressions on the original 84 | 4 postings × 3 runs (20 new labels); original 84 = 28 labels on 5 postings × 3 runs |
| `company` | 21/24 → **24/24** | 8 postings × 3 runs; fixed by Fix 1 |
| `required_skills` | 0/6 → **6/6** | 2 postings (one a variant of the other) × 3 runs; across both fixes |
| Cost per request (posting_2) | **$0.006576** (2838 input / 90 output tokens) | same on all 5 warm requests, posting_2 |
| Warm latency, server | **1.73 s** median, range 1.62–3.08 s | median of 5 |
| Cold start (added on first request after idle) | **about 4 s** (4.0–5.1 s) | n = 3 |

Also measured: overall eval 135/144 → 144/144; warm client total 1.83 s median (5 requests), and the median of per-request client − server differences (network + proxy) is 0.13 s; a full eval run costs $0.16–$0.17 (3 runs logged); the $5 spend cap covers about 760 posting_2-sized requests (longer postings cost more).

Latency and cost were measured against the deployed service (commit 60b9274, Fly v7, 2026-12-01). Eval scores come from `evals/results/` and the eval log in `NOTES.md`.

## How it's evaluated

`evals/run.py` runs every case in `evals/cases.json` (8 postings, in `tests/fixtures/`) 3 times against the live model and scores each labelled field separately. Strings match case-insensitively; everything else must match exactly. `required_skills` is graded differently: each case lists terms that must appear (`include`, e.g. TypeScript, React) and terms that must not (`exclude`, e.g. "AI tools", "product managers", "years"), matched as substrings.

Each change was made against a failing eval and logged with its commit:

| Commit | Change | Overall | Targeted checks |
|--------|--------|---------|-----------------|
| 4014067 | Baseline | 135/144 (93.8%) | 51/60 (85.0%) |
| 241db5a | Fix 1: `company: str \| None` | 140/144 (97.2%) | 56/60 (93.3%) |
| 23c6b23 | Fix 2: define required skills in the prompt | 144/144 (100%) | 60/60 (100%) |

- **Fix 1 (schema gap).** A recruiter posting with no employer name returned `company: ''` on all 3 runs, because `company: str` couldn't express "not stated." Making it nullable took `company` from 21/24 to 24/24.
- **Fix 2 (prompt gap).** Every `required_skills` failure was an exclude match: the model listed things like "AI tools" and "product managers" as skills. The includes were always met. The prompt now defines a skill as a named language, framework, tool, or engineering practice. `required_skills` went to 6/6 with no exclude hits.
- **What isn't credited.** After Fix 1, `required_skills` also moved from 0/6 to 2/6 with no prompt change. That's either run-to-run variation or a side effect of the schema change, so it isn't attributed to either fix.

### What the eval can't detect yet

- **The next regression or improvement.** At 144/144 the eval is saturated. It needs new cases (a recruiter DM, skills labels for the recruiter posting, a multi-role message) before it can measure another change.
- **Fields left unlabelled because several answers are correct.** `location` is labelled on only one posting (posting_5, so 3 scored runs). Postings 1–4 list "Remote", "Remote - United States", or several cities, and exact match would fail equivalent answers like "Remote (US)" vs. "United States". `discipline` on posting_3 (backend vs. fullstack), `work_mode` on posting_5 (hybrid vs. remote), and `salary_currency` on posting_5 ("CAD" vs. "CA$") are left out for the same reason.
- **Skills outside the include/exclude lists.** `required_skills` is labelled on 2 postings, and only the listed terms are checked. A missing skill not in `include`, or a junk entry not in `exclude`, passes.
- **Multi-role postings.** There's no case yet, and no decision on whether to pick one role or reject the posting.
- **Rare failures.** 3 runs per case won't reliably catch a failure that happens less often than that.

## Design decisions

- **Anthropic SDK directly, structured outputs.** `joblens/extract.py` calls `client.messages.parse(..., output_format=JobPosting)` with the Pydantic schema in `joblens/schema.py`, so the response is validated JSON rather than parsed text. No LLM framework. The model is `claude-sonnet-5-5`, set in `joblens/config.py`.
- **The model reports; code applies business rules.** The prompt says to return null for anything not stated and never guess. Defaulting a missing `salary_currency` to USD is a business rule, so it lives in `normalize()`, a pure function tested offline, not in the prompt.
- **A predictable error contract.** Every error is `{"detail": "..."}`:

  | Status | When |
  |--------|------|
  | 401 | Missing or wrong `X-API-Key` |
  | 422 | Invalid input (empty, or over `MAX_TEXT_CHARS`), or the model refused or hit the token limit |
  | 500 | Server has no `JOBLENS_API_KEY` configured |
  | 502 | Model returned no structured output, or other upstream error |
  | 503 | Upstream rate limited |
  | 504 | Upstream timed out |

  Upstream errors get generic messages so provider internals don't leak. Failed calls still log token usage and cost, because they still cost money.
- **Scale to zero.** `fly.toml` sets `min_machines_running = 0` with auto stop/start, so an idle service costs nothing. The trade-off is a cold start: the first request after idle waits about 4 s longer (4.0–5.1 s, n = 3, measured as cold − warm on `/docs`) while a machine boots, on top of the normal request time.
- **API key plus a spend cap.** `/extract` requires an `X-API-Key` header, compared in constant time. Behind that, an Anthropic workspace spend cap of $5/month limits total API spend. That's about 760 posting_2-sized requests; longer postings cost more.
- **Secrets never touch disk or the repo.** `.env` holds only 1Password `op://` references, and `op run` injects the real values at runtime. In production the keys are Fly secrets. The container runs as a non-root user.
- **Every request is logged with its cost.** Middleware logs method, path, status, latency, tokens, and `cost_usd` for each request, using the prices in `joblens/pricing.py`.

## Run it locally

Requires [uv](https://docs.astral.sh/uv/), the [1Password CLI](https://developer.1password.com/docs/cli/) (`op`), and Docker for the container check.

1. Create `.env` with 1Password references (not raw values):

   ```
   ANTHROPIC_API_KEY=op://<vault>/<item>/<field>
   JOBLENS_API_KEY=op://<vault>/<item>/<field>
   ```

   Plain `uv run --env-file .env` won't work: it sends the literal `op://` string. Always go through `op run`.

2. Start the server (http://localhost:8000):

   ```bash
   op run --env-file=.env -- uv run fastapi dev
   ```

   Then send the curl example above with `JOBLENS_KEY` set to your JobLens key. Each `/extract` call hits the live API.

3. Tests (`tests/test_extract.py` calls the live API; the rest run offline):

   ```bash
   op run --env-file=.env -- uv run pytest
   ```

4. Eval (calls the live API; $0.16–$0.17 per run in the eval log):

   ```bash
   op run --env-file=.env -- uv run python -m evals.run
   ```

5. Container check, at no API cost. With a dummy Anthropic key, `/extract` returns 502:

   ```bash
   docker build -t joblens .
   docker run --rm -p 8080:8080 -e JOBLENS_API_KEY=test -e ANTHROPIC_API_KEY=dummy joblens
   ```
