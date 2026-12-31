import pytest
from conftest import BikeCompany, connect_as_owner

from app.company.database import MAX_ROWS, Database, DatabaseError
from app.core.briefing import describe_columns


@pytest.fixture
def database(bike_company: BikeCompany) -> Database:
    return Database(bike_company.reader_address, bike_company.schema)


def test_finds_only_the_tables_this_login_may_read(database: Database) -> None:
    tables = database.read_tables()
    assert list(tables) == ["Rides"]
    assert tables["Rides"]["Started On"] == "date"


def test_long_results_are_cut_and_marked(database: Database) -> None:
    result = database.query('SELECT ride_id FROM "Rides" ORDER BY ride_id;')
    assert len(result.rows) == MAX_ROWS
    assert result.has_more


def test_finds_columns_with_empty_values(bike_company: BikeCompany) -> None:
    """A missing value, an empty text and an empty list all count."""
    with connect_as_owner() as owner:
        owner.execute(
            f"CREATE TABLE {bike_company.schema}.fares AS SELECT * FROM (VALUES"
            " (1, 2, 'a', '{x}'::text[]), (2, NULL, '', '{}'))"
            ' AS fare (id, "Top Price", city, zones)'
        )
    database = Database(bike_company.owner_address, bike_company.schema)
    columns = database.read_tables()["fares"]
    assert database.find_gaps("fares", columns) == {
        "Top Price",
        "city",
        "zones",
    }
    text = describe_columns(database, "fares", columns)
    assert '"id" integer, "Top Price" integer (sometimes empty)' in text


def test_lists_the_values_of_columns_with_only_a_few(
    bike_company: BikeCompany,
) -> None:
    with connect_as_owner() as owner:
        owner.execute(
            f"CREATE TABLE {bike_company.schema}.plans AS"
            " SELECT 'plan ' || n AS name, repeat('long ', 20) AS remark,"
            " CASE WHEN n > 5 THEN '100k-1m' WHEN n > 2 THEN '<100k' END"
            " AS volume FROM generate_series(1, 20) AS n"
        )
    database = Database(bike_company.owner_address, bike_company.schema)
    columns = database.read_tables()["plans"]
    assert describe_columns(database, "plans", columns) == (
        '"name" text, "remark" text,'
        ' "volume" text (values: 100k-1m, <100k; sometimes empty)'
    )


def test_percent_signs_need_no_escaping(database: Database) -> None:
    statement = "SELECT count(*) FROM \"Rides\" WHERE city LIKE '%noi'"
    assert database.query(statement).rows == ((60,),)


@pytest.mark.parametrize(
    "statement",
    [
        'DELETE FROM "Rides"',
        "CREATE TABLE copied (id int)",
        'WITH gone AS (DELETE FROM "Rides" RETURNING *) SELECT * FROM gone',
        'SELECT 1; COMMIT; DELETE FROM "Rides"',
        "SELECT 1; SELECT 2",
        "SELECT * FROM load_log",
        "SELECT pg_read_file('/etc/passwd')",
    ],
)
def test_refuses_anything_but_one_allowed_select(
    database: Database, statement: str
) -> None:
    with pytest.raises(DatabaseError):
        database.query(statement)


def test_owner_login_is_also_held_to_reading(bike_company: BikeCompany) -> None:
    database = Database(bike_company.owner_address, bike_company.schema)
    with pytest.raises(DatabaseError):
        database.query('SELECT 1; COMMIT; DELETE FROM "Rides"')
    result = database.query('SELECT count(*) FROM "Rides"')
    assert result.rows == ((120,),)


def test_tells_a_reader_from_a_writer(
    database: Database, bike_company: BikeCompany
) -> None:
    owner = Database(bike_company.owner_address, bike_company.schema)
    assert not database.can_write()
    assert owner.can_write()


def test_connection_problem_does_not_show_the_password() -> None:
    address = "postgresql://someone:secret-word@127.0.0.1:1/none"
    with pytest.raises(DatabaseError) as caught:
        Database(address).query("SELECT 1")
    assert "secret-word" not in str(caught.value)


def test_says_when_only_a_part_of_the_table_was_read(
    bike_company: BikeCompany, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = Database(bike_company.reader_address, bike_company.schema)
    columns = {"city": "text"}
    whole = describe_columns(database, "Rides", columns)
    assert whole == '"city" text (values: Hanoi, Hue)'
    monkeypatch.setattr("app.company.database.SAMPLE_ROWS", 50)
    sampled = describe_columns(database, "Rides", columns)
    assert sampled == '"city" text (some of the values: Hanoi, Hue)'
