"""Alias table: maps spelling variants of the same organisation to one canonical name.

Rules are checked IN ORDER; the first match wins, so specific names go before generic ones.
This is a manual decision list, not machine learning: extend it after looking at the top
organisations in your own data (see the `unmapped_top_orgs` check in analysis/README.md).
"""
ORG_ALIASES = [
    # 1. Hospitals and universities (they win over placeholders: "Rigshospitalet Research Site" is Rigshospitalet).
    ("Rigshospitalet", ["rigshospitalet"]),
    # "frederiksberg hospital" and not bare "frederiksberg": "University of Copenhagen, Frederiksberg Campus" is a university.
    ("Bispebjerg and Frederiksberg Hospital", ["bispebjerg", "frederiksberg hospital", "frederiksberg university hospital"]),
    ("Herlev and Gentofte Hospital", ["herlev", "gentofte"]),
    ("Hvidovre Hospital", ["hvidovre"]),
    ("Amager Hospital", ["amager"]),
    ("Glostrup Hospital", ["glostrup"]),
    ("Nordsjaellands Hospital", ["nordsjaellands", "hillerod"]),
    ("Steno Diabetes Center Copenhagen", ["steno diabetes center copenhagen"]),
    ("Copenhagen Trial Unit", ["copenhagen trial unit"]),
    ("University of Copenhagen", ["university of copenhagen", "university copenhagen", "kobenhavns universitet",
                                  "august krogh", "nutrition exercise and sports"]),
    # 2. Placeholder names used by sponsors: the real hospital is unknown, so they must not be counted as one site.
    #    BEFORE the companies: "Novo Nordisk Investigational Site" is an unidentified site, not Novo Nordisk.
    ("Sponsor placeholder site (hospital not named)",
     ["investigative site", "investigational site", "research site", "local institution",
      "for additional information regarding"]),
    # 3. Companies.
    ("Novo Nordisk", ["novo nordisk"]),
    ("Lundbeck", ["lundbeck"]),
    ("LEO Pharma", ["leo pharma"]),
    ("Genmab", ["genmab"]),
    ("Ascendis Pharma", ["ascendis"]),
    ("Zealand Pharma", ["zealand pharma"]),
    ("Bavarian Nordic", ["bavarian nordic"]),
    # 4. Generic LAST: "Copenhagen University Hospital, Denmark" cannot be tied to one hospital.
    ("Copenhagen University Hospital (unspecified)", ["copenhagen university hospital"]),
]


def canonical_org(norm: str | None) -> str | None:
    """Canonical organisation name for a normalised name; falls back to the normalised name itself."""
    if not norm:
        return None
    for canonical, keys in ORG_ALIASES:
        if any(k in norm for k in keys):
            return canonical
    return norm
