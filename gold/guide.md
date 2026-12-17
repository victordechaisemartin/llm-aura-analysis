# Hand-labelling guide

You are reading a Hacker News comment that mentions one AI lab. Label it for that lab only. If the comment mentions several labs, there is one row per lab; each row judges only its own lab.

The examples in this guide are **invented**, not real comments. Do not copy judgments from them mechanically.

## Step 1: is the comment relevant to this lab?

Set `relevant` to `yes` if the comment really is about this lab's work, model, company or people. Set it to `no` if the match is a false positive, for example:

- "to grok something" — the verb, not xAI's model.
- "Gemini constellation" or "Gemini exchange" — not Google's model.
- "my friend Claude" — a person, not Anthropic's model.
- "the Opus codec" — audio format, not a Claude model.
- "Google Maps" — Google product with no AI content.

If `relevant` is `no`, leave every topic column blank.

## Step 2: pick a label per topic that the comment raises

For each of the five topics, pick `positive`, `neutral` or `negative`. **Leave the column blank if the comment doesn't raise the topic.** Blank is not a label; it means "the comment is silent on this".

| Topic | What it covers |
| --- | --- |
| `communication` | Clear changelogs, honest incident reports, tone of announcements and blog posts, how the lab talks to users. |
| `trust` | Ethics, privacy, security, promises kept or broken, safety stances, treatment of staff or partners. |
| `enthusiasm` | Loyalty, excitement, pride or fondness about using the lab's products. "I love shipping with it" or "I hate that I keep going back". |
| `capability` | Coding quality, reasoning, speed, accuracy, context length, tool use. Anything about **what the model can do**. |
| `price_limits` | Cost per token, subscription price changes, rate limits, quotas, plan changes. |

`capability` and `price_limits` **do not count towards aura** in the score; the hand labels are only used to check that sentiment on aura topics doesn't just track them.

### Topic examples (invented)

**`communication`**
- positive — "Their release notes actually say what changed and why. Refreshing."
- negative — "Another silent nerf. The changelog says 'bug fixes' and now the output is half as long."

**`trust`**
- positive — "They published the full incident report within 24 hours and credited the external researcher."
- negative — "Training on my repo without asking is not a bug, it's the business model."

**`enthusiasm`**
- positive — "I've shipped more side projects this year than in the last five. I'm having fun again."
- negative — "I keep paying out of spite at this point. I don't know why I don't just switch."

**`capability`**
- positive — "Finally one that doesn't butcher a 2k-line refactor. Passed on the first try."
- negative — "Still can't count the Rs in strawberry. Garbage at structured output too."

**`price_limits`**
- positive — "Price cut 50% and the free tier still works. Made my hobby bot actually sustainable."
- negative — "Hit the rate limit at 10am local time three days running. On the paid plan."

## Rules for tricky cases

**Sarcasm.** Label what the writer means, not what the words say. "Oh great, another 'safety' feature that breaks my pipeline" is a negative `trust` (or `capability`) label, not a positive one. If you are not sure the sarcasm is intended, label by the surface reading and add a short note in the `notes` column.

**Comparisons ("X is worse than Y").** Each row is about one lab only. A comment "Claude writes better code than GPT" gives:
- For the `anthropic` row: positive `capability`.
- For the `openai` row: negative `capability`.

A comparison that is a complaint about a competitor is still a positive-for-us signal. "Thank god Anthropic isn't scraping like OpenAI" is positive `trust` for `anthropic`, negative `trust` for `openai`.

**Quoted text.** If the writer is quoting someone else (`>` block, "they said...", "the CEO wrote..."), label the writer's attitude, not the quote. "Dario said 'we will cure cancer'. Of course he did." is negative `trust` for `anthropic`, not positive. A bare quote with no reaction stays blank.

**Price or capability wrapped in enthusiasm.** "Cheap enough that I use it for every commit now — love it" counts as positive `price_limits` **and** positive `enthusiasm`. Topics are not mutually exclusive.

**Future complaints.** Speculation ("they'll probably raise prices soon") is too weak on its own. Leave blank unless the writer takes a clear stance.

**Mixed sentiment on one topic.** If the writer is clearly both positive and negative about the same topic in the same comment, pick `neutral`. Use `notes` sparingly to explain.

**Off-topic rants.** A long comment that happens to name the lab once in a list isn't about the lab. Mark `relevant: no` and move on.

## Workflow

1. Read the story title (context).
2. Read the comment.
3. Set `relevant`.
4. If `relevant: yes`, scan the five topics in order. Leave blank unless the comment clearly raises the topic.
5. Save after each batch of ~50 rows so you can stop and resume.

The second pass is 100 of these same comments, in a new order, at least ten days later. Do not look at the first labels while doing the second pass; disagreement between the two is what the kappa test measures.
