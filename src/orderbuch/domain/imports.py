"""The settlements of an import, set against the stored orders and against one another."""

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

from orderbuch.domain.fifo import Uncovered, allocate_fifo
from orderbuch.domain.model import (
    ImportRow,
    ImportStatus,
    Security,
    SecurityType,
    Settlement,
    Trade,
    TradeKind,
)
from orderbuch.domain.validation import (
    NEW_SECURITY_ID,
    Collector,
    FieldError,
    check_costs,
    check_date,
    check_positive,
    check_quantity,
    check_wkn,
    validate_security,
)

type _Key = tuple[str, TradeKind, date, int, Decimal]


def _key(s: Settlement) -> _Key:
    # Costs, venue and order number are left out: the same order typed by hand differs there.
    return (s.isin, s.kind, s.date, s.quantity, s.price)


def _trade_key(isin: str, t: Trade) -> _Key:
    return (isin, t.kind, t.date, t.quantity, t.price)


def _stored(
    isin: str, known: Mapping[str, Security], trades: Mapping[int, list[Trade]]
) -> list[Trade]:
    security = known.get(isin)
    if security is None or security.id is None:
        return []
    return trades.get(security.id, [])


def _trade(s: Settlement, trade_id: int | None) -> Trade:
    return Trade(
        trade_id, NEW_SECURITY_ID, s.kind, s.date, s.quantity, s.price, s.costs, None, None
    )


def _uncovered_detail(u: Uncovered, sale: Trade) -> str:
    if u.sale is sale:
        return f"{u.available} St. vorhanden, {sale.quantity} St. verkauft"
    day = u.sale.date.strftime("%d.%m.%Y")
    return f"danach wäre der Verkauf vom {day} über {u.sale.quantity} St. nicht mehr gedeckt"


def _coverage(settlements: Sequence[tuple[int, Settlement]], stored: list[Trade]) -> dict[int, str]:
    """Play the purchases of the selection with the stored orders, then each sale by day.

    A sale that would leave itself or a stored later sale uncovered stays out, so it takes no
    shares from the sales after it. The purchases get ids after the stored ones, as they would
    when stored, because FIFO needs an id for every purchase.
    """
    next_id = max((t.id or 0 for t in stored), default=0) + 1
    played = list(stored)
    for offset, (_, s) in enumerate(x for x in settlements if x[1].kind is TradeKind.BUY):
        played.append(_trade(s, next_id + offset))
    details: dict[int, str] = {}
    sales = [x for x in settlements if x[1].kind is TradeKind.SELL]
    for index, s in sorted(sales, key=lambda x: x[1].date):
        sale = _trade(s, None)
        allocation = allocate_fifo([*played, sale])
        if isinstance(allocation, Uncovered):
            details[index] = _uncovered_detail(allocation, sale)
        else:
            played.append(sale)
    return details


def classify(
    settlements: Sequence[Settlement],
    known: Mapping[str, Security],
    trades: Mapping[int, list[Trade]],
) -> list[ImportRow]:
    """Mark each settlement of the selection, in its order; known maps ISINs to stored securities.

    A duplicate of a stored order or of an earlier settlement is not taken; the rest of each
    security must be covered by the stored orders together with the purchases of the selection.
    """
    duplicates: dict[int, ImportStatus] = {}
    seen: set[_Key] = set()
    candidates: dict[str, list[tuple[int, Settlement]]] = {}
    for index, s in enumerate(settlements):
        key = _key(s)
        if any(_trade_key(s.isin, t) == key for t in _stored(s.isin, known, trades)):
            duplicates[index] = ImportStatus.STORED
        elif key in seen:
            duplicates[index] = ImportStatus.TWICE
        else:
            candidates.setdefault(s.isin, []).append((index, s))
        seen.add(key)
    details: dict[int, str] = {}
    for isin, group in candidates.items():
        details |= _coverage(group, _stored(isin, known, trades))
    rows = []
    for index, s in enumerate(settlements):
        status = duplicates.get(index, ImportStatus.TAKEN)
        detail = details.get(index)
        if detail is not None:
            status = ImportStatus.UNCOVERED
        rows.append(ImportRow(s, status, new_security=s.isin not in known, detail=detail))
    return rows


def check_settlement(s: Settlement, today: date) -> list[FieldError]:
    """Check a read settlement as its hidden fields will be checked, so the preview finds what
    taking it would refuse (ext-0013)."""
    fields = dict(
        kind=s.kind.value,
        isin=s.isin,
        name=s.name,
        date=s.date.isoformat(),
        quantity=str(s.quantity),
        price=f"{s.price:f}",
        costs=f"{s.costs:f}",
        venue=s.venue,
        order_number=s.order_number,
        wkn=s.wkn,
    )
    result = settlement_from_fields(fields, today)
    return result if isinstance(result, list) else []


def settlement_from_fields(fields: Mapping[str, str], today: date) -> Settlement | list[FieldError]:
    """Read a row of the hidden fields of the preview; they are input and checked like a form."""
    out = Collector()
    kind = fields.get("kind", "")
    if kind not in TradeKind:
        out.fail("kind", "Bitte Kauf oder Verkauf angeben.")
    # The type is not part of a settlement; a new security is always made an ETF (AC-4).
    security = validate_security(
        fields.get("name", ""), SecurityType.ETF, fields.get("isin", ""), None
    )
    if isinstance(security, list):
        out.errors.extend(security)
    settlement = Settlement(
        kind=TradeKind(kind) if kind in TradeKind else TradeKind.BUY,
        isin=security.isin if isinstance(security, Security) else "",
        name=security.name if isinstance(security, Security) else "",
        date=check_date(fields.get("date", ""), today, out),
        quantity=check_quantity(fields.get("quantity", ""), out),
        price=check_positive("price", fields.get("price", ""), "Kurs", out),
        costs=check_costs(fields.get("costs", ""), out),
        venue=fields.get("venue", "").strip(),
        order_number=fields.get("order_number", "").strip(),
        wkn=check_wkn(fields.get("wkn", ""), out) or "",
    )
    return out.errors or settlement
