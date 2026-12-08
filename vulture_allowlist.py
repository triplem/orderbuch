# vulture cannot see entry points called from outside the code, such as
# [project.scripts] or, later, FastAPI routes; naming them here marks them used.
from orderbuch.main import main

ENTRY_POINTS = (main,)
