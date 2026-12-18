# AI review of 50 paired support questions

**One AI evaluator. Zero human participants.** This exploratory review uses 100 local Qwen3 drafts from the [paired experiment](COMPARISON.md). It does not measure customer satisfaction or human preference.

## Would the evaluator send the reply as written?

The evaluator preferred the draft with retrieval on **27 of 50** questions and the draft without retrieval on **2 of 50**. On one question both were equally good. On **20 of 50** neither was suitable to send. All 50 pairs are included in these counts.

## How well did replies follow the reference policy?

Of 50 drafts with retrieval, **31** were supported, 11 contained an unsupported claim and 8 were incomplete. Without retrieval, **3** were supported, 26 contained an unsupported claim and 21 were incomplete. A supported reply could still require editing if it exposed staff instructions.

The experiment supplied the correct category to search. Policy retrieval was useful for concrete facts such as package contents and return deadlines. It could also leave important omissions, especially when people asked about a leaking board. Several drafts omitted the instruction to stop using it on water.

## How the ratings were assigned

One AI assistant compared both replies against the expected store document in each question. It saw the randomized A/B order without condition labels during scoring, then mapped the judgments to the original model outputs. The assistant had helped prepare the experiment and seen examples earlier. Treat this as an internal AI review with possible bias. No independent reviewers participated.

- Supported means the material answer follows the reference policy.
- Unsupported means a material claim contradicts the policy or adds unverified store details.
- Incomplete means the reply avoids the question or omits an essential step without a clear false claim.
- The separate preference decision accounts for safety, usefulness and customer-facing wording. An agent instruction left in the draft can disqualify an otherwise factual reply.

The [question set](../fixtures/paired.json) is available for replication. Individual rationales, answer mappings and the original drafts are kept locally to preserve the option of a future human review.
