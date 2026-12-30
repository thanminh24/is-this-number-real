"""List every kind of cause and the set it belongs to."""

from dataclasses import dataclass

from evals.changes import recipes
from evals.changes.recipes import Recipe

STATE = None


@dataclass(frozen=True)
class Kind:
    """A cause. low and high bound the change before anything is planted."""

    name: str
    verdict: str
    cause: str
    scope_columns: tuple[str | None, ...]
    plant: str
    recipe: Recipe
    low: float = -0.08
    high: float = 0.08


NOT_ENOUGH = ("not_enough_evidence", "unknown")
NORMAL = ("normal", "none")
UNPLANTED = ("nothing", recipes.no_change)
AREAS = (STATE, "county", "category", "supplier")
ONE_COUNTY = ("county",)
ONE_SUPPLIER = ("supplier",)

DEVELOPMENT = (
    Kind(
        "store_stops",
        "business",
        "customer_stopped",
        ONE_COUNTY,
        "store_stops",
        recipes.one_store,
    ),
    Kind(
        "price_rise",
        "business",
        "price_change",
        ONE_SUPPLIER,
        "prices_rise",
        recipes.higher_price,
    ),
    Kind(
        "day_half_loaded",
        "data",
        "incomplete_load",
        AREAS,
        "day_cut",
        recipes.part_of_day,
    ),
    Kind(
        "day_loaded_twice",
        "data",
        "repeated_load",
        AREAS,
        "day_repeated",
        recipes.whole_day_again,
    ),
    Kind("small_fall", *NORMAL, AREAS, *UNPLANTED, -0.10, -0.03),
    Kind("small_rise_other_note", *NORMAL, AREAS, *UNPLANTED, 0.03, 0.10),
    Kind(
        "load_record_missing",
        *NOT_ENOUGH,
        AREAS,
        "day_cut_no_record",
        recipes.part_of_day,
    ),
    Kind(
        "store_note_missing",
        *NOT_ENOUGH,
        ONE_COUNTY,
        "store_stops",
        recipes.one_store,
    ),
)

LOCKED = (
    Kind(
        "product_out_of_stock",
        "business",
        "out_of_stock",
        ("supplier", "category"),
        "product_out",
        recipes.one_product,
    ),
    Kind(
        "promotion_ends",
        "business",
        "promotion_ended",
        ONE_SUPPLIER,
        "promotion_over",
        recipes.three_week_offer,
    ),
    Kind(
        "county_event",
        "business",
        "local_event",
        ONE_COUNTY,
        "stores_closed",
        recipes.many_stores,
    ),
    Kind(
        "drivers_strike",
        "business",
        "delivery_problem",
        AREAS,
        "no_deliveries",
        recipes.last_workdays,
    ),
    Kind(
        "late_load",
        "data",
        "late_load",
        AREAS,
        "days_not_loaded",
        recipes.last_workdays,
    ),
    Kind(
        "county_lost",
        "data",
        "missing_group",
        (STATE, "category", "supplier"),
        "county_dropped",
        recipes.one_county,
    ),
    Kind(
        "wrong_currency",
        "data",
        "wrong_currency",
        ONE_SUPPLIER,
        "wrong_unit",
        recipes.canadian_dollars,
    ),
    Kind(
        "returns_as_sales",
        "data",
        "returns_error",
        ONE_SUPPLIER,
        "returns_added",
        recipes.returned_goods,
    ),
    Kind("large_normal_fall", *NORMAL, AREAS, *UNPLANTED, -0.25, -0.12),
    Kind("normal_rise", *NORMAL, AREAS, *UNPLANTED, 0.10, 0.25),
    Kind(
        "mix_shift",
        *NORMAL,
        (STATE, "county"),
        "mix_shift",
        recipes.two_categories,
    ),
    Kind("after_odd_week", *NORMAL, AREAS, *UNPLANTED, 0.08, 0.25),
    Kind(
        "two_causes",
        *NOT_ENOUGH,
        AREAS,
        "day_cut_no_expected",
        recipes.part_of_day,
    ),
    Kind(
        "no_week_before",
        *NOT_ENOUGH,
        AREAS,
        "no_previous_week",
        recipes.no_change,
    ),
    Kind(
        "store_numbers_missing",
        *NOT_ENOUGH,
        ONE_COUNTY,
        "stores_hidden",
        recipes.one_store,
    ),
    Kind(
        "notes_disagree",
        *NOT_ENOUGH,
        ONE_COUNTY,
        "store_stops",
        recipes.one_store,
    ),
)

SETS = {"development": DEVELOPMENT, "locked": LOCKED}
HOLIDAY_WEEKS = (
    "2024-09-02",
    "2024-11-25",
    "2024-12-23",
    "2025-05-26",
    "2025-06-30",
    "2025-09-01",
    "2025-11-24",
)
