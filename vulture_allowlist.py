# vulture cannot see entry points called from outside the code, such as
# [project.scripts] or FastAPI routes; naming them here marks them used.
from orderbuch.adapters.web.app import (
    depot_page,
    dividend_page,
    dividend_post,
    order_delete_post,
    order_edit_page,
    order_edit_post,
    position_page,
    price_post,
    purchase_page,
    purchase_post,
    sale_page,
    sale_post,
    security_edit_page,
    security_edit_post,
    security_fields,
)
from orderbuch.main import main

ENTRY_POINTS = (
    main,
    depot_page,
    purchase_page,
    purchase_post,
    price_post,
    security_fields,
    position_page,
    order_edit_page,
    order_edit_post,
    order_delete_post,
    security_edit_page,
    security_edit_post,
    sale_page,
    sale_post,
    dividend_page,
    dividend_post,
)
