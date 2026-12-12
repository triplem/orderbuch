import sqlite3
from datetime import date
from pathlib import Path

import pytest

from orderbuch.main import LocalClock, default_data_path, main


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


def _record_runs(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, object]]:
    calls: list[dict[str, object]] = []

    def run(_app: object, **options: object) -> None:
        calls.append(options)

    monkeypatch.setattr("orderbuch.main.uvicorn.run", run)
    return calls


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

    main([])

    assert (tmp_path / "orderbuch" / "orderbuch.db").exists()
    assert calls == [{"host": "127.0.0.1", "port": 8000}]


def test_local_clock_gives_a_date() -> None:
    assert isinstance(LocalClock().today(), date)
