# JobLens

JobLens is a deployed HTTP API that turns a pasted job posting into structured JSON: company, location, work mode, salary range, required skills, and discipline.

**Built with:** Python, FastAPI, Pydantic, the Anthropic SDK (Claude Sonnet), Docker, Fly.io.

## Example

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
  "required_skills": ["Go", "Python", "TypeScript", "React"],
  "discipline": "fullstack"
}
```

## Results

- **Accuracy:** an eval suite of 8 real postings, each run 3 times, went from 93.8% to **100%** (144/144) after two targeted fixes, each made against a failing check.
- **Cost:** about **$0.007 per request**.
- **Speed:** **1.7 s** median response once warm; about 4 s extra on the first request after idle.

## Highlights

- **Measured, not guessed.** Every prompt or schema change was made against a failing eval and logged with its before/after score.
- **The model reports; code applies business rules.** The model returns only what the posting states; defaults like currency live in tested code.
- **Built for production.** API-key auth, a predictable error contract, per-request cost logging, a monthly spend cap, and scale-to-zero hosting.
- **Secrets stay out of the repo.** Keys come from 1Password at runtime and Fly secrets in production.

Full measurements, eval method, known limits, and design decisions: [docs/details.md](docs/details.md).

## Run it locally

Requires [uv](https://docs.astral.sh/uv/) and the [1Password CLI](https://developer.1password.com/docs/cli/). Put `op://` references for `ANTHROPIC_API_KEY` and `JOBLENS_API_KEY` in `.env`, then:

```bash
op run --env-file=.env -- uv run fastapi dev                 # server on http://localhost:8000
op run --env-file=.env -- uv run pytest                      # tests
op run --env-file=.env -- uv run python -m evals.run         # eval (~$0.17)
```
