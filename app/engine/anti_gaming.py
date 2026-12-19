"""Shared geometric, Bayesian cold-start, and anti-gaming marketplace rules."""

from __future__ import annotations

import math
from dataclasses import dataclass

EARTH_RADIUS_KM = 6371.0

# Bayesian smoothing prior for garage ratings
BAYESIAN_PRIOR_MEAN = 4.2
BAYESIAN_PRIOR_WEIGHT = 5.0

# Anti-gaming thresholds
LOWBALL_MEDIAN_RATIO = 0.45
HIGH_GHOST_THRESHOLD = 0.25
LOW_COMPLETION_THRESHOLD = 0.65
COLD_START_BOOST = 0.05


@dataclass(frozen=True)
class GamingAssessment:
    penalty: float
    boost: float
    flags: list[str]
    notes: list[str]


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two GPS points in kilometers."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(EARTH_RADIUS_KM * c, 2)


def bayesian_rating(rating_avg: float, rating_count: int) -> float:
    """Bayesian smoothed rating preventing 1-review 5.0-star cold-start distortion."""
    smoothed = (
        (rating_count * rating_avg) + (BAYESIAN_PRIOR_WEIGHT * BAYESIAN_PRIOR_MEAN)
    ) / (rating_count + BAYESIAN_PRIOR_WEIGHT)
    return round(smoothed, 3)


def assess_garage_integrity(
    *,
    base_labor_qar: float,
    market_median_labor_qar: float,
    completion_rate: float,
    ghost_rate: float,
    rating_count: int,
    verified_newcomer: bool,
    is_spam_flagged: bool,
    enable_anti_gaming: bool = True,
) -> GamingAssessment:
    """Evaluate cold-start discovery boost and anti-gaming demotion penalties for a garage."""
    penalty = 0.0
    boost = 0.0
    flags: list[str] = []
    notes: list[str] = []

    if verified_newcomer and rating_count < 5 and not is_spam_flagged:
        boost += COLD_START_BOOST
        flags.append("COLD_START_BOOST")
        notes.append(
            f"Verified newcomer discovery boost (+{COLD_START_BOOST:.2f}) to solve cold start fairly."
        )

    if not enable_anti_gaming:
        return GamingAssessment(penalty=0.0, boost=boost, flags=flags, notes=notes)

    if market_median_labor_qar > 0 and base_labor_qar < (
        LOWBALL_MEDIAN_RATIO * market_median_labor_qar
    ):
        penalty += 0.30
        flags.append("SUSPECT_LOWBALL")
        notes.append(
            f"Labor quote ({base_labor_qar:.0f} QAR) is under 45% of market median ({market_median_labor_qar:.0f} QAR) — flagged as bait pricing (-0.30)."
        )

    if ghost_rate > HIGH_GHOST_THRESHOLD or completion_rate < LOW_COMPLETION_THRESHOLD:
        penalty += 0.28
        flags.append("HIGH_GHOSTING_PENALTY")
        notes.append(
            f"High ghosting ({ghost_rate * 100:.0f}%) or low completion ({completion_rate * 100:.0f}%) demotes ranking (-0.28)."
        )

    if is_spam_flagged:
        penalty += 0.25
        flags.append("SPAM_FLAGGED")
        notes.append("Account flagged for spam/fake listings (-0.25).")

    return GamingAssessment(
        penalty=round(penalty, 3),
        boost=round(boost, 3),
        flags=flags,
        notes=notes,
    )


def assess_quote_integrity(
    *,
    price_qar: float,
    market_median_qar: float,
    is_duplicate_listing: bool,
    supplier_spam_strikes: int,
    supplier_reliability: float,
    enable_anti_gaming: bool = True,
) -> GamingAssessment:
    """Evaluate supplier/scrap quote for fake lowballing, duplicate spam, and unreliable sellers."""
    if not enable_anti_gaming:
        return GamingAssessment(penalty=0.0, boost=0.0, flags=[], notes=[])

    penalty = 0.0
    flags: list[str] = []
    notes: list[str] = []

    if market_median_qar > 0 and price_qar < (LOWBALL_MEDIAN_RATIO * market_median_qar):
        penalty += 0.35
        flags.append("SUSPECT_LOWBALL")
        notes.append(
            f"Price ({price_qar:.0f} QAR) is <45% of market median ({market_median_qar:.0f} QAR) — suspected fake lowball quote (-0.35)."
        )

    if is_duplicate_listing:
        penalty += 0.25
        flags.append("DUPLICATE_SPAM")
        notes.append("Duplicate listing from the same supplier for this RFQ (-0.25).")

    if supplier_spam_strikes >= 2 or supplier_reliability < 0.55:
        penalty += 0.20
        flags.append("UNRELIABLE_SELLER")
        notes.append(
            f"Seller reliability ({supplier_reliability * 100:.0f}%) / spam strikes ({supplier_spam_strikes}) triggered trust penalty (-0.20)."
        )

    return GamingAssessment(
        penalty=round(penalty, 3),
        boost=0.0,
        flags=flags,
        notes=notes,
    )
