"""Property 5: Scam-check fictional domain/brand list integrity.

Feature: contest-compliance-audit, Property 5: Scam-check fictional domain/brand list integrity
**Validates: Requirements 4.2**

Every entry in BRAND_KEYWORDS / OFFICIAL_DOMAINS is either the declared allowlist entry (momo / momo.vn)
or uses the reserved `.example` TLD, and no entry matches a REAL_ENTITY_DENYLIST term.
"""

from __future__ import annotations

from hypothesis import assume, given, settings, strategies as st

from app.scamcheck import BRAND_KEYWORDS, OFFICIAL_DOMAINS
from scripts.denylist import ALLOWLIST, REAL_ENTITY_DENYLIST
from scripts.rule_check import scan_text

ALLOWED_KEYWORD, ALLOWED_DOMAIN = "momo", "momo.vn"

brand_entries = st.sampled_from(sorted(BRAND_KEYWORDS.items()))
domain_entries = st.sampled_from(sorted(OFFICIAL_DOMAINS.items()))


def _no_denylist_hit(*texts: str) -> bool:
    # Empty allowlist: the declared allowlist entry is checked separately, so nothing is exempted here.
    return all(scan_text(t, REAL_ENTITY_DENYLIST, {}) == [] for t in texts)


def _is_allowed_or_example(name: str, allowed: str) -> bool:
    return name == allowed or name.endswith(".example")


def test_allowlist_declares_momo():
    assert ALLOWED_KEYWORD in ALLOWLIST


@settings(max_examples=100, deadline=None)
@given(brand_entries)
def test_brand_keywords_are_fictional_or_allowlisted(entry):
    keyword, domain = entry
    if (keyword, domain) == (ALLOWED_KEYWORD, ALLOWED_DOMAIN):
        assert keyword in ALLOWLIST
        return
    assert domain.endswith(".example"), entry
    assert _no_denylist_hit(keyword, domain), entry


@settings(max_examples=100, deadline=None)
@given(domain_entries)
def test_official_domains_are_fictional_or_allowlisted(entry):
    domain, label = entry
    if domain == ALLOWED_DOMAIN:
        assert label.lower() == ALLOWED_KEYWORD
        return
    assert _is_allowed_or_example(domain, ALLOWED_DOMAIN), entry
    assert _no_denylist_hit(domain, label), entry


def test_brand_keyword_domains_are_official_domains():
    for keyword, domain in BRAND_KEYWORDS.items():
        assert domain in OFFICIAL_DOMAINS, (keyword, domain)


# ---------------------------------------------------------------------------------------------
# Property 6: Brand-impersonation detection on lookalike domains
# Feature: contest-compliance-audit, Property 6: Brand-impersonation detection on lookalike domains
# **Validates: Requirements 4.3**
# ---------------------------------------------------------------------------------------------
from app.scamcheck import analyze_url, check, registered_domain  # noqa: E402


@st.composite
def lookalike_hosts(draw):
    keyword, official = draw(brand_entries)
    chars = list(keyword)
    # character substitution o->0, l->1 (each occurrence independently chosen)
    for i, ch in enumerate(chars):
        if ch in "ol" and draw(st.booleans()):
            chars[i] = "0" if ch == "o" else "1"
    # hyphen insertion at 0..2 interior positions
    for _ in range(draw(st.integers(0, 2))):
        pos = draw(st.integers(1, len(chars) - 1))
        chars.insert(pos, "-")
    label = "".join(chars)
    base = label + "." + draw(st.sampled_from(["com", "net", "example", "xyz", "co.uk", "com.vn"]))
    # subdomain prefixing: none, a generic prefix, or the official domain used as a decoy prefix
    prefix = draw(st.sampled_from(["", "login.", "secure.", "www.", official + "."]))
    host = prefix + base
    return keyword, official, host


@settings(max_examples=200, deadline=None)
@given(lookalike_hosts())
def test_lookalike_hosts_flag_brand_impersonation(sample):
    keyword, official, host = sample
    # constrain to the property's precondition: registrable domain differs from the official one
    assume(registered_domain(host) != official)
    assume(registered_domain(host) not in OFFICIAL_DOMAINS)

    url = f"https://{host}/"
    report = analyze_url(url)
    assert report["host"] == host
    assert "brand_impersonation" in {i["code"] for i in report["issues"]}

    # evidence: the surfaced scam-check signal quotes the host taken from the input
    signals = check(f"Vào {url} để nhận ưu đãi")["signals"]
    hits = [s for s in signals if s["code"] == "brand_impersonation"]
    assert hits, host
    assert all(s["evidence"] and s["evidence"] in host and s["evidence"] in url for s in hits)
