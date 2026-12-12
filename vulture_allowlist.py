# vulture cannot see entry points called from outside the code, such as
# [project.scripts] or FastAPI routes; naming them here marks them used.
from orderbuch.adapters.web.app import (
    depot_page,
    kauf_page,
    kauf_post,
    kurs_post,
    neues_wertpapier,
    position_page,
)
from orderbuch.main import main

ENTRY_POINTS = (main, depot_page, kauf_page, kauf_post, kurs_post, neues_wertpapier, position_page)
