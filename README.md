# CloudNova invoice Q&A

This repo allows a user to ask plain English questions about the CloudNova invoices from a command line and get an answer. We build reliability into the answers by providing the agent with tools to look up the data and compute a result. We also make sure that the invoices are cited so that work can be checked against the source.

[video walk through](https://www.loom.com/share/c26e4d0cbff94e329ba5705600c480e5) (apologies, loom cuts off the bottom of the screen due to my resolution)

## An example

To ask a question run:

```bash
docker compose run --rm app ask "Was Initech Corp's most recent invoice paid?"
```

Output:

```text
Yes. Initech Corp's most recent invoice, INV-101179 dated 2026-10-21, has status paid. It is a Starter monthly invoice for 1 seat. The amount is EUR 44.98, which is $41.65 in USD.

I checked all 21 of the account's invoices and compared their invoice dates. The next most recent is INV-104380 on 2026-01-16, which is pending.

Sources
1. search: query "most recent invoice", account "Initech Corp", 5 results
   5 invoices: INV-104941, INV-102434, INV-103539, INV-101179, INV-104567
2. search: query "latest invoices 2026", account "Initech Corp", 25 results
   21 invoices: INV-104941, INV-104380, INV-102413, INV-103539, INV-102695, INV-102434, INV-104567, INV-103914, INV-101179, INV-104190, and 11 more
```

The "Sources" at the bottom show each search or calculation the agent ran, and the invoices it used.

## What I found in the data

1. In the briefing (docs/context.md) it was implied that we needed to multiply with the given exchange rate to get USD, but this did not pan out in the data. I assume it was a typo and we needed to divide instead. That is how I built it.
2. If the same invoice appeared twice in the list I chose the non-paid status as the more conservative finding.
3. Since clients have multiple invoices I use the most recent record to decide plan, churn, and MRR.
4. Account IDs were not identifying accounts and I could not find any pattern of grouping that would make them so. For that reason I chose account name as the identifier. It is also the more natural search term for a human asking questions.
5. Dates of the form NN-NN-YYYY were read in the order day, month, year.
6. I assumed all dates are UTC.

In real life I would probably just ask someone how account IDs are organised as well as the dates. I would also get some clarity about how churn is defined. I took it as whatever the last invoice said, but it was not fully clear how the data treated it.

## Where not to trust it

1. Most importantly, where multiple long calculations have to be chained together. The tool allows a single operation on the search so the agent has to stitch steps together itself and that can be less reliable.
2. I am sceptical of the churn and MRR per account answers too. The data does not say when an account has churned or which invoice is its current subscription, so I had to choose to use the latest one. That might not be the intent.

## Run it

Prerequisites: Anthropic API key, Docker.

```bash
cp .env.example .env        # then add ANTHROPIC_API_KEY
docker compose up -d db
docker compose run --rm app ingest
docker compose run --rm app ask "Was Initech Corp's most recent invoice paid?"
docker compose run --rm app eval              # checks the calculations; no model, no key
docker compose run --rm app eval --mode full  # the model answers; needs the key
```

## How it was built and tested

The code uses hex architecture with 2 services, `ingest` and `ask`.

`ingest` cleans the CSV using the rules defined in the [spec](specs/invoice-qa.md) and stores the invoices in Postgres with embeddings for search.

`ask` gives the model four tools: search, sum, count and average. The calculations run in code. The diagram is in [docs/architecture.md](docs/architecture.md).

`eval` with `--mode full` asks seven questions: six from the briefing and one two-step question. Six pass and the two-step question fails, which is recorded as the expected failure. [evals/results.md](evals/results.md) has two recorded runs, including a first-run failure fixed with one added instruction.

> NOTE: `eval` run in default mode does not use a model. This allows us to write and run integration tests without a model. It is also used in CI.

Key decisions:

- **Track A**, with calculation tools added because search alone cannot total or average.
- **No framework:** the project was too small to benefit. What a framework offers was either not needed here or covered by a single library call.
- **General tools:** sum, count and average instead of one tool per question. Provided via dependency injection so the toolset can easily be extended.
- **Ports and adapters:** changing the model provider or the store means writing one new adapter.

> NOTE: I started counting the time after the spec was built, I had migrated my harness to the repo, tickets were filed, and the first ticket was started. I also let the agent finish merging PRs it had started after the hour ran out. I made that call to allow some predictability in the deliverables since tests and review findings are otherwise hard to account for. I adjusted scope as the project progressed so that we would not start new work after the hour was over.

## How I used AI

- **Spec first:** I started by spending about two hours building the spec and exploring the data.
- **TDD:** AI agents will often write tests to pass anything. I always separate the implementer and test writer and start with the tests.
- **Maintainability:** AI struggles with code maintainability. I use static code checking tools to enforce good structure: mypy in strict mode, restricting adapter imports in the application layer, etc.
- **Clear seams:** AI-generated code shifts the bottleneck to review. Using hex architecture gives us clean seams for extending functionality. This made AI-driven review more reliable and will make human review faster as the code grows.
- **Tickets:** I use the spec as a starting point and tickets as the source of truth. This allows a richer UI and tracking mechanism for comments and decisions. It also works well with linking to PRs. You can evaluate this method by taking a peek at the [issues](https://github.com/The-Pied-Piper/cloudnova-invoice-qa/issues?q=is%3Aissue) in this repo, which are also exported to [specs/tickets/](specs/tickets/).
- **Status board:** A [skill](.claude/skills/ticket-board/) builds a board with one coloured box per ticket: to do, in progress, waiting to merge or done. I use it as a window into what the agents are doing, so I can step in when something is stuck or blocked.
- **Session log:** The trimmed prompt history of the build session is in [docs/session-log.md](docs/session-log.md).

## With another day

- First and foremost, if I had more time I would have built the evaluation harness before any other code. And I would have had more cases. I prefer having agents work against a tight feedback loop. As it was, I had to run things in parallel and I just used the provided test cases.
- I would have also liked to evaluate model performance and cost (I just defaulted to Sonnet for this project).
- Lastly, I would have added the ability to chain tools in code.
