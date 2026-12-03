"""`ingest` end to end: the real export and CSV adapter, the fake embedder, Postgres."""

import csv
from collections.abc import Sequence
from pathlib import Path

import psycopg
import pytest
from conftest import RowFactory
from database import UNPARSEABLE_URLS, clean_database
from fakes import FakeEmbedder, FakeInvoiceSource

from cloudnova.adapter.postgres import PostgresInvoiceStore
from cloudnova.application.ingest import ingest
from cloudnova.application.ports import Vector
from cloudnova.domain.invoice import COLUMNS, Invoice
from cloudnova.settings import settings_from_mapping
from cloudnova.wiring import Adapters, run

SIZE = FakeEmbedder().vector_size()
SECRET = "s3cr3tpw-9876"

# The ticket's worked example (the counts are the coordinator's profile of the
# export, on the ticket for the cleaning rules).
KEPT_STATUS = {
    "INV-100630": "void",
    "INV-100829": "void",
    "INV-101010": "void",
    "INV-101109": "pending",
    "INV-101631": "pending",
    "INV-101678": "failed",
    "INV-102076": "refunded",
    "INV-102104": "failed",
    "INV-102470": "pending",
    "INV-102658": "pending",
    "INV-102708": "refunded",
    "INV-103320": "pending",
    "INV-103437": "pending",
    "INV-103655": "pending",
    "INV-104009": "void",
    "INV-104647": "void",
}
WORKED_EXAMPLE = (
    "Rows read:           5,125\n"
    "Duplicates removed:  109 (82 exact copies, 27 identical after cleaning)\n"
    "Conflicts resolved:  16\n"
    + "".join(
        f"  {invoice_id}  kept {kept}, dropped paid\n"
        for invoice_id, kept in KEPT_STATUS.items()
    )
    + "Rows rejected:       0\n"
    "Invoices stored:     5,000\n"
)


@pytest.fixture
def database_url() -> str:
    return clean_database()


def settings_for(database_url: str, csv_path: Path) -> dict[str, str]:
    return {"DATABASE_URL": database_url, "INVOICE_CSV_PATH": str(csv_path)}


def count(database_url: str, table: str, column: str = "*") -> object:
    with psycopg.connect(database_url) as conn:
        row = conn.execute(f"SELECT count({column}) FROM {table}".encode()).fetchone()
    assert row is not None
    return row[0]


def store_at(database_url: str) -> PostgresInvoiceStore:
    return PostgresInvoiceStore(database_url=database_url, vector_size=SIZE)


def run_ingest(env: dict[str, str]) -> int:
    assert "ANTHROPIC_API_KEY" not in env
    return run(
        settings_from_mapping(env),
        ["ingest"],
        adapters=Adapters(embedder=FakeEmbedder()),
    )


def test_the_whole_export_is_ingested_and_the_summary_is_the_worked_example(
    repo_root: Path, database_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    env = settings_for(database_url, repo_root / "data" / "cloudnova_invoices.csv")

    code = run_ingest(env)

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == WORKED_EXAMPLE
    assert count(database_url, "invoices") == 5000
    assert count(database_url, "invoices", "embedding") == 5000
    assert count(database_url, "rejects") == 0
    progress = [x for x in captured.err.splitlines() if x.startswith("Embedded")]
    assert progress[0] == "Embedded 256 of 5,000"
    assert progress[-1] == "Embedded 5,000 of 5,000"
    assert len(progress) == 20


def test_running_it_twice_gives_the_same_summary_and_the_same_contents(
    repo_root: Path, database_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    env = settings_for(database_url, repo_root / "data" / "cloudnova_invoices.csv")

    assert run_ingest(env) == 0
    first_out = capsys.readouterr().out
    first = sorted(store_at(database_url).all_invoices(), key=lambda i: i.row_number)
    assert run_ingest(env) == 0
    second_out = capsys.readouterr().out
    second = sorted(store_at(database_url).all_invoices(), key=lambda i: i.row_number)

    assert second_out == first_out == WORKED_EXAMPLE
    assert second == first
    assert len(second) == 5000
    assert count(database_url, "invoices", "embedding") == 5000
    assert count(database_url, "rejects") == 0


def write_export(path: Path, rows: list[list[str]]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(COLUMNS)
        writer.writerows(rows)
    return path


def test_a_file_that_is_missing_stops_ingest_and_leaves_the_store_alone(
    tmp_path: Path,
    database_url: str,
    raw_row: RowFactory,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ingest(FakeInvoiceSource([raw_row()]), FakeEmbedder(), store_at(database_url))
    before = store_at(database_url).all_invoices()
    missing = tmp_path / "missing.csv"

    code = run_ingest(settings_for(database_url, missing))

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert "INVOICE_CSV_PATH" in captured.err
    assert str(missing) in captured.err
    assert store_at(database_url).all_invoices() == before


def test_a_row_with_the_wrong_number_of_fields_stops_ingest_naming_the_row(
    tmp_path: Path,
    database_url: str,
    raw_row: RowFactory,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ingest(FakeInvoiceSource([raw_row()]), FakeEmbedder(), store_at(database_url))
    before = store_at(database_url).all_invoices()
    good = list(raw_row().values.values())
    path = write_export(tmp_path / "x.csv", [good, good[:-1]])

    code = run_ingest(settings_for(database_url, path))

    captured = capsys.readouterr()
    assert code == 1
    assert "INVOICE_CSV_PATH" in captured.err
    assert str(path) in captured.err
    assert "row 2" in captured.err
    assert store_at(database_url).all_invoices() == before
    assert count(database_url, "rejects") == 0


def test_an_unreachable_database_stops_ingest_naming_the_setting_and_the_host(
    repo_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = {
        "DATABASE_URL": f"postgresql://someone:{SECRET}@127.0.0.1:1/nowhere",
        "INVOICE_CSV_PATH": str(repo_root / "data" / "cloudnova_invoices.csv"),
    }

    code = run_ingest(env)

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert "DATABASE_URL" in captured.err
    assert "127.0.0.1" in captured.err
    assert SECRET not in captured.err


def test_a_row_with_region_anz_is_rejected_and_stored_and_the_rest_are_stored(
    database_url: str, raw_row: RowFactory
) -> None:
    rows = [
        raw_row(row_number=1, invoice_id="INV-1"),
        raw_row(row_number=2, invoice_id="INV-2", region="ANZ"),
        raw_row(row_number=3, invoice_id="INV-3"),
    ]

    summary = ingest(FakeInvoiceSource(rows), FakeEmbedder(), store_at(database_url))

    assert summary.invoices_stored == 2
    assert len(summary.rejections) == 1
    with psycopg.connect(database_url) as conn:
        rejects = conn.execute(
            "SELECT row_number, raw_values, reasons FROM rejects"
        ).fetchall()
    assert len(rejects) == 1
    row_number, raw_values, reasons = rejects[0]
    assert row_number == 2
    assert raw_values == dict(rows[1].values)
    assert isinstance(reasons, list)
    assert [reason["field"] for reason in reasons] == ["region"]
    assert [
        i.invoice_id
        for i in sorted(
            store_at(database_url).all_invoices(), key=lambda i: i.row_number
        )
    ] == ["INV-1", "INV-3"]


class CountingEmbedder(FakeEmbedder):
    """The fake embedder, counting how often it is asked to embed anything."""

    def __init__(self) -> None:
        super().__init__()
        self.calls = 0

    def embed_documents(self, texts: Sequence[str]) -> list[Vector]:
        self.calls += 1
        return super().embed_documents(texts)

    def embed_query(self, text: str) -> Vector:
        self.calls += 1
        return super().embed_query(text)


class WrongLengthEmbedder(FakeEmbedder):
    """Reports 8 numbers per vector and returns 3."""

    def embed_documents(self, texts: Sequence[str]) -> list[Vector]:
        return [[0.5, 0.5, 0.5] for _ in texts]


def previous_run(database_url: str, raw_row: RowFactory) -> list[Invoice]:
    ingest(FakeInvoiceSource([raw_row()]), FakeEmbedder(), store_at(database_url))
    return store_at(database_url).all_invoices()


def test_an_unreachable_database_is_found_before_anything_is_embedded(
    repo_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    embedder = CountingEmbedder()
    settings = settings_from_mapping(
        {
            "DATABASE_URL": f"postgresql://someone:{SECRET}@127.0.0.1:1/nowhere",
            "INVOICE_CSV_PATH": str(repo_root / "data" / "cloudnova_invoices.csv"),
        }
    )

    code = run(settings, ["ingest"], adapters=Adapters(embedder=embedder))

    assert code == 1
    assert embedder.calls == 0
    assert "Embedded" not in capsys.readouterr().err


def test_a_password_with_an_at_sign_never_reaches_the_user(
    repo_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = {
        "DATABASE_URL": "postgresql://u:s3@cr3t@127.0.0.1:1/db",
        "INVOICE_CSV_PATH": str(repo_root / "data" / "cloudnova_invoices.csv"),
    }

    code = run_ingest(env)

    err = capsys.readouterr().err
    assert code == 1
    assert "DATABASE_URL" in err
    assert "cr3t" not in err
    assert "s3" not in err


@pytest.mark.parametrize("url", UNPARSEABLE_URLS)
def test_a_connection_string_that_cannot_be_used_gives_one_plain_message(
    repo_root: Path, url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    env = {
        "DATABASE_URL": url,
        "INVOICE_CSV_PATH": str(repo_root / "data" / "cloudnova_invoices.csv"),
    }

    code = run_ingest(env)

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err == "DATABASE_URL is not a valid connection string\n"


def test_a_write_that_fails_prints_a_plain_message_and_leaves_the_store_alone(
    tmp_path: Path,
    database_url: str,
    raw_row: RowFactory,
    capsys: pytest.CaptureFixture[str],
) -> None:
    before = previous_run(database_url, raw_row)
    path = write_export(
        tmp_path / "x.csv", [list(raw_row(row_number=7).values.values())]
    )

    code = run(
        settings_from_mapping(settings_for(database_url, path)),
        ["ingest"],
        adapters=Adapters(embedder=WrongLengthEmbedder()),
    )

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.strip() != ""
    assert "Traceback" not in captured.err
    assert "psycopg" not in captured.err
    assert store_at(database_url).all_invoices() == before


def test_a_nul_character_stops_ingest_before_anything_is_embedded_or_stored(
    tmp_path: Path,
    database_url: str,
    raw_row: RowFactory,
    capsys: pytest.CaptureFixture[str],
) -> None:
    before = previous_run(database_url, raw_row)
    good = list(raw_row().values.values())
    bad = [*good[:2], "Init\x00ech", *good[3:]]
    path = write_export(tmp_path / "x.csv", [good, bad])
    embedder = CountingEmbedder()

    code = run(
        settings_from_mapping(settings_for(database_url, path)),
        ["ingest"],
        adapters=Adapters(embedder=embedder),
    )

    err = capsys.readouterr().err
    assert code == 1
    assert "INVOICE_CSV_PATH" in err
    assert "row 2" in err
    assert "Traceback" not in err
    assert embedder.calls == 0
    assert store_at(database_url).all_invoices() == before


def test_a_file_with_no_data_rows_stops_ingest_and_leaves_the_store_alone(
    tmp_path: Path,
    database_url: str,
    raw_row: RowFactory,
    capsys: pytest.CaptureFixture[str],
) -> None:
    before = previous_run(database_url, raw_row)
    path = write_export(tmp_path / "x.csv", [])

    code = run_ingest(settings_for(database_url, path))

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert "INVOICE_CSV_PATH" in captured.err
    assert "has no data rows" in captured.err
    assert store_at(database_url).all_invoices() == before


class BrokenEmbedder(FakeEmbedder):
    def embed_documents(self, texts: Sequence[str]) -> list[Vector]:
        raise RuntimeError("the model broke")


def test_an_embedder_that_raises_leaves_the_database_as_it_was(
    database_url: str, raw_row: RowFactory
) -> None:
    store = store_at(database_url)
    ingest(
        FakeInvoiceSource(
            [raw_row(row_number=n, invoice_id=f"INV-{n}") for n in (1, 2)]
        ),
        FakeEmbedder(),
        store,
    )
    before: list[Invoice] = sorted(store.all_invoices(), key=lambda i: i.row_number)

    with pytest.raises(RuntimeError, match="the model broke"):
        ingest(
            FakeInvoiceSource([raw_row(row_number=9, invoice_id="INV-9")]),
            BrokenEmbedder(),
            store,
        )

    assert sorted(store.all_invoices(), key=lambda i: i.row_number) == before


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://127.0.0.1:1/db?password=a@SeCrEt",
        "postgresql://u@127.0.0.1:1/db?password=SeCrEt@x",
    ],
)
def test_a_password_in_the_query_of_the_address_never_reaches_the_user(
    repo_root: Path, url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    env = {
        "DATABASE_URL": url,
        "INVOICE_CSV_PATH": str(repo_root / "data" / "cloudnova_invoices.csv"),
    }

    code = run_ingest(env)

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert "DATABASE_URL" in captured.err
    assert "SeCrEt" not in captured.err


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://u:s3cr3t@db..example.com:5432/db",
        "postgresql://u:s3cr3t@" + "a" * 70 + ":5432/db",
    ],
)
def test_a_host_name_that_cannot_be_looked_up_gives_a_plain_message(
    repo_root: Path, url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    env = {
        "DATABASE_URL": url,
        "INVOICE_CSV_PATH": str(repo_root / "data" / "cloudnova_invoices.csv"),
    }

    code = run_ingest(env)

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert "DATABASE_URL" in captured.err
    assert "s3cr3t" not in captured.err
    assert "Traceback" not in captured.err
