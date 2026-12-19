from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from orderbuch.domain.fifo import Uncovered, allocate_fifo
from orderbuch.domain.history import HistoryPoint, SecurityData, depot_history
from orderbuch.domain.imports import check_settlement, classify, invalid_row, item_from_fields
from orderbuch.domain.model import (
    DepotColumn,
    Dividend,
    DividendCredit,
    DividendForm,
    FetchedPrice,
    FetchReport,
    FetchResult,
    ImportItem,
    ImportPreview,
    ImportResult,
    ImportRow,
    ImportStatus,
    Listing,
    ManualPrice,
    PriceOrigin,
    PricePoint,
    PurchaseForm,
    SaleForm,
    Security,
    SecurityType,
    Settlement,
    Trade,
    TradeKind,
    Unread,
)
from orderbuch.domain.performance import Performance, performance
from orderbuch.domain.ports import (
    Clock,
    ImportReader,
    PriceSource,
    PriceSourceError,
    UnitOfWork,
)
from orderbuch.domain.splits import NO_SPLIT, adjust, find_jumps, unconfirmed
from orderbuch.domain.validation import (
    DIVIDENDS_FIRST,
    DUPLICATE_ISIN,
    DUPLICATE_WKN,
    UNKNOWN_SECURITY,
    FieldError,
    normalize_isin,
    uncovered_error,
    validate_dividend,
    validate_price,
    validate_purchase,
    validate_purchase_edit,
    validate_sale,
    validate_security,
)
from orderbuch.domain.valuation import (
    DepotValue,
    PositionValue,
    Share,
    allocation,
    choose_listing,
    price_series,
    sort_positions,
    trade_marks,
    value_depot,
    value_position,
)

NOT_FOUND = "bei EODHD nicht gefunden"
NO_EUR = "kein Kurs in EUR gefunden"
# The first fetch of a security fills its price chart and the history of the depot (AC-3).
_HISTORY_DAYS = 365
# Limits of one preview (spec ext-0012, Q2).
MAX_FILES = 50
MAX_FILE_BYTES = 5 * 1024 * 1024
TOO_LARGE = "Datei zu groß"
UNKNOWN_FILE = "keine bekannte Dateiart"


@dataclass(frozen=True)
class Analysis:
    """The series of the page Auswertung; gains lists every position, largest total gain first.

    performance lists the open positions only, by name.
    """

    history: list[HistoryPoint]
    by_security: list[Share]
    by_type: list[Share]
    gains: list[PositionValue]
    performance: list[Performance] = field(default_factory=list)


@dataclass(frozen=True)
class DeleteResult:
    security_id: int
    remaining: int  # orders the security still has after the deletion


def _purchase(uow: UnitOfWork, purchase_id: int) -> Trade | None:
    # Sales are neither corrected nor deleted (ext-0004, out of scope), so they are no purchase.
    trade = uow.trades.get(purchase_id)
    return trade if trade is not None and trade.kind is TradeKind.BUY else None


def _uncovered(
    uow: UnitOfWork, purchase_id: int, change: Trade | None, security_ids: list[int]
) -> list[FieldError]:
    """Play the trades of each security with the purchase changed, or removed if change is None.

    Moving a purchase changes two securities, so both are checked before anything is written.
    """
    for security_id in security_ids:
        trades = [t for t in uow.trades.for_security(security_id) if t.id != purchase_id]
        if change is not None and change.security_id == security_id:
            trades.append(change)
        allocation = allocate_fifo(trades)
        if isinstance(allocation, Uncovered):
            return [uncovered_error(allocation, None)]
    return []


def _dividends_first(uow: UnitOfWork, purchase_id: int, security_id: int) -> list[FieldError]:
    """Refuse to take the last order of a security with dividends (ext-0005, AC-9).

    A dividend is shown on its position, so it must not be left without one.
    """
    others = [t for t in uow.trades.for_security(security_id) if t.id != purchase_id]
    if not others and uow.dividends.for_security(security_id):
        return [FieldError("security_id", DIVIDENDS_FIRST)]
    return []


def _classify(uow: UnitOfWork, items: Sequence[ImportItem]) -> list[ImportRow]:
    isins = dict.fromkeys(x.isin for x in items if isinstance(x, Settlement))
    known = {s.isin: s for isin in isins if (s := uow.securities.by_isin(isin)) is not None}
    wkns = dict.fromkeys(x.wkn for x in items if isinstance(x, DividendCredit))
    by_wkn = {wkn: s for wkn in wkns if (s := uow.securities.by_wkn(wkn)) is not None}
    trades = {s.id: uow.trades.for_security(s.id) for s in known.values() if s.id is not None}
    dividends = {
        s.id: uow.dividends.for_security(s.id) for s in by_wkn.values() if s.id is not None
    }
    return classify(items, known, by_wkn, trades, dividends)


def _security_for(uow: UnitOfWork, s: Settlement) -> Security:
    """The security of a settlement, made or given the WKN of the settlement where it is free.

    A WKN the security has already stays, as the investor may have corrected it.
    """
    security = uow.securities.by_isin(s.isin)
    free = bool(s.wkn) and uow.securities.by_wkn(s.wkn) is None
    if security is None:
        wkn = s.wkn if free else None
        return uow.securities.add(Security(None, s.isin, s.name, SecurityType.ETF, wkn))
    if security.wkn is None and free:
        security = replace(security, wkn=s.wkn)
        uow.securities.update(security)
    return security


def _store(uow: UnitOfWork, s: Settlement) -> None:
    security = _security_for(uow, s)
    assert security.id is not None  # noqa: S101 - a stored security always has an id
    uow.trades.add(
        Trade(
            id=None,
            security_id=security.id,
            kind=s.kind,
            date=s.date,
            quantity=s.quantity,
            price=s.price,
            costs=s.costs,
            venue=s.venue or None,
            note=f"Ordernummer {s.order_number}",
        )
    )


def _store_dividend(uow: UnitOfWork, row: ImportRow) -> None:
    """Store a dividend after the orders, which make the security a dividend may belong to."""
    d = row.item
    security = uow.securities.by_isin(row.isin)
    assert isinstance(d, DividendCredit)  # noqa: S101 - only rows of dividends come here
    assert security is not None  # noqa: S101 - classify found it
    assert security.id is not None  # noqa: S101 - a stored security always has an id
    note = f"Kupon Ref. {d.reference}" if d.reference else None
    uow.dividends.add(Dividend(None, security.id, d.date, d.amount, note))


def _performance(position: PositionValue, data: SecurityData, today: date) -> Performance:
    series = price_series(data.trades, data.manual, data.fetched)
    return performance(position, [(d, p) for d, p, _ in series], today)


class Orderbook:
    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork],
        clock: Clock,
        price_source: PriceSource | None = None,
        import_readers: Sequence[ImportReader] = (),
    ) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        # None while no key file is readable; the orderbook then works without fetching.
        self._price_source = price_source
        # In the order they are asked; the first that knows a file reads it.
        self._import_readers = tuple(import_readers)

    def today(self) -> date:
        """The day of the clock, so that an adapter needs no clock of its own."""
        return self._clock.today()

    def record_purchase(self, form: PurchaseForm) -> int | list[FieldError]:
        """Store a purchase and return the id of its security, or say why it was rejected."""
        purchase, new_security, errors = validate_purchase(form, self._clock.today())
        if purchase is None:
            return errors
        with self._uow_factory() as uow:
            if new_security is not None:
                security = uow.securities.by_isin(new_security.isin) or uow.securities.add(
                    new_security
                )
            elif (known := uow.securities.get(purchase.security_id)) is not None:
                security = known
            else:
                return [FieldError("security_id", UNKNOWN_SECURITY)]
            assert security.id is not None  # noqa: S101 - a stored security always has an id
            uow.trades.add(replace(purchase, security_id=security.id))
            return security.id

    def record_sale(self, security_id: int, form: SaleForm) -> list[FieldError] | None:
        """Store a sale the stock covers; an empty list means stored, None an unknown security."""
        result = validate_sale(form, security_id, self._clock.today())
        with self._uow_factory() as uow:
            if uow.securities.get(security_id) is None:
                return None
            if isinstance(result, list):
                return result
            allocation = allocate_fifo([*uow.trades.for_security(security_id), result])
            if isinstance(allocation, Uncovered):
                return [uncovered_error(allocation, result)]
            uow.trades.add(result)
        return []

    def record_dividend(self, security_id: int, form: DividendForm) -> list[FieldError] | None:
        """Store a dividend; an empty list means stored, None a security without a position."""
        result = validate_dividend(form, security_id, None, self._clock.today())
        with self._uow_factory() as uow:
            if uow.securities.get(security_id) is None:
                return None
            # Without an order there is no position to show the dividend on (AC-9).
            if not uow.trades.for_security(security_id):
                return None
            if isinstance(result, list):
                return result
            uow.dividends.add(result)
        return []

    def dividend(self, dividend_id: int) -> Dividend | None:
        with self._uow_factory() as uow:
            return uow.dividends.get(dividend_id)

    def correct_dividend(
        self, dividend_id: int, form: DividendForm
    ) -> int | list[FieldError] | None:
        """Store a corrected dividend and return the id of its security.

        None means the dividend is unknown; a list says why the correction was rejected.
        """
        with self._uow_factory() as uow:
            stored = uow.dividends.get(dividend_id)
            if stored is None:
                return None
            # The form has no security, so a dividend stays with the one it was recorded for.
            result = validate_dividend(form, stored.security_id, dividend_id, self._clock.today())
            if isinstance(result, list):
                return result
            uow.dividends.update(result)
        return stored.security_id

    def delete_dividend(self, dividend_id: int) -> int | None:
        """Delete a dividend and return the id of its security; None means it is unknown."""
        with self._uow_factory() as uow:
            stored = uow.dividends.get(dividend_id)
            if stored is None:
                return None
            uow.dividends.delete(dividend_id)
        return stored.security_id

    def purchase(self, purchase_id: int) -> Trade | None:
        with self._uow_factory() as uow:
            return _purchase(uow, purchase_id)

    def correct_purchase(
        self, purchase_id: int, form: PurchaseForm
    ) -> int | list[FieldError] | None:
        """Store a corrected purchase and return the id of the security it now belongs to.

        None means the purchase is unknown; a list says why the correction was rejected, also
        when it would leave a sale uncovered.
        """
        result = validate_purchase_edit(form, purchase_id, self._clock.today())
        if isinstance(result, list):
            return result
        with self._uow_factory() as uow:
            stored = _purchase(uow, purchase_id)
            if stored is None:
                return None
            if uow.securities.get(result.security_id) is None:
                return [FieldError("security_id", UNKNOWN_SECURITY)]
            if stored.security_id != result.security_id and (
                errors := _dividends_first(uow, purchase_id, stored.security_id)
            ):
                return errors
            security_ids = list(dict.fromkeys((stored.security_id, result.security_id)))
            if errors := _uncovered(uow, purchase_id, result, security_ids):
                return errors
            uow.trades.update(result)
        return result.security_id

    def delete_purchase(self, purchase_id: int) -> DeleteResult | list[FieldError] | None:
        """Delete a purchase; None means it is unknown, a list names the sale it would uncover."""
        with self._uow_factory() as uow:
            purchase = _purchase(uow, purchase_id)
            if purchase is None:
                return None
            if errors := _dividends_first(uow, purchase_id, purchase.security_id):
                return errors
            if errors := _uncovered(uow, purchase_id, None, [purchase.security_id]):
                return errors
            uow.trades.delete(purchase_id)
            remaining = len(uow.trades.for_security(purchase.security_id))
        return DeleteResult(purchase.security_id, remaining)

    def security(self, security_id: int) -> Security | None:
        with self._uow_factory() as uow:
            return uow.securities.get(security_id)

    def correct_security(
        self, security_id: int, name: str, type_text: str, isin: str, wkn: str = ""
    ) -> list[FieldError] | None:
        """Store corrected master data; an empty list means stored, None an unknown security."""
        result = validate_security(name, type_text, isin, security_id, wkn)
        errors = result if isinstance(result, list) else []
        with self._uow_factory() as uow:
            if uow.securities.get(security_id) is None:
                return None
            # Checked even when another field is invalid, so the form names every problem at once.
            # The UNIQUE constraint of the schema stays the last safeguard.
            other = uow.securities.by_isin(normalize_isin(isin))
            if other is not None and other.id != security_id:
                errors = [*errors, FieldError("isin", DUPLICATE_ISIN.format(name=other.name))]
            typed_wkn = wkn.strip().upper()
            owner = uow.securities.by_wkn(typed_wkn) if typed_wkn else None
            if owner is not None and owner.id != security_id:
                errors = [*errors, FieldError("wkn", DUPLICATE_WKN.format(name=owner.name))]
            if errors or isinstance(result, list):
                return errors
            uow.securities.update(result)
        return []

    def record_price(self, security_id: int, date_text: str, price_text: str) -> list[FieldError]:
        """Store a manual price, replacing one of the same day; an empty list means stored."""
        result = validate_price(date_text, price_text, self._clock.today())
        if isinstance(result, list):
            return result
        day, price = result
        with self._uow_factory() as uow:
            if uow.securities.get(security_id) is None:
                return [FieldError("security_id", UNKNOWN_SECURITY)]
            uow.prices.upsert_manual(ManualPrice(security_id, day, price))
        return []

    def can_fetch(self) -> bool:
        return self._price_source is not None

    def fetch_prices(self) -> FetchReport:
        """Fetch the last close of every open position, and a year of closes the first time.

        Each security is stored in its own transaction, so an error of the source keeps the
        prices stored before it and leaves the rest without a price (AC-6).
        """
        source = self._price_source
        if source is None:
            raise ValueError("Ohne Kursquelle gibt es keinen Abruf.")
        securities = [p.security for p in self.depot().positions]
        results: list[FetchResult] = []
        for index, security in enumerate(securities):
            try:
                results.append(self._fetch_security(source, security))
            except PriceSourceError as error:
                return FetchReport(results, str(error), securities[index:])
        return FetchReport(results, None, [])

    def _fetch_security(self, source: PriceSource, security: Security) -> FetchResult:
        assert security.id is not None  # noqa: S101 - a stored security always has an id
        listings = source.search(security.isin)
        listing = choose_listing(security.isin, listings)
        if listing is None:
            found = any(x.isin == security.isin for x in listings)
            return FetchResult(security, None, NO_EUR if found else NOT_FOUND)
        with self._uow_factory() as uow:
            first = not uow.prices.fetched_for_security(security.id)
        history = []
        if first:
            since = self._clock.today() - timedelta(days=_HISTORY_DAYS)
            history = source.history(listing.code, listing.exchange, since)
        # The close of the search comes last, so it wins over a history entry of its day.
        prices = [FetchedPrice(security.id, day, price) for day, price in history]
        prices.append(FetchedPrice(security.id, listing.close_date, listing.close))
        with self._uow_factory() as uow:
            uow.prices.upsert_fetched(prices)
        note = self._adjust_for_splits(source, security.id, listing)
        point = PricePoint(listing.close_date, listing.close, PriceOrigin.FETCHED)
        return FetchResult(security, point, None, note)

    def _adjust_for_splits(
        self, source: PriceSource, security_id: int, listing: Listing
    ) -> str | None:
        """Adjust the stored fetched prices for confirmed splits; the note on a jump left open."""
        # Only a jump asks for the split data, as the plan of EODHD allows few calls (AC-4).
        with self._uow_factory() as uow:
            stored = uow.prices.fetched_for_security(security_id)
        jumps = find_jumps(stored)
        if not jumps:
            return None
        try:
            splits = source.splits(listing.code, listing.exchange, jumps[0][0])
        except PriceSourceError as error:
            # The prices stay as they are, and the fetch of the other securities goes on (AC-5).
            return unconfirmed(jumps[0][1], str(error))
        adjusted, open_jump = adjust(stored, splits)
        with self._uow_factory() as uow:
            uow.prices.upsert_fetched(adjusted)
        return None if open_jump is None else unconfirmed(open_jump, NO_SPLIT)

    def can_import(self) -> bool:
        return bool(self._import_readers)

    def preview_import(self, files: Sequence[tuple[str, bytes]]) -> ImportPreview:
        """Read each file with the first reader that knows it and mark its entries; nothing
        is stored.

        The bytes go to the readers only, so nothing of a file but its name and the fields of
        its orders and dividends leaves this method (AC-8 of ext-0012, AC-7 of ext-0015).
        """
        if not self._import_readers:
            raise ValueError("Ohne Leser gibt es keinen Import.")
        items: list[ImportItem] = []
        unread: list[Unread] = []
        for filename, data in files:
            result = TOO_LARGE if len(data) > MAX_FILE_BYTES else self._read(data)
            if isinstance(result, str):
                unread.append(Unread(filename, result))
                continue
            for entry in result:
                if isinstance(entry, str):
                    unread.append(Unread(filename, entry))
                else:
                    items.append(entry)
        today = self._clock.today()
        checked = [(s, check_settlement(s, today)) for s in items]
        valid = [s for s, errors in checked if not errors]
        with self._uow_factory() as uow:
            taken = iter(_classify(uow, valid))
        # The invalid rows keep their place among the classified ones, in the order of the files.
        rows = [
            invalid_row(s, " ".join(e.message for e in errors)) if errors else next(taken)
            for s, errors in checked
        ]
        return ImportPreview(rows, unread)

    def _read(self, data: bytes) -> list[ImportItem | str] | str:
        for reader in self._import_readers:
            result = reader.read(data)
            if result is not None:
                return result
        return UNKNOWN_FILE

    def import_orders(self, rows: Sequence[Mapping[str, str]]) -> ImportResult | list[FieldError]:
        """Store the rows still to take, orders by day, then dividends; a wrong field in any row
        stores nothing.

        The rows come back from the page, so they are checked and marked again: an order or a
        dividend stored since the preview is not stored twice.
        """
        today = self._clock.today()
        items: list[ImportItem] = []
        errors: list[FieldError] = []
        for number, fields in enumerate(rows, start=1):
            result = item_from_fields(fields, today)
            if isinstance(result, list):
                errors.extend(FieldError(e.field, f"Zeile {number}: {e.message}") for e in result)
            else:
                items.append(result)
        if errors:
            return errors
        with self._uow_factory() as uow:
            taken = [r for r in _classify(uow, items) if r.status is ImportStatus.TAKEN]
            orders = [r.item for r in taken if isinstance(r.item, Settlement)]
            # Purchases first on a day, as the preview played them to cover the sales.
            for s in sorted(orders, key=lambda s: (s.date, s.kind is TradeKind.SELL)):
                _store(uow, s)
            for row in taken:
                if isinstance(row.item, DividendCredit):
                    _store_dividend(uow, row)
        return ImportResult(taken=len(taken), rejected=len(items) - len(taken))

    def securities(self) -> list[Security]:
        with self._uow_factory() as uow:
            return uow.securities.all()

    def position(self, security_id: int) -> PositionValue | None:
        """Value a position with the series of its price chart.

        None for an unknown security and for one without purchases.
        """
        with self._uow_factory() as uow:
            security = uow.securities.get(security_id)
            if security is None:
                return None
            trades = uow.trades.for_security(security_id)
            manual = uow.prices.for_security(security_id)
            fetched = uow.prices.fetched_for_security(security_id)
            dividends = uow.dividends.for_security(security_id)
        # A security without purchases holds nothing, and value_position cannot value it.
        if not trades:
            return None
        value = value_position(
            security, trades, manual, dividends, today=self._clock.today(), fetched=fetched
        )
        return replace(
            value, prices=price_series(trades, manual, fetched), marks=trade_marks(trades)
        )

    def depot(
        self,
        include_closed: bool = False,
        sort: DepotColumn = DepotColumn.NAME,
        descending: bool = False,
    ) -> DepotValue:
        """Value every position; closed ones are listed on request but always summed.

        The order of the positions does not change the sums, which value_depot computes first.

        The return per year of the sum is computed before closed positions are hidden, so it
        always counts their payments (AC-4).
        """
        with self._uow_factory() as uow:
            holdings = [
                (
                    s,
                    uow.trades.for_security(s.id),
                    uow.prices.for_security(s.id),
                    uow.dividends.for_security(s.id),
                    uow.prices.fetched_for_security(s.id),
                )
                for s in uow.securities.all()
                if s.id is not None
            ]
        # A security without purchases holds nothing, and value_position cannot value it.
        today = self._clock.today()
        depot = value_depot(
            [value_position(s, p, m, d, today=today, fetched=f) for s, p, m, d, f in holdings if p],
            today=today,
        )
        shown = [p for p in depot.positions if include_closed or not p.closed]
        return replace(depot, positions=sort_positions(shown, sort, descending))

    def analysis(self) -> Analysis | None:
        """The history, the allocation and the gains of the depot; None while no order is recorded.

        The gains include closed positions, which have made or lost money too (AC-4).
        """
        with self._uow_factory() as uow:
            holdings = [
                SecurityData(
                    s,
                    uow.trades.for_security(s.id),
                    uow.prices.for_security(s.id),
                    uow.prices.fetched_for_security(s.id),
                )
                for s in uow.securities.all()
                if s.id is not None
            ]
        today = self._clock.today()
        history = depot_history(holdings, today)
        if not history:
            return None
        positions = self.depot(include_closed=True).positions
        data = {h.security.id: h for h in holdings}
        return Analysis(
            history,
            by_security=allocation(positions, "security"),
            by_type=allocation(positions, "type"),
            gains=sort_positions(positions, DepotColumn.TOTAL_GAIN, descending=True),
            performance=[
                _performance(p, data[p.security.id], today) for p in positions if not p.closed
            ],
        )
