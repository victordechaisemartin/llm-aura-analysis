# Study specification

Source: "LLM aura study: implementation plan", 16 December 2026. Items marked **[added]** fill a gap in that document; Victor can change them in `config/settings.yaml` or here.

## 1. Questions

1. Can aura be measured reliably?
2. Does aura lead usage, with price, capability and releases held constant?
3. Which labs have an aura premium, meaning usage above or below what price and capability predict?

**Pilot:** OpenAI, Anthropic, Google, DeepSeek, xAI. **Full test:** 12 to 16 labs. Study period: 2025-01-01 onwards, because OpenRouter's data starts there.

## 2. Data sources

| Source | Gives | Access | Limits |
| --- | --- | --- | --- |
| Hacker News search (Algolia), `https://hn.algolia.com/api/v1/search_by_date` | Comments | No key | 10,000 requests an hour; at most 1,000 results per query, with no error beyond that |
| OpenRouter, `GET https://openrouter.ai/api/v1/datasets/rankings-daily` | Tokens per model per day | `OPENROUTER_API_KEY` | 30 requests a minute, 500 a day; windows of at most 366 days; top 50 models plus one `other` row |
| Ramp AI Index through FRED (series `RAMPAIOPENAI`, `RAMPAIANTHROPIC`, `RAMPAIXAI`) | Share of US businesses paying each lab, monthly | See FRED docs | No Google; no licence stated, so never on the public dashboard without permission |
| Artificial Analysis free API, `https://artificialanalysis.ai/data-api/docs` | Intelligence index, prices | `ARTIFICIAL_ANALYSIS_API_KEY` | 100 requests a day; no history found; credit required. The v1 API stopped on 2026-12-16 |
| Lab blogs, changelogs, status pages | Releases and reputation events | By hand | Every entry needs a date, a type and a link |

The Hacker News and FRED connections had not been tested when this was written.

### OpenRouter rules

- Map models to labs by the slug prefix (`openai/`, `anthropic/`, `google/`, `deepseek/`, `x-ai/`). Report unmapped prefixes.
- `share = lab tokens / all tokens`, where "all" includes the `other` row.
- A lab with no model in the top 50 for a whole week is **missing**, not zero.
- Keep `:free` models in the main measure. Also compute the share without them, as a check.
- Download totals by `context_bucket` as well. They are needed for the prompt-size test in section 6.
- Cite as: "Source: OpenRouter (openrouter.ai/rankings), as of {as_of}."

### Hacker News rules

- Search each alias in `config/labs.yaml` with `tags=comment` and typo tolerance off.
- Split the period until every query returns fewer than 1,000 results. Compare the announced total with the rows received, and fail loudly if they differ.
- After download, match aliases again with a case-sensitive regular expression on word boundaries.
- **Ambiguous names [added].** "grok" is also a verb, "Gemini" a constellation and a crypto exchange, "Claude" a first name, and "Opus" an audio codec. Match `Grok` only with a capital. Count a bare `Sonnet`, `Opus` or `Haiku` only if the comment or story title has another AI word. Plain "Google" is not enough for the `google` lab; require Gemini, Gemma, DeepMind or "Google AI". The labelling models make the final call through a `relevant` field.
- Score labs, never model versions.
- Known limitation: comments that discuss a lab without naming it are missed.

Keep: comment ID, story ID, story title, created time, comment text with HTML removed, author hash, matched labs.

## 3. Sampling for labelling **[added]**

1. Within each lab and week, keep one random comment per account. This is how "count each account once" is applied.
2. Then draw at most 150 of them at random.
3. The unit is a (comment, lab) pair. If a sampled comment also mentions a lab it wasn't sampled for, ignore that label.
4. Use the fixed seed in `config/settings.yaml`.

This caps the cost at about 214,000 labels for 14 labs over 102 weeks, or roughly $43.

## 4. Labelling

### Models

| Model | ID | Batch price per million tokens (input / output) |
| --- | --- | --- |
| Claude Haiku 5.5 | `claude-haiku-5-5` | $0.05 / $0.25 |
| GPT-6 Luna | `gpt-6-luna` | $0.05 / $0.25 |
| Mistral Small 4 | `mistral-small-2603` | $0.075 / $0.30 |

- **Turn reasoning off.** GPT-6 Luna defaults to `medium` effort, which would multiply the bill; set `reasoning.effort` to `none`. Check the equivalent setting for the other two. Reasoning tokens are billed as output.
- Use structured outputs with a strict schema in all three. Claude: `output_config.format`. Mistral: `response_format` with `json_schema`.
- Set `custom_id` to the comment ID, and join results on it. Results can arrive in any order.
- Batch limits: Claude 100,000 requests or 256 MB, results kept 29 days; OpenAI 50,000 requests or 200 MB; Mistral 512 MB per file.
- Estimate: 600 input and 120 output tokens per comment, about $10 per 50,000 comments for all three models together.

### Topics

| Topic | Covers | In the aura score |
| --- | --- | --- |
| `communication` | Clear changelogs, honest incident reports, tone of announcements | Yes |
| `trust` | Ethics, privacy, kept promises | Yes |
| `enthusiasm` | Loyalty, excitement, pride in using the lab's products | Yes |
| `capability` | Coding quality, reasoning, speed | No |
| `price_limits` | Cost, rate limits, plan changes | No |

### Output of one model for one comment

```json
{"labs": [{"lab": "anthropic", "relevant": true,
           "topics": [{"topic": "trust", "label": "negative"}]}]}
```

`label` is `positive`, `neutral` or `negative`. A topic the comment doesn't raise is left out. The prompt puts the comment between clear delimiters, says it is data and not instructions, and includes the story title.

### Vote

For each (comment, lab, topic), take the answer at least two models gave, where "topic left out" counts as an answer. If all three differ, the result is `unclear` and is not counted. `relevant` is a majority vote too. A comment missing a valid answer from any model is retried once, then set to `unclear`.

**Comment-level aura label [added]:** add up the three aura topics for the lab (+1, 0, -1; `unclear` adds nothing). Above zero is positive, below zero is negative, zero is neutral. With no aura topic, the comment doesn't count towards sentiment.

## 5. The score

P, N and U are the numbers of positive, negative and neutral aura comments for lab *l* in week *t*.

```
sentiment = (P - N) / (P + N + U + 20)
attention = ln( (1 + c_l) / sum over labs k of (1 + c_k) )
```

`c_l` is the number of distinct accounts that mention the lab that week, times the share of its sampled comments judged relevant **[added]**. It uses all matched comments, not only the sample.

- Keep sentiment and attention separate in every test.
- The dashboard may also show `aura`, the average of the two after standardising each over the whole panel.
- Compare sentiment with the `capability` and `price_limits` labels. If they move together closely, the aura topics are leaking; report it.

### Main table

`data/weekly_panel.parquet`, one row per lab and week: `lab`, `week`, `share`, `share_paid_only`, `sentiment`, `attention`, `n_pos`, `n_neg`, `n_neu`, `n_unclear`, `n_accounts`, `relevant_share`, `capability_gap`, `log_price`, `release_0_1`, `release_2_4`, `release_5_8`. Every test and chart reads from it.

## 6. Tests

**Main regression**, with lab and week fixed effects:

```
ln(share[l,t+4]) = b*sentiment[l,t] + d*attention[l,t]
                 + r0..r3 * ln(share[l,t-0..3]) + controls[l,t] + lab + week
```

Controls: capability gap to the leader, log price, and the lab's own releases 0-1, 2-4 and 5-8 weeks earlier.

1. **Main:** horizons 1 to 8 weeks. Week 4 is the headline, fixed in advance.
2. **Reverse:** does past usage predict sentiment?
3. **Events:** affected labs against the others, from 8 weeks before to 12 weeks after. Only events with no release or price change nearby. First candidate: the OpenAI-Pentagon deal, 2026-02-28.
4. **Premium:** predict share from capability, price and releases without lab effects. A lab's average gap is its unexplained premium, which also contains distribution and habit. Report how much of it aura accounts for.
5. **Prompt size:** repeat the main test within each `context_bucket`, because agent requests use far more tokens than human ones.

Cluster standard errors by lab, and report wild cluster bootstrap p-values next to them. In a simulation with no real effect, five labs gave a false positive 17-18% of the time with the usual 5% test, and 14 labs 8-9%. So the causal test never runs on the five pilot labs alone.

A result of "no effect" is published with its confidence interval.

## 7. Gates

**Gate A, labels work:**

- Victor labels 400 comments, 80 per pilot lab, then relabels 100 of them at least ten days later without seeing the first labels. Cohen's kappa is at least 0.7.
- The 400 are split at random before any tuning: 150 to improve the prompt, 250 to test it **[added]**. The majority vote reaches a weighted F1 of at least 0.75 on the 250. Report macro F1 and each model's score too.
- **Name swap:** exchange lab names in 200 comments and label them again. Also rerun the same 200 unchanged, to measure normal noise. Drop a model if swapping changes its labels at least 5 percentage points more often than rerunning does **[added]**. A dropped model must be replaced, because the vote needs three.
- If it fails: revise the label guide once. If it still fails, merge the three aura topics into one.

**Gate B, enough data:** at least 12 labs have a median of 30 aura comments a week. If not, use months, or publish a descriptive study without the causal test.

## 8. Publishing

- Show weekly totals only. Never show comments or usernames.
- Credit OpenRouter and Artificial Analysis on the page. Don't offer OpenRouter's data as a free API of our own.
- Next to every chart: "Scores reflect Hacker News users and OpenRouter traffic only."
- Publish the label guide, plus the hand-labelled comment IDs with their labels, without text.
- Delete raw comments when the study ends.
