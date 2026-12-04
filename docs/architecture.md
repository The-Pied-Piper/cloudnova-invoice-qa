# Architecture

The code is built as ports and adapters (hexagonal architecture). There is one diagram per use case: `ingest` takes the raw export to the store, `ask` takes a question to a cited answer, and `eval` checks the answers.

How to read the diagrams:

- **Solid arrows are calls through a port.** The label names the port and the methods used. The ports are the interfaces in `src/cloudnova/application/ports.py`.
- **Dotted arrows are plain calls into the domain,** which is pure code with no dependencies outside the standard library.
- **The command line is the driving side.** It calls the use cases directly with plain values and has no interface of its own.
- **The composition root** (`__main__.py`, `settings.py` and `wiring.py`) reads the environment, builds the adapters and passes them into the use cases. It is left out of the diagrams.

## Ingest: raw CSV to the store

```mermaid
flowchart LR
    csvfile[("data/cloudnova_invoices.csv")]
    database[("Postgres with pgvector")]

    subgraph driving["Driving adapter"]
        cli["Command line<br/>adapter/cli<br/>ingest command"]
    end

    subgraph application["Application"]
        ingest["ingest use case<br/>application/ingest.py"]
    end

    subgraph domain["Domain"]
        rawrow["RawRow<br/>one row as text"]
        cleaning["clean_rows<br/>cleaning rules, duplicates,<br/>USD, MRR and recognised revenue"]
        invoice["Invoice, Rejection, Conflict"]
        sentence["invoice_sentence<br/>the text that is embedded"]
    end

    subgraph driven["Driven adapters"]
        source["CsvInvoiceSource<br/>adapter/csv_source"]
        embedder["FastembedEmbedder<br/>adapter/embedder<br/>local model, in process"]
        store["PostgresInvoiceStore<br/>adapter/postgres"]
    end

    cli -->|"command line"| ingest
    ingest -->|"InvoiceSource port<br/>rows"| source
    ingest -->|"Embedder port<br/>embed_documents"| embedder
    ingest -->|"InvoiceStore port<br/>replace_all"| store
    source --> csvfile
    store --> database

    ingest -.->|"cleans with"| cleaning
    ingest -.->|"renders with"| sentence
    rawrow -.-> cleaning
    cleaning -.-> invoice
    invoice -.-> sentence
```

The source yields raw rows unmodified. The domain cleans them into typed invoices, drops duplicates, resolves conflicting versions and records rejected rows. Each invoice is rendered as one sentence, embedded, and stored with its vector. The store is replaced in one step, after everything is embedded.

## Ask: question to cited answer

```mermaid
flowchart LR
    claude(["Claude API"])
    database[("Postgres with pgvector")]

    subgraph driving["Driving adapter"]
        cli["Command line<br/>adapter/cli<br/>ask command, prints the answer<br/>and its sources"]
    end

    subgraph application["Application"]
        ask["AskUseCase<br/>application/ask.py<br/>the tool loop"]
        search["search tool<br/>application/search_tool.py"]
        calc["sum, count and average tools<br/>application/calculation_tools.py"]
    end

    subgraph domain["Domain"]
        invoice["Invoice"]
        account["Account<br/>derive_accounts:<br/>the latest invoice decides"]
        datasets["INVOICES and ACCOUNTS datasets<br/>fields, filters and groupings"]
        calculate["calculate<br/>Request in, Calculation out"]
    end

    subgraph driven["Driven adapters"]
        model["ClaudeLanguageModel<br/>adapter/claude"]
        embedder["FastembedEmbedder<br/>adapter/embedder"]
        store["PostgresInvoiceStore<br/>adapter/postgres"]
    end

    cli -->|"command line"| ask
    ask -->|"LanguageModel port<br/>start, send_tool_results"| model
    ask -->|"Tool interface<br/>injected list, not a port"| search
    ask -->|"Tool interface<br/>injected list, not a port"| calc
    search -->|"Embedder port<br/>embed_query"| embedder
    search -->|"InvoiceStore port<br/>nearest, get_invoice, all_invoices"| store
    calc -->|"InvoiceStore port<br/>all_invoices"| store
    model --> claude
    store --> database

    calc -.->|"derives accounts with"| account
    calc -.->|"runs"| calculate
    invoice -.-> account
    invoice -.-> datasets
    account -.-> datasets
    datasets -.-> calculate
```

The use case sends the question, the instructions and the tool list to the model. While the model asks for tools, the use case runs them and sends the results back, up to a fixed number of rounds. Search embeds the query and returns the nearest invoices. The calculation tools load the invoices from the store and do the arithmetic in the domain, so the model never adds up rows itself. Every tool result carries the request it was given and the invoice IDs it used, which is what the command line prints under "Sources". No tool takes another tool's output.

## Eval: checking the answers

```mermaid
flowchart LR
    casesfile[("evals/cases.toml")]

    subgraph driving["Driving adapter"]
        cli["Command line<br/>adapter/cli<br/>eval command, reads the cases file,<br/>prints the report"]
    end

    subgraph application["Application"]
        evaluation["evaluation<br/>application/evaluation.py<br/>EvalCase, CaseResult"]
        ask["AskUseCase<br/>as in the ask diagram"]
        tools["search, sum, count<br/>and average tools"]
    end

    cli --> casesfile
    cli -->|"command line"| evaluation
    evaluation -->|"tools mode, the default:<br/>each case's fixed requests,<br/>through the Tool interface"| tools
    evaluation -->|"full mode:<br/>each case's question"| ask
    ask -->|"Tool interface"| tools
```

Tools mode sends each case's fixed requests straight to the tools and compares the results with the expected values; no model is involved, so it needs no key and runs in CI. Full mode puts each question to the model through the ask use case and checks that the answer states the expected values and cites invoices. The tools and the ask use case reach the store, the embedder and the model through the same ports as in the diagrams above.

## Dependency rule

`adapter` may import `application` and `domain`. `application` may import `domain`. `domain` imports only the standard library. Adapters do not import each other, and only the adapter that wraps a library imports it. An import linter enforces this as part of the lint check.
