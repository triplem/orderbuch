import re

from conftest import ORDER_1_FIELDS
from fastapi.testclient import TestClient

MINUS = "\N{MINUS SIGN}"

ORDER_2_FIELDS = ORDER_1_FIELDS | {
    "security_id": "1",
    "name": "",
    "isin": "",
    "date": "2025-08-01",
    "quantity": "5",
    "price": "120,00",
}


def _page_with_both_orders(client: TestClient) -> str:
    for fields in (ORDER_1_FIELDS, ORDER_2_FIELDS):
        assert client.post("/purchases", data=fields).status_code == 303
    response = client.get("/positions/1")
    assert response.status_code == 200
    return str(response.text)


def _text(html: str) -> str:
    """The visible text with single spaces, so assertions ignore markup and line breaks."""
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def _rows(html: str) -> list[str]:
    return [_text(row) for row in re.findall(r"<tr>(.*?)</tr>", html, re.DOTALL)]


def test_current_price_without_manual_price_is_the_newest_order(client: TestClient) -> None:
    text = _text(_page_with_both_orders(client))

    assert "Aktueller Kurs 120,00 € · 01.08.2025 · Order" in text


def test_position_shows_its_key_figures(client: TestClient) -> None:
    text = _text(_page_with_both_orders(client))

    assert "Stück 15" in text
    assert "Ø-Einstandskurs 106,80 €" in text
    assert "Einstand 1.602,00 €" in text
    assert "Marktwert 1.800,00 €" in text
    assert "Gewinn 198,00 € · 12,36 %" in text


def test_orders_show_their_value_newest_first(client: TestClient) -> None:
    rows = _rows(_page_with_both_orders(client))

    assert rows[1:] == [
        f"01.08.2025 5 0 120,00 1,00 601,00 600,00 {MINUS}1,00 {MINUS}0,17 Xetra"
        " Bearbeiten Löschen",
        "01.02.2025 10 0 100,00 1,00 1.001,00 1.200,00 199,00 19,88 Xetra Bearbeiten Löschen",
    ]


def test_gain_and_loss_are_marked(client: TestClient) -> None:
    page = _page_with_both_orders(client)

    assert f'class="neg">{MINUS}1,00<' in page
    assert f'class="neg">{MINUS}0,17<' in page
    assert 'class="pos">199,00<' in page
    assert 'class="pos">19,88<' in page
