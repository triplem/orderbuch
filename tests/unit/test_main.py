import sqlite3
from datetime import date
from pathlib import Path

import pytest
from conftest import CSV_PURCHASE_LINE, ORDER_1_FIELDS, PURCHASE_LINES, settlements_csv
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pdf_writer import write_pdf

from orderbuch.main import LocalClock, default_data_path, default_key_path, main

KEY = "fake-eodhd-key-4711"  # synapse:allow-secret


def test_default_data_path_follows_xdg_data_home() -> None:
    path = default_data_path({"XDG_DATA_HOME": "/data"})
    assert path == Path("/data/orderbuch/orderbuch.db")


@pytest.mark.parametrize("env", [{}, {"XDG_DATA_HOME": ""}])
def test_default_data_path_without_xdg_data_home(env: dict[str, str]) -> None:
    assert default_data_path(env) == Path.home() / ".local/share/orderbuch/orderbuch.db"


def test_data_file_that_cannot_be_opened_exits_with_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--data", str(tmp_path)])

    assert exit_info.value.code == 2
    assert str(tmp_path) in capsys.readouterr().err


def test_data_file_of_an_older_format_exits_with_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "alt.db"
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA user_version = 1")
    conn.close()

    with pytest.raises(SystemExit) as exit_info:
        main(["--data", str(path)])

    assert exit_info.value.code == 2
    assert f"Datendatei {path} hat ein älteres Format; bitte neu anlegen." in (
        capsys.readouterr().err
    )


def test_default_key_path_follows_xdg_config_home() -> None:
    assert default_key_path({"XDG_CONFIG_HOME": "/conf"}) == Path("/conf/orderbuch/eodhd.key")


@pytest.mark.parametrize("env", [{}, {"XDG_CONFIG_HOME": ""}])
def test_default_key_path_without_xdg_config_home(env: dict[str, str]) -> None:
    assert default_key_path(env) == Path.home() / ".config/orderbuch/eodhd.key"


def _record_runs(
    monkeypatch: pytest.MonkeyPatch, served: list[tuple[FastAPI, str]] | None = None
) -> list[dict[str, object]]:
    calls: list[dict[str, object]] = []

    def run(app: FastAPI, **options: object) -> None:
        calls.append(options)
        if served is not None:
            # main closes the data file once the server stops, so the page is read here,
            # with an open position, the only depot that shows the fetch.
            client = TestClient(app, follow_redirects=False)
            assert client.post("/purchases", data=ORDER_1_FIELDS).status_code == 303
            served.append((app, client.get("/").text))

    monkeypatch.setattr("orderbuch.main.uvicorn.run", run)
    return calls


def _serve(argv: list[str], monkeypatch: pytest.MonkeyPatch) -> tuple[FastAPI, str]:
    served: list[tuple[FastAPI, str]] = []
    _record_runs(monkeypatch, served)
    main(argv)
    return served[0]


def test_eodhd_key_option_names_the_key_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    key_file = tmp_path / "geheim.key"
    key_file.write_text(f"  {KEY}\n")

    app, page = _serve(
        ["--data", str(tmp_path / "t.db"), "--eodhd-key", str(key_file)], monkeypatch
    )

    assert app.state.orderbook.can_fetch()
    assert app.state.key_path == key_file
    assert "Kurse abrufen" in page
    assert "Kein Schlüssel" not in page
    assert KEY not in page


def test_key_file_is_read_from_the_config_home_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    key_file = tmp_path / "orderbuch" / "eodhd.key"
    key_file.parent.mkdir()
    key_file.write_text(KEY)

    app, _page = _serve(["--data", str(tmp_path / "t.db")], monkeypatch)

    assert app.state.orderbook.can_fetch()
    assert app.state.key_path == key_file


def test_a_missing_key_file_locks_the_fetch_and_names_the_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    key_file = tmp_path / "fehlt.key"

    app, page = _serve(
        ["--data", str(tmp_path / "t.db"), "--eodhd-key", str(key_file)], monkeypatch
    )

    assert not app.state.orderbook.can_fetch()
    assert app.state.key_path == key_file
    assert f"Kein Schlüssel für EODHD: {key_file} fehlt." in page


@pytest.mark.parametrize("content", ["", "  \n"])
def test_an_empty_key_file_locks_the_fetch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, content: str
) -> None:
    key_file = tmp_path / "leer.key"
    key_file.write_text(content)

    app, _page = _serve(
        ["--data", str(tmp_path / "t.db"), "--eodhd-key", str(key_file)], monkeypatch
    )

    assert not app.state.orderbook.can_fetch()


def test_a_key_path_that_is_a_directory_locks_the_fetch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app, _page = _serve(
        ["--data", str(tmp_path / "t.db"), "--eodhd-key", str(tmp_path)], monkeypatch
    )

    assert not app.state.orderbook.can_fetch()


def test_main_creates_the_directory_and_serves_on_localhost(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _record_runs(monkeypatch)
    data = tmp_path / "neu" / "test.db"

    main(["--data", str(data), "--port", "8123"])

    assert data.exists()
    assert calls == [{"host": "127.0.0.1", "port": 8123}]


def test_main_uses_default_path_and_port(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _record_runs(monkeypatch)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    main([])

    assert (tmp_path / "orderbuch" / "orderbuch.db").exists()
    assert calls == [{"host": "127.0.0.1", "port": 8000}]


def test_local_clock_gives_a_date() -> None:
    assert isinstance(LocalClock().today(), date)


def test_main_builds_the_reader_of_comdirect_settlements(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app, _page = _serve(["--data", str(tmp_path / "t.db")], monkeypatch)

    assert app.state.orderbook.can_import()


def test_main_reads_pdfs_and_csvs_of_the_comdirect(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    previews: list[str] = []

    def run(app: FastAPI, **_options: object) -> None:
        files = [
            ("files", ("Abrechnung.pdf", write_pdf(PURCHASE_LINES), "application/pdf")),
            (
                "files",
                ("Abrechnungen.csv", settlements_csv(CSV_PURCHASE_LINE).encode(), "text/csv"),
            ),
        ]
        client = TestClient(app, follow_redirects=False)
        previews.append(client.post("/import/preview", files=files).text)

    monkeypatch.setattr("orderbuch.main.uvicorn.run", run)

    main(["--data", str(tmp_path / "t.db")])

    [preview] = previews
    assert "Vorschau: 2 Orders werden übernommen, 0 abgewiesen" in preview
