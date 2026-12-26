import pytest

from guard.engines import ENGINES, engine_ids, resolve_engine


@pytest.mark.unit
@pytest.mark.parametrize(
    ("value", "engine_id", "alias", "family"),
    [
        ("postgres-public", "postgres-public", "5633", "postgresql"),
        ("5633", "postgres-public", "5633", "postgresql"),
        ("postgres-private", "postgres-private", "5715", "postgresql"),
        ("5715", "postgres-private", "5715", "postgresql"),
        ("mysql-public", "mysql-public", "5719", "mysql"),
        ("5719", "mysql-public", "5719", "mysql"),
        ("mysql-private", "mysql-private", "5726", "mysql"),
        ("5726", "mysql-private", "5726", "mysql"),
        ("mysql-ha", "mysql-ha", "8018", "mysql"),
        ("8018", "mysql-ha", "8018", "mysql"),
    ],
)
def test_resolve_engine(value: str, engine_id: str, alias: str, family: str) -> None:
    engine = resolve_engine(value)
    assert engine.engine_id == engine_id
    assert engine.alias == alias
    assert engine.family == family


@pytest.mark.unit
def test_unknown_engine() -> None:
    with pytest.raises(ValueError, match="unknown engine"):
        resolve_engine("oracle-ee")


@pytest.mark.unit
def test_five_engine_cases() -> None:
    assert len(ENGINES) == 5
    assert engine_ids() == (
        "postgres-public",
        "postgres-private",
        "mysql-public",
        "mysql-private",
        "mysql-ha",
    )


@pytest.mark.unit
@pytest.mark.parametrize("engine", ENGINES)
def test_engine_ports(engine) -> None:
    assert engine.port in {3306, 5432}
    assert engine.network_type in {"PUBLIC", "PRIVATE"}
