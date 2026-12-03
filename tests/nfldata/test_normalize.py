import pytest

from nfldata.players import normalize_name


@pytest.mark.parametrize("raw, expected", [
    ("T.J. Watt", "tj watt"),
    ("TJ Watt", "tj watt"),
    ("T. J. Watt", "tj watt"),
    ("J.Allen", "j allen"),
    ("Amon-Ra St. Brown", "amon ra st brown"),
    ("Odell Beckham Jr.", "odell beckham"),
    ("Kenneth Walker III", "kenneth walker"),
    ("Ja'Marr Chase", "jamarr chase"),
    ("José Núñez", "jose nunez"),
    ("", ""),
    (None, ""),
])
def test_normalize_name(raw, expected):
    assert normalize_name(raw) == expected
