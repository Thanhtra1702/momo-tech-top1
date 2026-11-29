"""Property 7: deep-link generators never resolve to a real commercial domain.

**Validates: Requirements 5.2**
"""

from urllib.parse import urlparse

from hypothesis import given, settings, strategies as st

from app.deeplinks import AIRPORT_CODES, event_link, lodging_link, tour_link, transport_link
from scripts.denylist import _COMMERCIAL

COMMERCIAL_TERMS = tuple(t.replace(" ", "") for t in _COMMERCIAL)

text = st.text(max_size=40)
city_key = st.one_of(st.sampled_from(sorted(AIRPORT_CODES)), text)
mode = st.sampled_from(["flight", "train", "bus", "other"])
date = st.dates().map(str)


def _assert_safe(url: str) -> None:
    parsed = urlparse(url)
    assert parsed.scheme == "https"
    host = (parsed.hostname or "").lower()
    assert host
    for term in COMMERCIAL_TERMS:
        assert term not in host, f"{host} matches commercial term {term}"


@settings(max_examples=150)
@given(mode, city_key, city_key, text, text, date)
def test_transport_link_host_not_commercial(m, ok, dk, o, d, dt):
    _assert_safe(transport_link(m, ok, dk, o, d, dt))


@settings(max_examples=150)
@given(text, text)
def test_event_link_host_not_commercial(title, city):
    _assert_safe(event_link(title, city))


@settings(max_examples=150)
@given(text, text)
def test_lodging_link_host_not_commercial(name, city):
    _assert_safe(lodging_link(name, city))


@settings(max_examples=150)
@given(text, text)
def test_tour_link_host_not_commercial(name, city):
    _assert_safe(tour_link(name, city))
