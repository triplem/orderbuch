# vulture cannot see entry points called from outside the code, such as
# [project.scripts] or FastAPI routes; naming them here marks them used.
from orderbuch.adapters.web.app import (
    index,
    kauf_page,
    kauf_post,
    kurs_post,
    neues_wertpapier,
    position_page,
)
from orderbuch.main import main

ENTRY_POINTS = (main, index, kauf_page, kauf_post, kurs_post, neues_wertpapier, position_page)
