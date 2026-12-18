"""The entries of an import, set against the stored orders and dividends and against one
another."""

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

from orderbuch.domain.fifo import Uncovered, allocate_fifo
from orderbuch.domain.model import (
    Dividend,
    DividendCredit,
    ImportItem,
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
type _DividendKey = tuple[str, date, Decimal]

# The kind of a row of a dividend among the hidden fields, beside those of TradeKind.
DIVIDEND = "DIVIDEND"
NO_WKN = "Bitte eine WKN angeben."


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


def _settlement_rows(
    settlements: Sequence[Settlement],
    known: Mapping[str, Security],
    trades: Mapping[int, list[Trade]],
) -> list[ImportRow]:
    """A duplicate of a stored order or of an earlier settlement is not taken; the rest of each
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
        rows.append(ImportRow(s, status, s.isin not in known, detail, s.name, s.isin))
    return rows


def _unknown_name(wkn: str) -> str:
    return f"WKN {wkn}"


def _dividend_row(
    d: DividendCredit,
    by_wkn: Mapping[str, Security],
    made: Mapping[str, Settlement],
    dividends: Mapping[int, list[Dividend]],
    seen: set[_DividendKey],
) -> ImportRow:
    security = by_wkn.get(d.wkn)
    if security is not None:
        name, isin = security.name, security.isin
        stored = dividends.get(security.id, []) if security.id is not None else []
    elif (s := made.get(d.wkn)) is not None:
        name, isin, stored = s.name, s.isin, []
    else:
        return ImportRow(d, ImportStatus.UNKNOWN, False, None, _unknown_name(d.wkn), "")
    key = (isin, d.date, d.amount)
    status = ImportStatus.TAKEN
    # The note is left out: a dividend typed by hand has none or another one.
    if any((isin, x.date, x.amount) == key for x in stored):
        status = ImportStatus.STORED
    elif key in seen:
        status = ImportStatus.TWICE
    seen.add(key)
    return ImportRow(d, status, False, None, name, isin)


def classify(
    items: Sequence[ImportItem],
    known: Mapping[str, Security],
    by_wkn: Mapping[str, Security],
    trades: Mapping[int, list[Trade]],
    dividends: Mapping[int, list[Dividend]],
) -> list[ImportRow]:
    """Mark each entry of the selection, in its order; known maps ISINs and by_wkn WKNs to
    stored securities, trades and dividends their ids to what is stored of them.

    A dividend belongs to the stored security of its WKN, else to the security a taken order of
    the selection makes; without either its WKN is unknown.
    """
    positions = [index for index, item in enumerate(items) if isinstance(item, Settlement)]
    settlements = [item for item in items if isinstance(item, Settlement)]
    rows = dict(zip(positions, _settlement_rows(settlements, known, trades), strict=True))
    made: dict[str, Settlement] = {}
    for row in rows.values():
        s = row.item
        if (
            isinstance(s, Settlement)
            and s.wkn
            and row.new_security
            and row.status is ImportStatus.TAKEN
        ):
            made.setdefault(s.wkn, s)
    seen: set[_DividendKey] = set()
    for index, item in enumerate(items):
        if isinstance(item, DividendCredit):
            rows[index] = _dividend_row(item, by_wkn, made, dividends, seen)
    return [rows[index] for index in range(len(items))]


def invalid_row(item: ImportItem, detail: str) -> ImportRow:
    """The row of an entry the forms would refuse; it is not classified."""
    if isinstance(item, DividendCredit):
        return ImportRow(item, ImportStatus.INVALID, False, detail, _unknown_name(item.wkn), "")
    return ImportRow(item, ImportStatus.INVALID, False, detail, item.name, item.isin)


def _fields(item: ImportItem) -> dict[str, str]:
    if isinstance(item, DividendCredit):
        return dict(
            kind=DIVIDEND,
            date=item.date.isoformat(),
            amount=f"{item.amount:f}",
            order_number=item.reference,
            wkn=item.wkn,
        )
    return dict(
        kind=item.kind.value,
        isin=item.isin,
        name=item.name,
        date=item.date.isoformat(),
        quantity=str(item.quantity),
        price=f"{item.price:f}",
        costs=f"{item.costs:f}",
        venue=item.venue,
        order_number=item.order_number,
        wkn=item.wkn,
    )


def check_settlement(item: ImportItem, today: date) -> list[FieldError]:
    """Check a read entry as its hidden fields will be checked, so the preview finds what
    taking it would refuse (ext-0013)."""
    result = item_from_fields(_fields(item), today)
    return result if isinstance(result, list) else []


def item_from_fields(fields: Mapping[str, str], today: date) -> ImportItem | list[FieldError]:
    """Read a row of the hidden fields of the preview; they are input and checked like a form."""
    if fields.get("kind") == DIVIDEND:
        return _credit_from_fields(fields, today)
    return _settlement_from_fields(fields, today)


def _credit_from_fields(
    fields: Mapping[str, str], today: date
) -> DividendCredit | list[FieldError]:
    out = Collector()
    wkn = fields.get("wkn", "")
    if not wkn.strip():
        out.fail("wkn", NO_WKN)
    credit = DividendCredit(
        wkn=check_wkn(wkn, out) or "",
        date=check_date(fields.get("date", ""), today, out),
        amount=check_positive("amount", fields.get("amount", ""), "Betrag", out),
        reference=fields.get("order_number", "").strip(),
    )
    return out.errors or credit


def _settlement_from_fields(
    fields: Mapping[str, str], today: date
) -> Settlement | list[FieldError]:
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
