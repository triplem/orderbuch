from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Annotated, cast

from fastapi import APIRouter, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from orderbuch.application.orderbook import Orderbook
from orderbuch.domain.model import PurchaseForm
from orderbuch.domain.validation import FieldError

_HERE = Path(__file__).parent
_CENT = Decimal("0.01")


def _eur(value: Decimal) -> str:
    rounded = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return f"{rounded:,.2f}".translate(str.maketrans(",.", ".,"))


def _german_date(value: date) -> str:
    return value.strftime("%d.%m.%Y")


_TEMPLATES = Jinja2Templates(directory=_HERE / "templates")
_TEMPLATES.env.filters["eur"] = _eur
_TEMPLATES.env.filters["german_date"] = _german_date

_EMPTY_FORM = PurchaseForm("", "", "ETF", "", "", "", "", "", "", "")

router = APIRouter()


class KaufFields(BaseModel):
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


def _kauf_response(
    request: Request, form: PurchaseForm, errors: list[FieldError] | None = None
) -> HTMLResponse:
    """The whole page, or only the form when htmx swaps it in place."""
    template = "_kauf_form.html" if _is_htmx(request) else "kauf.html"
    context = {
        "form": form,
        "errors": {e.field: e.message for e in errors or []},
        "securities": _orderbook(request).securities(),
    }
    return _TEMPLATES.TemplateResponse(request, template, context)


@router.get("/")
def index() -> RedirectResponse:
    return RedirectResponse("/kauf", status_code=303)


@router.get("/kauf")
def kauf_page(request: Request) -> HTMLResponse:
    return _kauf_response(request, _EMPTY_FORM)


@router.get("/kauf/neues-wertpapier")
def neues_wertpapier(request: Request, security_id: str = "") -> HTMLResponse:
    """The fields of a new security, or nothing once a known security is chosen."""
    return _TEMPLATES.TemplateResponse(
        request,
        "_neues_wertpapier.html",
        {"form": _EMPTY_FORM if not security_id else None, "errors": {}},
    )


@router.post("/kauf")
def kauf_post(request: Request, fields: Annotated[KaufFields, Form()]) -> Response:
    form = PurchaseForm(**fields.model_dump())
    result = _orderbook(request).record_purchase(form)
    if isinstance(result, list):
        return _kauf_response(request, form, result)
    location = f"/positionen/{result}"
    if _is_htmx(request):
        return Response(headers={"HX-Redirect": location})
    return RedirectResponse(location, status_code=303)


@router.get("/positionen/{security_id}")
def position_page(request: Request, security_id: int) -> HTMLResponse:
    position = _orderbook(request).position(security_id)
    if position is None:
        raise HTTPException(status_code=404, detail="Wertpapier nicht gefunden")
    return _TEMPLATES.TemplateResponse(request, "position.html", {"position": position})


def create_app(orderbook: Orderbook) -> FastAPI:
    app = FastAPI(title="Orderbuch", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.orderbook = orderbook
    app.include_router(router)
    app.mount("/static", StaticFiles(directory=_HERE / "static"), name="static")
    return app
