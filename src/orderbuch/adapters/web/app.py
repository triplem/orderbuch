from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any, cast
from urllib.parse import parse_qs, urlencode, urlsplit

from fastapi import APIRouter, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from orderbuch.adapters.web.format import chart_json, eur, pct
from orderbuch.application.orderbook import MAX_FILE_BYTES, MAX_FILES, Orderbook
from orderbuch.domain.history import HistoryPoint
from orderbuch.domain.model import (
    DepotColumn,
    Dividend,
    DividendCredit,
    DividendForm,
    FetchReport,
    ImportPreview,
    ImportStatus,
    PurchaseForm,
    SaleForm,
    Security,
    Trade,
)
from orderbuch.domain.validation import FieldError, cost_hint
from orderbuch.domain.valuation import PositionValue, Share

_HERE = Path(__file__).parent


def _german_date(value: date) -> str:
    return value.strftime("%d.%m.%Y")


def _or_dash(fmt: Callable[[Decimal], str]) -> Callable[[Decimal | None], str]:
    """A value that does not exist, such as the gain in percent of nothing open, shows as a dash."""
    return lambda value: "\N{EN DASH}" if value is None else fmt(value)


_TEMPLATES = Jinja2Templates(directory=_HERE / "templates")
_TEMPLATES.env.filters["eur"] = _or_dash(eur)
_TEMPLATES.env.filters["pct"] = _or_dash(pct)
_TEMPLATES.env.filters["german_date"] = _german_date
_TEMPLATES.env.globals["cost_hint"] = cost_hint
# A hidden field carries the exact amount in a form that parse_decimal reads back (ADR-0005).
_TEMPLATES.env.filters["plain"] = lambda value: f"{value:f}"
_TEMPLATES.env.tests["dividend"] = lambda item: isinstance(item, DividendCredit)
# tojson writes the chart data; its default json.dumps cannot write a Decimal as a number.
_TEMPLATES.env.policies["json.dumps_function"] = chart_json
_TEMPLATES.env.policies["json.dumps_kwargs"] = {}

_EMPTY_FORM = PurchaseForm("", "", "ETF", "", "", "", "", "", "", "")

router = APIRouter()


class PurchaseFields(BaseModel):
    security_id: str = ""
    name: str = ""
    type: str = ""
    isin: str = ""
    date: str = ""
    quantity: str = ""
    price: str = ""
    costs: str = ""
    venue: str = ""
    note: str = ""


def _orderbook(request: Request) -> Orderbook:
    return cast(Orderbook, request.app.state.orderbook)


def _is_htmx(request: Request) -> bool:
    return request.headers.get("HX-Request") == "true"


def _redirect(request: Request, location: str) -> Response:
    """htmx follows HX-Redirect with a full page load; a plain form follows the 303."""
    if _is_htmx(request):
        return Response(headers={"HX-Redirect": location})
    return RedirectResponse(location, status_code=303)


def _purchase_response(
    request: Request, form: PurchaseForm, errors: list[FieldError] | None = None
) -> HTMLResponse:
    """The whole page, or only the form when htmx swaps it in place."""
    template = "_purchase_form.html" if _is_htmx(request) else "purchase.html"
    context = {
        "form": form,
        "errors": {e.field: e.message for e in errors or []},
        "securities": _orderbook(request).securities(),
    }
    return _TEMPLATES.TemplateResponse(request, template, context)


@dataclass(frozen=True)
class DepotView:
    """What the address of the depot asks for."""

    sort: DepotColumn
    descending: bool
    hidden: frozenset[DepotColumn]
    closed: bool


# The costs stay hidden until chosen, as the product owner asked (ext-0027).
_DEFAULT_VIEW = DepotView(
    DepotColumn.NAME,
    descending=False,
    hidden=frozenset({DepotColumn.ORDER_COSTS, DepotColumn.COST_RATIO}),
    closed=False,
)
# The values FastAPI took as true when closed was a bool, so old addresses keep working.
_TRUE = frozenset({"1", "true", "on", "yes"})


def parse_view(sort: str, dir: str, hide: str | None, closed: str) -> DepotView:
    """An unknown value falls back to the default view, so an old or edited address opens.

    A hide, even an empty one, names exactly the hidden columns, so an old bookmark shows a
    column added later; only an address without hide hides those of the default view. The name
    cannot be hidden, since it is all that tells the rows apart.
    """
    column = DepotColumn(sort) if sort in DepotColumn else _DEFAULT_VIEW.sort
    if hide is None:
        hidden = _DEFAULT_VIEW.hidden
    else:
        hidden = frozenset(DepotColumn(v) for v in hide.split(",") if v in DepotColumn) - {
            DepotColumn.NAME
        }
    return DepotView(column, dir == "desc", hidden, closed=closed.lower() in _TRUE)


def depot_url(view: DepotView, **change: Any) -> str:
    """The address of the view with some values changed; values of the default view are left out."""
    target = replace(view, **change)
    params: dict[str, str] = {}
    if (target.sort, target.descending) != (_DEFAULT_VIEW.sort, _DEFAULT_VIEW.descending):
        params |= {"sort": target.sort.value, "dir": "desc" if target.descending else "asc"}
    # Written in full, also empty, since a missing hide means the hidden columns of the default.
    if target.hidden != _DEFAULT_VIEW.hidden:
        params["hide"] = ",".join(c.value for c in DepotColumn if c in target.hidden)
    if target.closed:
        params["closed"] = "1"
    # A bare comma keeps the hidden columns readable in the address bar and in a bookmark.
    return f"/?{urlencode(params, safe=',')}" if params else "/"


_TEMPLATES.env.globals["DepotColumn"] = DepotColumn
_TEMPLATES.env.globals["depot_url"] = depot_url


def _depot_response(
    request: Request, view: DepotView, report: FetchReport | None = None
) -> HTMLResponse:
    """The whole page, or only the table when a heading, the switch or the menu swaps it.

    When htmx restores a view it no longer holds, it needs the whole page. A fetch of prices
    swaps the table together with its report.
    """
    swap = _is_htmx(request) and "HX-History-Restore-Request" not in request.headers
    orderbook = _orderbook(request)
    depot = orderbook.depot(include_closed=view.closed, sort=view.sort, descending=view.descending)
    # Hidden closed positions still need the table and its switch; ask for them only if needed.
    has_positions = bool(depot.positions) or bool(orderbook.depot(include_closed=True).positions)
    context = {
        "depot": depot,
        "view": view,
        "has_positions": has_positions,
        "can_fetch": orderbook.can_fetch(),
        "key_path": request.app.state.key_path,
        "report": report,
        "today": orderbook.today(),
    }
    template = "depot.html"
    if report is not None:
        template = "_depot_body.html"
    elif swap:
        template = "_depot_table.html"
    # The table alone swaps in below the chart, so only the body and the page compute its data.
    if template != "_depot_table.html":
        analysis = orderbook.analysis()
        context["chart_data"] = (
            None if analysis is None else {"history": _history(analysis.history)}
        )
    response = _TEMPLATES.TemplateResponse(request, template, context)
    # The same address answers with a table or a page, so a cache must not mix them up.
    response.headers["Vary"] = "HX-Request"
    return response


@router.get("/")
def depot_page(
    request: Request,
    sort: str = "",
    dir: str = "",
    hide: str | None = None,
    closed: str = "",
    show: Annotated[list[str] | None, Query()] = None,
) -> Response:
    """The depot in the view of its address.

    The menu sends the columns it shows, since a browser sends only ticked boxes; the address
    names the hidden ones instead, so that a new column of a later item shows in old bookmarks.
    """
    if show is None:
        return _depot_response(request, parse_view(sort, dir, hide, closed))
    view = parse_view(sort, dir, ",".join(c for c in DepotColumn if c not in show), closed)
    if not _is_htmx(request):
        return RedirectResponse(depot_url(view), status_code=303)
    response = _depot_response(request, view)
    response.headers["HX-Push-Url"] = depot_url(view)
    return response


def _current_view(request: Request) -> DepotView:
    """The view of the page the button was clicked on, whose address htmx sends along.

    The table swaps its view without reloading the button, so the address is the only place
    that knows the current view.
    """
    # Blank values are kept, so that an empty hide stays apart from a missing one.
    query = parse_qs(
        urlsplit(request.headers.get("HX-Current-URL", "")).query, keep_blank_values=True
    )

    def first(name: str) -> str:
        return query.get(name, [""])[0]

    hide = query["hide"][0] if "hide" in query else None
    return parse_view(first("sort"), first("dir"), hide, first("closed"))


@router.post("/prices/fetch")
def fetch_post(request: Request) -> Response:
    """Fetch the prices of the open positions and show the table with what was stored."""
    orderbook = _orderbook(request)
    if not orderbook.can_fetch():
        raise HTTPException(status_code=409, detail="Kein Schlüssel für EODHD")
    report = orderbook.fetch_prices()
    if not _is_htmx(request):
        return RedirectResponse("/", status_code=303)
    return _depot_response(request, _current_view(request), report)


def _share(s: Share) -> dict[str, object]:
    return {"label": s.label, "value": s.value, "pct": s.pct}


def _history(points: list[HistoryPoint]) -> list[dict[str, object]]:
    return [{"day": p.day, "market_value": p.market_value, "cost": p.cost} for p in points]


@router.get("/analysis")
def analysis_page(request: Request) -> HTMLResponse:
    """The charts of the depot, or an empty state without them while no order is recorded."""
    orderbook = _orderbook(request)
    analysis = orderbook.analysis()
    chart_data = None
    if analysis is not None:
        chart_data = {
            "history": _history(analysis.history),
            "by_security": [_share(s) for s in analysis.by_security],
            "by_type": [_share(s) for s in analysis.by_type],
            "gains": [{"label": p.security.name, "value": p.total_gain} for p in analysis.gains],
            # The browser cuts the range from the whole series, so a click needs no request.
            "performance": {
                "today": orderbook.today(),
                "series": [
                    {"label": p.position.security.name, "prices": p.prices}
                    for p in analysis.performance
                ],
            },
        }
    return _TEMPLATES.TemplateResponse(
        request, "analysis.html", {"chart_data": chart_data, "analysis": analysis}
    )


@router.get("/purchases/new")
def purchase_page(request: Request) -> HTMLResponse:
    return _purchase_response(request, _EMPTY_FORM)


@router.get("/purchases/new/security-fields")
def security_fields(request: Request, security_id: str = "") -> HTMLResponse:
    """The fields of a new security, or nothing once a known security is chosen."""
    return _TEMPLATES.TemplateResponse(
        request,
        "_security_fields.html",
        {"form": _EMPTY_FORM if not security_id else None, "errors": {}},
    )


@router.post("/purchases")
def purchase_post(request: Request, fields: Annotated[PurchaseFields, Form()]) -> Response:
    form = PurchaseForm(**fields.model_dump())
    result = _orderbook(request).record_purchase(form)
    if isinstance(result, list):
        return _purchase_response(request, form, result)
    return _redirect(request, f"/positions/{result}")


@router.get("/orders/cost-hint")
def cost_hint_fragment(
    request: Request, quantity: str = "", price: str = "", costs: str = ""
) -> HTMLResponse:
    """The hint while typing; an invalid field shows none, as the form reports it on saving."""
    return _TEMPLATES.TemplateResponse(
        request, "_cost_hint.html", {"hint": cost_hint(quantity, price, costs)}
    )


def _form_amount(value: Decimal) -> str:
    # Unrounded, so saving the form unchanged keeps the stored amount exact (ADR-0005).
    return f"{value:f}".replace(".", ",")


def _edit_form(p: Trade) -> PurchaseForm:
    return PurchaseForm(
        security_id=str(p.security_id),
        name="",
        type="",
        isin="",
        date=_german_date(p.date),
        quantity=str(p.quantity),
        price=_form_amount(p.price),
        costs=_form_amount(p.costs),
        venue=p.venue or "",
        note=p.note or "",
    )


def _stored_purchase(request: Request, purchase_id: int) -> Trade:
    purchase = _orderbook(request).purchase(purchase_id)
    if purchase is None:
        raise HTTPException(status_code=404, detail="Order nicht gefunden")
    return purchase


def _order_response(
    request: Request, purchase: Trade, form: PurchaseForm, errors: list[FieldError] | None = None
) -> HTMLResponse:
    """The whole page, or only the form when htmx swaps it in place."""
    template = "_order_form.html" if _is_htmx(request) else "order_edit.html"
    context = {
        "purchase": purchase,
        "form": form,
        "errors": {e.field: e.message for e in errors or []},
        "securities": _orderbook(request).securities(),
    }
    return _TEMPLATES.TemplateResponse(request, template, context)


@router.get("/orders/{purchase_id}/edit")
def order_edit_page(request: Request, purchase_id: int) -> HTMLResponse:
    purchase = _stored_purchase(request, purchase_id)
    return _order_response(request, purchase, _edit_form(purchase))


@router.post("/orders/{purchase_id}/edit")
def order_edit_post(
    request: Request, purchase_id: int, fields: Annotated[PurchaseFields, Form()]
) -> Response:
    form = PurchaseForm(**fields.model_dump())
    result = _orderbook(request).correct_purchase(purchase_id, form)
    if result is None:
        raise HTTPException(status_code=404, detail="Order nicht gefunden")
    if isinstance(result, list):
        # The heading and the link back name the order as stored, not as typed.
        return _order_response(request, _stored_purchase(request, purchase_id), form, result)
    return _redirect(request, f"/positions/{result}")


class SecurityFields(BaseModel):
    name: str = ""
    type: str = ""
    isin: str = ""
    wkn: str = ""


def _stored_security(request: Request, security_id: int) -> Security:
    security = _orderbook(request).security(security_id)
    if security is None:
        raise HTTPException(status_code=404, detail="Wertpapier nicht gefunden")
    return security


def _security_response(
    request: Request,
    security: Security,
    fields: SecurityFields,
    errors: list[FieldError] | None = None,
) -> HTMLResponse:
    """The whole page, or only the form when htmx swaps it in place."""
    template = "_security_form.html" if _is_htmx(request) else "security_edit.html"
    context = {
        "security": security,
        "form": fields,
        "errors": {e.field: e.message for e in errors or []},
    }
    return _TEMPLATES.TemplateResponse(request, template, context)


@router.get("/securities/{security_id}/edit")
def security_edit_page(request: Request, security_id: int) -> HTMLResponse:
    security = _stored_security(request, security_id)
    fields = SecurityFields(
        name=security.name, type=security.type.value, isin=security.isin, wkn=security.wkn or ""
    )
    return _security_response(request, security, fields)


@router.post("/securities/{security_id}/edit")
def security_edit_post(
    request: Request, security_id: int, fields: Annotated[SecurityFields, Form()]
) -> Response:
    errors = _orderbook(request).correct_security(
        security_id, fields.name, fields.type, fields.isin, fields.wkn
    )
    if errors is None:
        raise HTTPException(status_code=404, detail="Wertpapier nicht gefunden")
    if errors:
        return _security_response(request, _stored_security(request, security_id), fields, errors)
    return _redirect(request, f"/positions/{security_id}")


@router.post("/orders/{purchase_id}/delete")
def order_delete_post(request: Request, purchase_id: int) -> Response:
    result = _orderbook(request).delete_purchase(purchase_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Order nicht gefunden")
    if isinstance(result, list):
        purchase = _stored_purchase(request, purchase_id)
        refusal = "; ".join(e.message for e in result)
        notice = f"Die Order vom {_german_date(purchase.date)} wurde nicht gelöscht: {refusal}"
        return _position_response(request, purchase.security_id, notice=notice)
    if result.remaining == 0:
        return _redirect(request, "/")
    return _redirect(request, f"/positions/{result.security_id}")


class SaleFields(BaseModel):
    date: str = ""
    quantity: str = ""
    price: str = ""
    costs: str = ""
    venue: str = ""
    note: str = ""


def _sale_response(
    request: Request, security_id: int, form: SaleForm, errors: list[FieldError] | None = None
) -> HTMLResponse:
    """The whole page, or only the form when htmx swaps it in place."""
    position = _orderbook(request).position(security_id)
    if position is None:
        raise HTTPException(status_code=404, detail="Position nicht gefunden")
    template = "_sale_form.html" if _is_htmx(request) else "sale_new.html"
    context = {
        "position": position,
        "form": form,
        "errors": {e.field: e.message for e in errors or []},
    }
    return _TEMPLATES.TemplateResponse(request, template, context)


@router.get("/positions/{security_id}/sales/new")
def sale_page(request: Request, security_id: int) -> HTMLResponse:
    return _sale_response(request, security_id, SaleForm("", "", "", "", "", ""))


@router.post("/positions/{security_id}/sales")
def sale_post(
    request: Request, security_id: int, fields: Annotated[SaleFields, Form()]
) -> Response:
    form = SaleForm(**fields.model_dump())
    errors = _orderbook(request).record_sale(security_id, form)
    if errors is None:
        raise HTTPException(status_code=404, detail="Wertpapier nicht gefunden")
    if errors:
        return _sale_response(request, security_id, form, errors)
    return _redirect(request, f"/positions/{security_id}")


class DividendFields(BaseModel):
    date: str = ""
    amount: str = ""
    note: str = ""


def _dividend_response(
    request: Request,
    security_id: int,
    form: DividendForm,
    errors: list[FieldError] | None = None,
    dividend: Dividend | None = None,
) -> HTMLResponse:
    """The whole page, or only the form when htmx swaps it in place.

    With a stored dividend the form corrects it, without one it records a new dividend.
    """
    position = _orderbook(request).position(security_id)
    if position is None:
        raise HTTPException(status_code=404, detail="Position nicht gefunden")
    page = "dividend_new.html" if dividend is None else "dividend_edit.html"
    template = "_dividend_form.html" if _is_htmx(request) else page
    context = {
        "position": position,
        "dividend": dividend,
        "form": form,
        "errors": {e.field: e.message for e in errors or []},
    }
    return _TEMPLATES.TemplateResponse(request, template, context)


@router.get("/positions/{security_id}/dividends/new")
def dividend_page(request: Request, security_id: int) -> HTMLResponse:
    return _dividend_response(request, security_id, DividendForm("", "", ""))


@router.post("/positions/{security_id}/dividends")
def dividend_post(
    request: Request, security_id: int, fields: Annotated[DividendFields, Form()]
) -> Response:
    form = DividendForm(**fields.model_dump())
    errors = _orderbook(request).record_dividend(security_id, form)
    if errors is None:
        raise HTTPException(status_code=404, detail="Position nicht gefunden")
    if errors:
        return _dividend_response(request, security_id, form, errors)
    return _redirect(request, f"/positions/{security_id}")


def _stored_dividend(request: Request, dividend_id: int) -> Dividend:
    dividend = _orderbook(request).dividend(dividend_id)
    if dividend is None:
        raise HTTPException(status_code=404, detail="Dividende nicht gefunden")
    return dividend


@router.get("/dividends/{dividend_id}/edit")
def dividend_edit_page(request: Request, dividend_id: int) -> HTMLResponse:
    d = _stored_dividend(request, dividend_id)
    form = DividendForm(date=_german_date(d.date), amount=_form_amount(d.amount), note=d.note or "")
    return _dividend_response(request, d.security_id, form, dividend=d)


@router.post("/dividends/{dividend_id}/edit")
def dividend_edit_post(
    request: Request, dividend_id: int, fields: Annotated[DividendFields, Form()]
) -> Response:
    form = DividendForm(**fields.model_dump())
    result = _orderbook(request).correct_dividend(dividend_id, form)
    if result is None:
        raise HTTPException(status_code=404, detail="Dividende nicht gefunden")
    if isinstance(result, list):
        d = _stored_dividend(request, dividend_id)
        return _dividend_response(request, d.security_id, form, result, dividend=d)
    return _redirect(request, f"/positions/{result}")


@router.post("/dividends/{dividend_id}/delete")
def dividend_delete_post(request: Request, dividend_id: int) -> Response:
    security_id = _orderbook(request).delete_dividend(dividend_id)
    if security_id is None:
        raise HTTPException(status_code=404, detail="Dividende nicht gefunden")
    return _redirect(request, f"/positions/{security_id}")


class PriceFields(BaseModel):
    date: str = ""
    price: str = ""


def _new_price_fields(request: Request) -> PriceFields:
    """A price is mostly entered on the day it is read, so the form offers that day."""
    return PriceFields(date=_german_date(_orderbook(request).today()))


def _price_chart(position: PositionValue) -> dict[str, object]:
    return {
        "prices": [
            {"day": day, "price": price, "origin": origin} for day, price, origin in position.prices
        ],
        "marks": [
            {"day": day, "kind": kind, "quantity": quantity, "price": price}
            for day, kind, quantity, price in position.marks
        ],
        "avg_price": position.avg_price,
        "avg_cost": position.avg_cost,
    }


def _position_response(
    request: Request,
    security_id: int,
    price_fields: PriceFields | None = None,
    errors: list[FieldError] | None = None,
    notice: str | None = None,
) -> Response:
    """The whole page, or only its body when htmx swaps it in place.

    The notice says why an order on the page was not changed.
    """
    position = _orderbook(request).position(security_id)
    if position is None:
        # 404 for an unknown security; one without purchases is kept but has no position.
        _stored_security(request, security_id)
        return _redirect(request, "/")
    template = "_position_body.html" if _is_htmx(request) else "position.html"
    context = {
        "position": position,
        "chart_data": _price_chart(position),
        "price_fields": price_fields or _new_price_fields(request),
        "errors": {e.field: e.message for e in errors or []},
        "notice": notice,
    }
    return _TEMPLATES.TemplateResponse(request, template, context)


@router.get("/positions/{security_id}")
def position_page(request: Request, security_id: int) -> Response:
    return _position_response(request, security_id)


@router.post("/positions/{security_id}/prices")
def price_post(
    request: Request, security_id: int, fields: Annotated[PriceFields, Form()]
) -> Response:
    errors = _orderbook(request).record_price(security_id, fields.date, fields.price)
    if errors:
        return _position_response(request, security_id, fields, errors)
    if _is_htmx(request):
        return _position_response(request, security_id)
    return RedirectResponse(f"/positions/{security_id}", status_code=303)


def _importer(request: Request) -> Orderbook:
    orderbook = _orderbook(request)
    if not orderbook.can_import():
        raise HTTPException(status_code=409, detail="Kein Leser für Abrechnungen")
    return orderbook


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _preview_summary(preview: ImportPreview) -> str:
    taken = sum(r.status is ImportStatus.TAKEN for r in preview.rows)
    rejected = len(preview.rows) - taken
    # Orders and dividends are counted together, so the summary names neither (wireframe).
    parts = [
        f"{taken} {'wird' if taken == 1 else 'werden'} übernommen"
        if taken
        else "nichts wird übernommen"
    ]
    if taken or rejected:
        parts.append(f"{rejected} abgewiesen")
    if preview.unread:
        parts.append(f"{_count(len(preview.unread), 'Datei', 'Dateien')} nicht gelesen")
    return "Vorschau: " + ", ".join(parts)


def _import_response(request: Request, status_code: int = 200, **context: object) -> HTMLResponse:
    """The whole page, or only the result below the file selection when htmx swaps it."""
    template = "_import_preview.html" if _is_htmx(request) else "import.html"
    return _TEMPLATES.TemplateResponse(
        request, template, _NO_IMPORT | context, status_code=status_code
    )


_NO_IMPORT: dict[str, object] = {"preview": None, "result": None, "errors": [], "refusal": None}


@router.get("/import")
def import_page(request: Request) -> HTMLResponse:
    _importer(request)
    return _TEMPLATES.TemplateResponse(request, "import.html", _NO_IMPORT)


@router.post("/import/preview")
def import_preview_post(
    request: Request, files: Annotated[list[UploadFile] | None, File()] = None
) -> HTMLResponse:
    """Read the chosen files into a preview; their bytes stay within this request (AC-8)."""
    orderbook = _importer(request)
    chosen = files or []
    if len(chosen) > MAX_FILES:
        return _import_response(request, refusal=f"Höchstens {MAX_FILES} Dateien auf einmal.")
    # One byte over the limit is enough to tell that a file is too large.
    preview = orderbook.preview_import(
        [(f.filename or "", f.file.read(MAX_FILE_BYTES + 1)) for f in chosen]
    )
    rejected = sum(r.status is not ImportStatus.TAKEN for r in preview.rows)
    return _import_response(
        request, preview=preview, summary=_preview_summary(preview), rejected=rejected
    )


_ROW_FIELDS = (
    "kind",
    "isin",
    "name",
    "date",
    "quantity",
    "price",
    "costs",
    "venue",
    "order_number",
    "wkn",
    "amount",
)


class ImportFields(BaseModel):
    """The hidden fields of the preview: one list per field, one entry per row to take.

    A row of a dividend leaves the fields of an order empty, and one of an order the amount.
    """

    kind: list[str] = []
    isin: list[str] = []
    name: list[str] = []
    date: list[str] = []
    quantity: list[str] = []
    price: list[str] = []
    costs: list[str] = []
    venue: list[str] = []
    order_number: list[str] = []
    wkn: list[str] = []
    amount: list[str] = []
    rejected: str = ""  # the rows the preview did not offer to take, counted in the result


@router.post("/import")
def import_post(request: Request, fields: Annotated[ImportFields, Form()]) -> HTMLResponse:
    orderbook = _importer(request)
    columns = [getattr(fields, name) for name in _ROW_FIELDS]
    if len({len(column) for column in columns}) > 1:
        errors = ["Die Vorschau ist unvollständig; bitte die Dateien neu einlesen."]
        return _import_response(request, 422, errors=errors)
    rows = [dict(zip(_ROW_FIELDS, values, strict=True)) for values in zip(*columns, strict=True)]
    result = orderbook.import_orders(rows)
    if isinstance(result, list):
        return _import_response(request, 422, errors=[e.message for e in result])
    earlier = int(fields.rejected) if fields.rejected.isdecimal() else 0
    return _import_response(request, result=result, rejected=result.rejected + earlier)


def create_app(orderbook: Orderbook, key_path: Path | None = None) -> FastAPI:
    """key_path is the key file the orderbook reads, named on the depot when it is missing."""
    app = FastAPI(title="Orderbuch", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.orderbook = orderbook
    app.state.key_path = key_path
    app.include_router(router)
    app.mount("/static", StaticFiles(directory=_HERE / "static"), name="static")
    return app
