# Build plan

Build one phase at a time, in order. Read `CLAUDE.md` first, then the phase, then the `docs/SPEC.md` sections it names. **VICTOR** marks a step only a person can do.

| Phase | Result | Target dates (2027) | Status |
| --- | --- | --- | --- |
| 0 | Project runs, secrets are safe | Jan 4 | Done |
| 1 | Labs and aliases defined | Jan 4-6 | Done |
| 2 | Usage data for the five pilot labs | Jan 7-10 | Done |
| 3 | Hacker News comments for the five pilot labs | Jan 11-17 | Done |
| 4 | Hand-labelling files | Jan 18 | To do |
| 5 | Three-model labelling, tested on 500 comments | Jan 19-31 | To do |
| 6 | **Gate A**: labels work | Feb 7 | To do |
| 7 | Aura score and a preview dashboard | Feb 8-14 | To do |
| 8 | All labs, controls, test plan, **Gate B** | Feb 8-21 | To do |
| 9 | Statistical tests | Feb 22 - Mar 14 | To do |
| 10 | Public dashboard that updates weekly | Mar 15-28 | To do |

## Target structure

```text
CLAUDE.md  PLAN.md  README.md  pyproject.toml  .env.example
config/      settings.yaml, labs.yaml, topics.yaml, releases.csv, events.csv
collect/     hackernews.py, openrouter.py, ramp.py, capability.py
label/       prompt.md, schema.py, providers/, run_batch.py, vote.py, cost.py
gold/        guide.md, make_sheet.py, agreement.py, name_swap.py, labels_public.csv
score/       sample.py, aura.py, panel.py
analysis/    plan.md, simulate.py, regress.py, events.py, premium.py
dashboard/   app.py
data/        raw/  labels/  private/   (ignored by git)
             public/                   (weekly totals, committed)
docs/        SPEC.md, DECISIONS.md
tests/       fixtures/
```

---

## Phase 0: Set up the project

- [x] Create `pyproject.toml` with `uv`, Python 3.12. Packages: `httpx`, `tenacity`, `pydantic`, `pyyaml`, `python-dotenv`, `pandas`, `pyarrow`, `duckdb`, `openpyxl`, `scikit-learn`, `anthropic`, `openai`, `mistralai`, `pyfixest`, `wildboottest`, `streamlit`, `altair`. Development: `pytest`, `ruff`, `respx`. (`wildboottest` deferred to Phase 9 — see `docs/DECISIONS.md`.)
- [x] Write `.gitignore` **before any other file is committed**: `.env`, `data/*` except `data/public/`, `gold/*.xlsx`, `gold/private/`, caches and virtual environments.
- [x] Write `.env.example` with names only: `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `MISTRAL_API_KEY`, `OPENROUTER_API_KEY`, `ARTIFICIAL_ANALYSIS_API_KEY`, `HASH_SALT`.
- [x] Write `config/settings.yaml`: study start, seed, sample cap (150), damping constant (20), gate thresholds, spending cap per run.
- [x] Add a GitHub Actions workflow that runs `ruff` and `pytest` on each push. It needs no secrets.
- [x] Write a short `README.md` and an empty `docs/DECISIONS.md`.

**Done when**
- `uv sync`, `uv run ruff check .` and `uv run pytest` all pass.
- A test confirms that `git check-ignore` covers `.env`, `data/raw/x`, `data/labels/x` and `gold/sheet.xlsx`.

**VICTOR:** create the accounts and put the keys in `.env`. Set a spending limit at Anthropic, OpenAI and Mistral. Generate `HASH_SALT` once and keep a copy; changing it breaks account matching.

## Phase 1: Define the labs

Spec: sections 1 and 2.

- [x] `config/labs.yaml`: for each pilot lab, its ID, display name, search aliases, matching expressions, OpenRouter prefixes, FRED series (if any) and page links.
- [x] A matcher that takes comment text and story title and returns the labs named. (`collect/match.py`)
- [x] `config/topics.yaml`: the five topics and whether each counts towards aura.

**Done when**
- [x] Tests cover the traps: "to grok something", the Gemini constellation and the Gemini exchange, a person called Claude, the Opus codec, "Google Maps", and a comment naming two labs.
- [x] **VICTOR** has read the alias list and approved it. (2026-12-16)

## Phase 2: Collect usage

Spec: section 2, OpenRouter rules.

- [x] `collect/openrouter.py`: daily totals since 2025-01-01, in windows of at most 366 days, plus the same by `context_bucket`. Save raw responses with their `as_of` time. Respect both rate limits.
- [x] Build weekly shares per lab, with and without `:free` models. List unmapped prefixes by tokens. (`collect/openrouter_weekly.py`, `collect/openrouter_summary.py`)
- [x] `collect/ramp.py`: the monthly series from FRED.
- [x] `collect/capability.py`: save a dated snapshot of the Artificial Analysis free list. **Start now**, because no history was found and each missed week is lost. Finding the past comes in Phase 8. (**Not yet run — see VICTOR note below.**)

**Done when**
- Weekly shares of all labs plus `other` and unmapped add up to 1, within rounding.
- A lab absent from the top 50 for a week shows as missing, not zero.
- Incomplete weeks are left out.
- Running it twice changes nothing.
- A short summary shows weeks covered, missing weeks and the share of unmapped tokens.

## Phase 3: Collect opinion

Spec: section 2, Hacker News rules.

- [x] First, a **volume report**: announced results per alias and month, without downloading. Show it to Victor. It decides whether the cap of 150 comments per lab and week makes sense. (`collect/hn_volume.py`; Victor approved cap=150 on 2026-12-16.)
- [x] `collect/hackernews.py`: split time windows until each query is under 1,000 results. Resume after an interruption.
- [x] Clean the HTML, hash the username, match the labs, remove duplicates by comment ID, save as Parquet by month.
- [x] `score/sample.py`: the sampling in section 3.

**Done when**
- Rows received equal rows announced for every window, and a test proves a mismatch stops the run.
- A test proves no username reaches the disk.
- The sample has at most one comment per account, lab and week, and the same seed gives the same sample.
- A table shows comments, accounts and sampled pairs per lab and month.

## Phase 4: Prepare hand labelling

Spec: sections 4 and 7.

- [ ] `gold/guide.md`: what each topic and label means, with two invented examples each, and rules for sarcasm, comparisons ("X is worse than Y") and quoted text.
- [ ] `gold/make_sheet.py`: an Excel file of 400 random comments, 80 per pilot lab, with dropdown lists. One row per comment and lab, one column per topic. No model labels anywhere.
- [ ] Split the 400 into 150 for tuning and 250 for testing, at random. Save the split, but don't show it in the sheet.
- [ ] A second sheet of 100 of those comments in a new order, generated no earlier than ten days after the first is complete.
- [ ] An import step that validates the filled sheet and lists bad rows.

**Done when**
- The sheet opens in Excel and Numbers, and a filled sample file imports cleanly.
- **VICTOR** has labelled the 400 comments. Plan for several sittings.

Phase 5 code can be written meanwhile, but don't show Victor any model output until he has finished.

## Phase 5: Label with three models

Spec: section 4.

- [ ] `label/schema.py`: the output format in Pydantic, and the JSON schema each provider accepts.
- [ ] `label/prompt.md`: one prompt for all three models, taken from `gold/guide.md`. Store its version and hash with every label.
- [ ] `label/providers/`: one small client per provider with the same four steps: build, submit, check, fetch. Reasoning off. Save batch IDs so a run can resume.
- [ ] `label/cost.py`: estimate before a run; record real tokens and cost after it.
- [ ] `label/vote.py`: the vote and the comment-level aura label.
- [ ] Tests for the vote: 3-0, 2-1, three-way split, a topic left out by two models, an invalid answer, and comments that contain instructions to the model.

**Pilot run, after Victor's yes:** 10 comments through each provider, then 500.

**Done when**
- At least 98% of answers from each model are valid.
- Real cost per comment is within 50% of the estimate, or the estimate has been corrected. If output is far above 120 tokens, reasoning is probably still on.
- Output tokens, cost and label shares are reported per model.

## Phase 6: Gate A

Spec: section 7. The hand labels must be complete.

- [ ] Improve the prompt on the 150 tuning comments only.
- [ ] `gold/agreement.py`: kappa between Victor's two passes; weighted and macro F1 for each model and for the vote; a confusion table per topic.
- [ ] `gold/name_swap.py`: 200 comments, swapped and unswapped reruns.
- [ ] Run the test on the 250 comments once, with the prompt frozen. Record the result in `docs/DECISIONS.md`, including failures.
- [ ] Export `gold/labels_public.csv`: comment IDs and labels, no text.

**Done when**
- **VICTOR** has done the second pass of 100, at least ten days after the first.
- A one-page report says pass or fail for kappa, F1 and each model's name swap.
- **VICTOR** decides: go on, revise the guide once, or merge the aura topics.

## Phase 7: Score and preview dashboard

Spec: sections 5 and 8.

- [ ] Label the full pilot sample, after Victor's yes to the cost.
- [ ] `score/aura.py` and `score/panel.py`: the weekly table, then `data/public/weekly_scores.csv` with totals only.
- [ ] `dashboard/app.py`: sentiment, attention and usage share per lab over time, a lab filter, and a method page. It reads `data/public/` only.
- [ ] Label it "Preview: descriptive, not evidence that aura drives usage". Add the sentence and credits from section 8.

**Done when**
- Tests check the formulas by hand, including a lab with three comments and a week with none.
- No column in `data/public/` holds an ID, a hash, a username or text, and a test enforces it.
- The report compares sentiment with the capability and price labels.
- Weeks with fewer than 30 aura comments look visibly uncertain on the charts.
- **VICTOR** has reviewed the preview before it goes online.

## Phase 8: All labs, controls and Gate B

Spec: sections 2, 6 and 7.

- [ ] Suggest 12 to 16 labs from OpenRouter share and Hacker News volume. **VICTOR** picks the list.
- [ ] Extend `labs.yaml`, collect and sample. Check names that are ordinary words, such as Meta and Cohere.
- [ ] **Capability history.** Spend at most two sessions testing whether Internet Archive captures of Artificial Analysis pages give weekly scores and prices since January 2025. Zhang and Xu (arXiv 2612.00902) did this and describe chaining the index versions. If it fails, present the alternatives and their gaps to Victor.
- [ ] `config/releases.csv`: lab, date, model, link.
- [ ] `config/events.csv`: draft reputation events with links, and mark any with a release or price change nearby. **VICTOR** approves the list without seeing usage around those dates.
- [ ] Write `analysis/plan.md`: main test, horizon, controls, event list, exclusions, and what counts as a result. **VICTOR** approves it, then commits and tags it `analysis-plan-v1`.
- [ ] Label the new labs, after Victor's yes to the cost. Then check Gate B.

**Done when**
- The weekly table covers every chosen lab, with missing values listed by column.
- 100 comments from the new labs have been spot-checked by **VICTOR**.
- Gate B is reported as pass or fail, with the median number of aura comments per lab.

## Phase 9: Run the tests

Spec: section 6. Needs the tag `analysis-plan-v1`. If Gate B failed, build only the descriptive version.

- [ ] `analysis/simulate.py`: fake panels with a known effect and with none. The code must recover the first and stay near 5% false positives on the second. Also estimate the smallest effect the real panel could detect.
- [ ] `analysis/regress.py`: main test, horizons 1 to 8, reverse test, prompt-size test.
- [ ] `analysis/events.py`: the event study, with the weeks before each event shown.
- [ ] `analysis/premium.py`: unexplained premium per lab, and the part aura accounts for.
- [ ] Checks: without `:free` models, without each lab in turn, and against Ramp.

**Done when**
- Simulated tests pass before real data is used.
- Every result has a confidence interval, the number of labs and weeks, and a wild bootstrap p-value.
- Anything not in `analysis/plan.md` is labelled "exploratory".
- The write-up states the week-4 result first, whatever it is.

## Phase 10: Public dashboard with weekly updates

Spec: section 8.

- [ ] Add the results, method, limits and label guide to the dashboard.
- [ ] A scheduled GitHub workflow in two parts. Monday: collect last week, sample, submit the batches. Tuesday: fetch, vote, score, commit the weekly totals.
- [ ] Between the two, store only batch IDs. Rebuild the sample from Hacker News with the same seed. **Don't use workflow artifacts for comments or labels**, since others can download them from a public repository.
- [ ] Put the keys and the salt in GitHub secrets. Workflows with secrets never run on pull requests from forks.
- [ ] A spending cap per run: above it, the workflow stops and fails visibly.
- [ ] If a source fails, keep last week's data and show its date. Never publish a partial week.

**Done when**
- Two weekly runs have finished without help.
- A forced failure leaves the dashboard up, with an honest "last updated" date.
- **VICTOR** has approved the final text and published it.

Victor's yes to this phase's budget covers the weekly runs up to the cap.

---

## Starting a session

Paste this into Claude Code, changing the number:

> Read CLAUDE.md, then Phase 0 in PLAN.md and the spec sections it names. Tell me your approach and any question in a few lines. After I agree, build only that phase, check every "done when" item, and stop.
