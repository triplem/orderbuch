import re

import pytest
from conftest import ORDER_1_FIELDS
from fastapi.testclient import TestClient
from test_prices import AT_130

# The German paths of ext-0002 end without a redirect (spec, AC-9).
OLD_PATHS = [
    ("GET", "/kauf"),
    ("POST", "/kauf"),
    ("GET", "/kauf/neues-wertpapier"),
    ("GET", "/positionen/1"),
    ("POST", "/positionen/1/kurs"),
]


@pytest.mark.parametrize(("method", "path"), OLD_PATHS)
def test_old_path_is_not_found(client: TestClient, method: str, path: str) -> None:
    assert client.post("/purchases", data=ORDER_1_FIELDS).status_code == 303
    data = ORDER_1_FIELDS if path == "/kauf" else AT_130

    response = client.request(method, path, data=data if method == "POST" else None)

    assert response.status_code == 404


def test_navigation_and_depot_table_link_to_the_new_paths(client: TestClient) -> None:
    assert client.post("/purchases", data=ORDER_1_FIELDS).status_code == 303

    page = client.get("/").text

    nav = re.search(r"<nav>(.*?)</nav>", page, re.DOTALL)
    assert nav is not None
    assert 'href="/purchases/new"' in nav.group(1)
    table = re.search(r"<table>(.*?)</table>", page, re.DOTALL)
    assert table is not None
    assert re.search(r'<a href="/positions/1">\s*Welt-ETF\s*</a>', table.group(1))
