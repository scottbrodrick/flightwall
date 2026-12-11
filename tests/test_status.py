import pytest

from flightwall.models import FlightPhase
from flightwall.status import classify_phase


@pytest.mark.parametrize("alt,rate,ground,expected", [
    (5000, 1500, False, FlightPhase.CLIMBING),
    (5000, 300, False, FlightPhase.CLIMBING),
    (5000, 299, False, FlightPhase.LEVEL),
    (35000, 0, False, FlightPhase.CRUISING),
    (35000, -100, False, FlightPhase.CRUISING),
    (8000, -1200, False, FlightPhase.DESCENDING),
    (0, 0, True, FlightPhase.ON_GROUND),
    (12000, None, False, FlightPhase.UNKNOWN),
    (None, 0, False, FlightPhase.LEVEL),
])
def test_classify_phase(alt, rate, ground, expected):
    assert classify_phase(alt, rate, ground) is expected
