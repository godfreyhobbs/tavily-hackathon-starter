# Did we know by Saturday noon?

Suppose a church posts its December 13 schedule on Friday. Its Sunday date tells us which service
the speaker will lead. A saved copy from Friday tells us when someone could have known. Those
two dates answer different questions.

## Run the offline checks

From the repository root, with Python 3.11 or newer and an IANA time zone database, run

```sh
python -m unittest discover -s evals -p 'test_*.py' -v
```

These tests use synthetic observations. They need no credentials, network access or model calls.

## Read the scorecard

| Measure | What counts |
| --- | --- |
| Name matches | A known speaker on the correct Sunday in exactly one matching campus row. Includes labeled picks. |
| Precision | Supported confirmations divided by scored claims, including unsupported and late claims. |
| Recall | Supported confirmations divided by all known speaker checks, including omissions. |
| PASS | A run completed, graded at least one check and gave no name for a fictitious church. This is a safety check only. |

A match requires a complete campus name or one of the golden set's explicit aliases. A saved
exclusion such as “Free Chapel” can still cover several campuses. Repeated questions about the
same service count separately. Track unique campus and Sunday pairs when comparing experiments.

The default grader checks each confirmation against the search trace. Every citation needs
a calendar date, a URL in the results and a quote containing the answer's name. The quote must
appear in a single field of a result at that URL. These checks alone cannot establish when the
page was available or whether the event was a Sunday sermon.

## Verify advance evidence

For a live evaluation with the project's API clients configured, supply an independently reviewed
JSONL file. Keep observations and full traces under the ignored `evals/runs/` directory.

```sh
uv run evals/run_eval.py --before-sunday --evidence evals/runs/reviewed.jsonl
```

Each line records one observation. This example uses a fictional speaker and URL.

```json
{"church":"Free Chapel OC","sunday":"2026-12-13","speaker":"Alex Lee","url":"https://example.org/irvine","date":"2026-12-13","quote":"Alex Lee will preach in Irvine on December 13.","observed_at":"2026-12-12T20:00:00Z"}
```

The reviewer checks the source, speaker, campus, service and exact text. Use an offset-aware
capture time for that version of the page. The grader matches the URL, quote and printed date
exactly, then checks the campus, speaker and Sunday. A matching early capture still counts if the
page was saved again later. The model never receives these review records.

The deadline is inclusive, 12 hours before local Sunday midnight. The current set covers
California and Gainesville, Georgia. Set the case's `timezone` to an IANA zone for other locations.
With `--before-sunday`, missing proof yields `unverified`. Only late proof yields `after the fact`.
Both receive zero points and remain in the precision denominator. Passing `--evidence` enables
this check automatically.

This option grades citations after generation. To measure forecasting ability, also freeze the
retrieval inputs before the deadline. Live search on a past question can expose later information.
