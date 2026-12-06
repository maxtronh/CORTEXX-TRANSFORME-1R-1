"""Unit-first measurement, interval, SI-prefix, and dimensional compatibility engine.

Implements M2.4.11 Phase 2 deterministic numeric parsing and comparison:
- Recognizes explicit physical units and SI prefixes without silently dropping
  measurements absent from a small property-keyword allowlist.
- Parses scientific notation, signed quantities, tolerance intervals (``a +/- b``),
  bounded ranges (``between a and b``), statistical qualifiers (``mean``,
  ``median``, ``outlier``), and catalog/version tags (``v2``, ``v3``).
- Preserves explicit unrecognized/malformed quantities as unresolved so callers
  fail closed rather than ignoring unverified numeric data.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .ir import MeasurementIR

_SCI_X10_VALID_RE = re.compile(
    r"^\s*([+-]?\d+(?:\.\d+)?)\s*[×x*]\s*10\^\s*([+-]?\d+)\s*$"
)
_SCI_E_VALID_RE = re.compile(r"^\s*([+-]?\d+(?:\.\d+)?)[eE]([+-]?\d+)\s*$")
_PLAIN_NUM_RE = re.compile(r"^\s*[+-]?\d+(?:\.\d+)?\s*$")

_BOUNDED_SIGN = r"(?:(?<=^)|(?<=[\s(\[=:,]))"
_NUM_EXPR = (
    rf"{_BOUNDED_SIGN}[+-]?\d+(?:\.\d+)?\s*[×x*]\s*10\^\s*(?:[+-]?\d+\.\d+|[+-]?\d+|[+-]?)"
    rf"|{_BOUNDED_SIGN}[+-]?\d+(?:\.\d+)?[eE](?:[+-]?\d+\.\d+|[+-]?\d+|[+-]?)"
    rf"|{_BOUNDED_SIGN}[+-]?\d+(?:\.\d+)?"
    r"|\d+(?:\.\d+)?\s*[×x*]\s*10\^\s*(?:[+-]?\d+\.\d+|[+-]?\d+|[+-]?)"
    r"|\d+(?:\.\d+)?[eE](?:[+-]?\d+\.\d+|[+-]?\d+|[+-]?)"
    r"|\d+(?:\.\d+)?"
)
_UNIT_EXPR = r"(?:°\s*[cC]\b|deg(?:rees?)?\s+[cC]\b|[a-zA-Zµμ/%][a-zA-Z0-9µμ/%^*-]*(?:/[a-zA-Z0-9^]+)?)"
_UNIT_EXPR_START_RE = re.compile(rf"({_UNIT_EXPR})")

_PM_INTERVAL_RE = re.compile(
    rf"(?<![a-zA-Z0-9_.-])({_NUM_EXPR})\s*(?:\+/-|±)\s*(\d+(?:\.\d+)?)\s*({_UNIT_EXPR})?",
    re.IGNORECASE,
)
_BETWEEN_INTERVAL_RE = re.compile(
    rf"\bbetween\s+({_NUM_EXPR})\s*({_UNIT_EXPR})?(?:\s+(?:and|to)\s+|\s*[-–—]\s*)({_NUM_EXPR})\s*({_UNIT_EXPR})?",
    re.IGNORECASE,
)
_FROM_TO_INTERVAL_RE = re.compile(
    rf"\bfrom\s+({_NUM_EXPR})\s*({_UNIT_EXPR})?\s+to\s+({_NUM_EXPR})\s*({_UNIT_EXPR})?",
    re.IGNORECASE,
)
_SHIFT_TREND_RE = re.compile(
    r"\b(?:shift\w*|chang\w*|increas\w*|decreas\w*|ros[ea]|rose|fell|fall\w*|drop\w*|improv\w*|declin\w*|grew|grow\w*|shrank|shrink\w*|vary\w*|drift\w*|migrat\w*|mov\w*|retreat\w*|adjust\w*)\b",
    re.IGNORECASE,
)
_CRATE_CONTEXT_RE = re.compile(
    r"\b(?:mah/g|capacity|cathode|anode|cycling|cycles|charge|discharge|battery|c-rate|c\s+rate)\b",
    re.IGNORECASE,
)
_CRATE_LOCAL_RE = re.compile(
    r"\b(?:cycles?|cycling|charge|discharge|c-rate|c\s+rate)\b",
    re.IGNORECASE,
)
_THERMAL_CONTEXT_RE = re.compile(
    r"\b(?:temp\w*|thermal|melt\w*|boil\w*|freez\w*|anneal\w*|kelvin|heat\w*|cool\w*|cryo\w*|bath|stage|incubat\w*|ferment\w*|chamber|stabiliz\w*|equilibrat\w*|oven|furnace|sensor)\b",
    re.IGNORECASE,
)
_DEGREE_MARKER_RE = re.compile(r"(?:°|deg(?:rees?)?)\s*$")
_WT_PERCENT_RE = re.compile(r"^\s*(?:weight\s+percent|wt\s*%|mol\s*%|vol\s*%)\b", re.IGNORECASE)
_CRATE_DIV_RE = re.compile(r"(?<![a-zA-Z0-9_.-])C/(\d+(?:\.\d+)?)\b")
_PREP_COND_AT_UNDER_RE = re.compile(
    r"\b(?:at|under)\s+(?:(?:approximately|approx|about|roughly)\s+|~\s*)?$",
    re.IGNORECASE,
)
_PRIMARY_COMPLEMENT_VERB_AT_RE = re.compile(
    r"\b(?:"
    r"peak(?:s|ed|ing)?|stabiliz(?:e|es|ed|ing)|remain(?:s|ed|ing)?|"
    r"measur(?:e|es|ed|ing)|melt(?:s|ed|ing)?|boil(?:s|ed|ing)?|"
    r"absorb(?:s|ed|ing)?|emit(?:s|ed|ing)?|operat(?:e|es|ed|ing)?|"
    r"averag(?:e|es|ed|ing)?"
    r")\s+(?:at|under)\s+(?:(?:approximately|approx|about|roughly)\s+|~\s*)?$",
    re.IGNORECASE,
)
_MEASUREMENT_RE = re.compile(
    rf"(?<![a-zA-Z0-9_.-])({_NUM_EXPR})\s*({_UNIT_EXPR})?"
)
_TIME_OF_DAY_RE = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?(?:\s*UTC)?\b", re.IGNORECASE)
_ISO_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_ORDINAL_RE = re.compile(r"\b\d+(?:st|nd|rd|th)\b", re.IGNORECASE)
_COUNT_RATIO_SPAN_RE = re.compile(r"\b\d+\s+out\s+of\s+\d+\b", re.IGNORECASE)
_DESIGNATION_SPAN_RE = re.compile(
    r"\b(?:\d{4}\s+[A-Z]{1,4}\d+[A-Z0-9]*|\d{4}-[A-Z0-9]+|[A-Z]{1,5}-\d{1,6})\b"
)
_YEAR_RE = re.compile(r"\b(1[89]\d{2}|20\d{2}|2100)\b")
_VERSION_TAG_RE = re.compile(r"\b(?:catalog\s+)?(v\d+(?:\.\d+)?)\b", re.IGNORECASE)
_PH_RE = re.compile(r"\bph\s+(\d+(?:\.\d+)?)\b", re.IGNORECASE)
_CONFIDENCE_FILTER_RE = re.compile(r"\b9[059]%\s*(?:ci|confidence)\b", re.IGNORECASE)

_WORD_RE = re.compile(r"[^\W_]+")
_CLAUSE_BREAK_RE = re.compile(
    r"[,;:\n]|\.(?!\d)|\b(?:while|whereas|although|though|yet|however|but|despite)\b",
    re.IGNORECASE,
)

UNIT_CANONICAL: dict[str, tuple[str, float]] = {
    # Astronomical / length
    "au": ("au", 1.0),
    "ld": ("ld", 1.0),
    "nm": ("length_m", 1e-9),
    "um": ("length_m", 1e-6),
    "mm": ("length_m", 1e-3),
    "cm": ("length_m", 1e-2),
    "m": ("length_m", 1.0),
    "meter": ("length_m", 1.0),
    "meters": ("length_m", 1.0),
    "km": ("length_m", 1000.0),
    "kilometer": ("length_m", 1000.0),
    "kilometers": ("length_m", 1000.0),
    # Mass
    "ng": ("mass_kg", 1e-12),
    "ug": ("mass_kg", 1e-9),
    "mcg": ("mass_kg", 1e-9),
    "mg": ("mass_kg", 1e-6),
    "g": ("mass_kg", 1e-3),
    "gram": ("mass_kg", 1e-3),
    "grams": ("mass_kg", 1e-3),
    "kg": ("mass_kg", 1.0),
    "kilogram": ("mass_kg", 1.0),
    "kilograms": ("mass_kg", 1.0),
    # Speed
    "m/s": ("speed_ms", 1.0),
    "km/s": ("speed_ms", 1000.0),
    "km/h": ("speed_ms", 1000.0 / 3600.0),
    "km/hr": ("speed_ms", 1000.0 / 3600.0),
    # Angle
    "deg": ("angle_deg", 1.0),
    "degree": ("angle_deg", 1.0),
    "degrees": ("angle_deg", 1.0),
    # Time
    "ms": ("time_s", 1e-3),
    "s": ("time_s", 1.0),
    "sec": ("time_s", 1.0),
    "second": ("time_s", 1.0),
    "seconds": ("time_s", 1.0),
    "min": ("time_s", 60.0),
    "minute": ("time_s", 60.0),
    "minutes": ("time_s", 60.0),
    "h": ("time_s", 3600.0),
    "hr": ("time_s", 3600.0),
    "hrs": ("time_s", 3600.0),
    "hour": ("time_s", 3600.0),
    "hours": ("time_s", 3600.0),
    "d": ("time_s", 86400.0),
    "day": ("time_s", 86400.0),
    "days": ("time_s", 86400.0),
    "yr": ("time_yr", 1.0),
    "yrs": ("time_yr", 1.0),
    "year": ("time_yr", 1.0),
    "years": ("time_yr", 1.0),
    "kyr": ("time_yr", 1000.0),
    "myr": ("time_yr", 1_000_000.0),
    "ma": ("time_yr", 1_000_000.0),
    # Temperature (kept separate by design)
    "k": ("temp_k", 1.0),
    "c": ("temp_c", 1.0),
    "°c": ("temp_c", 1.0),
    "deg c": ("temp_c", 1.0),
    # Frequency & rate
    "hz": ("freq_hz", 1.0),
    "khz": ("freq_hz", 1e3),
    "mhz": ("freq_hz", 1e6),
    "ghz": ("freq_hz", 1e9),
    "s^-1": ("rate_s", 1.0),
    # Energy
    "ev": ("energy_ev", 1.0),
    "kev": ("energy_ev", 1e3),
    "mev": ("energy_ev", 1e6),
    "gev": ("energy_ev", 1e9),
    "tev": ("energy_ev", 1e12),
    "j": ("energy_j", 1.0),
    "kj": ("energy_j", 1e3),
    "mj": ("energy_j", 1e6),
    "j/mol": ("molar_energy_jmol", 1.0),
    "kj/mol": ("molar_energy_jmol", 1e3),
    "mj/mol": ("molar_energy_jmol", 1e6),
    # Volume & flow
    "mm3": ("vol_m3", 1e-9),
    "mm^3": ("vol_m3", 1e-9),
    "cm3": ("vol_m3", 1e-6),
    "cm^3": ("vol_m3", 1e-6),
    "m3": ("vol_m3", 1.0),
    "m^3": ("vol_m3", 1.0),
    "ml": ("vol_m3", 1e-6),
    "l": ("vol_m3", 1e-3),
    "cm/s": ("speed_ms", 1e-2),
    "mm/s": ("speed_ms", 1e-3),
    # Time calendar units
    "week": ("time_s", 7.0 * 86400.0),
    "weeks": ("time_s", 7.0 * 86400.0),
    "month": ("time_mo", 1.0),
    "months": ("time_mo", 1.0),
    # Power, Irradiance, Flux, Magnetic, Electrical, Concentration, Pressure
    "w/m2": ("irradiance_wm2", 1.0),
    "w/m^2": ("irradiance_wm2", 1.0),
    "w/mk": ("therm_wmk", 1.0),
    "w/m-k": ("therm_wmk", 1.0),
    "us/cm": ("conductivity_sm", 1e-4),
    "µs/cm": ("conductivity_sm", 1e-4),
    "ms/cm": ("conductivity_sm", 0.1),
    "s/cm": ("conductivity_sm", 100.0),
    "cm2/vs": ("mobility_cm2vs", 1.0),
    "m2/vs": ("mobility_cm2vs", 1e4),
    "mv": ("voltage_v", 1e-3),
    "ma/cm2": ("current_density_am2", 10.0),
    "a/cm2": ("current_density_am2", 1e4),
    "pn": ("force_n", 1e-12),
    "nn": ("force_n", 1e-9),
    "un": ("force_n", 1e-6),
    "f/g": ("spec_cap_fg", 1.0),
    "a/s": ("drift_ms", 1e-10),
    "nm/s": ("drift_ms", 1e-9),
    "ohm": ("resistance_ohm", 1.0),
    "mohm": ("resistance_ohm", 1e-3),
    "mg/dl": ("conc_mgl", 10.0),
    "g/l": ("conc_mgl", 1000.0),
    "jy": ("flux_jy", 1.0),
    "mw": ("power_mw", 1.0),
    "pa": ("press_pa", 1.0),
    "kpa": ("press_pa", 1e3),
    "mpa": ("press_pa", 1e6),
    "gpa": ("press_pa", 1e9),
    "atm": ("press_atm", 1.0),
    "mmhg": ("press_pa", 133.32236842105263),
    "torr": ("press_pa", 133.32236842105263),
    "bar": ("press_pa", 1e5),
    "nt": ("mag_nt", 1.0),
    "v/mt": ("gain_vmt", 1.0),
    "mg/l": ("conc_mgl", 1.0),
    "ug/ml": ("conc_mgl", 1.0),
    "mg/ml": ("conc_mgl", 1e3),
    "mg/kg": ("conc_mgkg", 1.0),
    "u/ml": ("conc_uml", 1.0),
    "cfu/ml": ("conc_cfuml", 1.0),
    "nmol/l": ("conc_mol_l", 1e-9),
    "umol/l": ("conc_mol_l", 1e-6),
    "mmol/l": ("conc_mol_l", 1e-3),
    "mol/l": ("conc_mol_l", 1.0),
    "g/cm3": ("density_gcm3", 1.0),
    "du": ("col_du", 1.0),
    "psu": ("salinity_psu", 1.0),
    "ppm": ("conc_ppm", 1.0),
    "ppb": ("conc_ppb", 1.0),
    "sigma": ("stat_sigma", 1.0),
    # Dimensionless percentage
    "%": ("percent", 1.0),
    "percent": ("percent", 1.0),
    "pct": ("percent", 1.0),
    "wt%": ("percent", 1.0),
    "mol%": ("percent", 1.0),
    "vol%": ("percent", 1.0),
}

# Preserve case sensitivity where lowercase/uppercase denotes distinct physical dimensions (nm vs nM, mJ vs MJ).
_CASE_SENSITIVE_UNIT_CANONICAL: dict[str, tuple[str, float]] = {
    "pM": ("conc_mol_l", 1e-12),
    "nM": ("conc_mol_l", 1e-9),
    "uM": ("conc_mol_l", 1e-6),
    "µM": ("conc_mol_l", 1e-6),
    "mM": ("conc_mol_l", 1e-3),
    "M": ("conc_mol_l", 1.0),
    "nm": ("length_m", 1e-9),
    "um": ("length_m", 1e-6),
    "µm": ("length_m", 1e-6),
    "mm": ("length_m", 1e-3),
    "m": ("length_m", 1.0),
    "MJ/mol": ("molar_energy_jmol", 1e6),
    "kJ/mol": ("molar_energy_jmol", 1e3),
    "mJ/mol": ("molar_energy_jmol", 1e-3),
    "J/mol": ("molar_energy_jmol", 1.0),
    "S/m": ("conductivity_sm", 1.0),
    "mS/m": ("conductivity_sm", 1e-3),
    "uS/m": ("conductivity_sm", 1e-6),
    "µS/m": ("conductivity_sm", 1e-6),
    "µg": ("mass_kg", 1e-9),
}

PROPERTY_KEYWORDS = frozenset(
    {
        "albedo",
        "altitude",
        "axis",
        "brightness",
        "concentration",
        "conductivity",
        "confidence",
        "density",
        "depth",
        "diameter",
        "distance",
        "dose",
        "duration",
        "eccentricity",
        "efficiency",
        "elevation",
        "emissivity",
        "energy",
        "flux",
        "fraction",
        "frequency",
        "frp",
        "gain",
        "hardness",
        "height",
        "inclination",
        "index",
        "interval",
        "irradiance",
        "linewidth",
        "magnitude",
        "mass",
        "mobility",
        "moid",
        "overpotential",
        "period",
        "polarization",
        "population",
        "porosity",
        "pressure",
        "probability",
        "pseudocapacitance",
        "radius",
        "ratio",
        "residence",
        "resistance",
        "rotation",
        "salinity",
        "selectivity",
        "sensitivity",
        "speed",
        "strength",
        "temperature",
        "thickness",
        "titer",
        "transition",
        "velocity",
        "wavelength",
        "width",
        "yield",
    }
)

STAT_QUALIFIERS = frozenset(
    {
        "absolute",
        "aphelion",
        "average",
        "averaged",
        "ec50",
        "ed50",
        "estimated",
        "hazard",
        "ic50",
        "initial",
        "ld50",
        "maximum",
        "max",
        "mean",
        "median",
        "minimum",
        "min",
        "nominal",
        "observed",
        "outlier",
        "p50",
        "p95",
        "peak",
        "percentile",
        "perihelion",
        "predicted",
        "projected",
        "relative",
        "surface",
        "total",
    }
)

_STAT_QUALIFIER_CANONICAL: dict[str, str] = {
    "average": "mean",
    "averaged": "mean",
}


def _normalize_stat_qualifiers(quals: Iterable[str]) -> frozenset[str]:
    return frozenset(_STAT_QUALIFIER_CANONICAL.get(q, q) for q in quals)


_ENTITY_TYPE_PREFIXES = frozenset(
    {
        "spectrometer",
        "sensor",
        "node",
        "tank",
        "cell",
        "sector",
        "station",
        "borehole",
        "catalyst",
        "telescope",
        "sample",
        "receptor",
        "probe",
        "comet",
        "asteroid",
        "polymer",
        "gene",
        "protein",
        "isotope",
        "beam",
        "core",
        "trial",
        "catalog",
        "alloy",
        "compound",
        "solvent",
        "instrument",
        "reference",
        "diode",
        "target",
        "site",
        "basin",
        "watershed",
        "canyon",
        "enzyme",
        "antibody",
        "peptide",
        "kinase",
        "ligand",
        "liposome",
        "sorbent",
        "membrane",
        "composite",
        "regimen",
        "cohort",
        "batch",
        "nanocluster",
        "nanoparticle",
        "electrolyte",
        "drug",
        "device",
        "reactor",
        "strain",
        "factor",
        "agent",
        "material",
        "phase",
        "variant",
        "mutant",
    }
)


def _split_entity_prefix(token: str) -> tuple[str, str]:
    if "-" in token:
        head, rest = token.split("-", 1)
        if head in _ENTITY_TYPE_PREFIXES and rest:
            return (head, rest)
    return ("", token)


def _entity_tokens_compatible(a: str, b: str) -> bool:
    if a == b:
        return True
    pa, ba = _split_entity_prefix(a)
    pb, bb = _split_entity_prefix(b)
    if ba != bb:
        return False
    return not (pa and pb and pa != pb)


COUNT_KEYWORDS = frozenset(
    {
        "asteroids",
        "colonies",
        "comets",
        "datasets",
        "patients",
        "points",
        "samples",
        "wafers",
    }
)

DIMENSIONLESS_PROPERTIES = frozenset(
    {
        "albedo",
        "confidence",
        "eccentricity",
        "efficiency",
        "fraction",
        "index",
        "magnitude",
        "population",
        "porosity",
        "probability",
        "ratio",
        "selectivity",
        "yield",
    }
)
RATIO_DIMENSIONLESS_PROPERTIES = frozenset(
    {
        "albedo",
        "confidence",
        "eccentricity",
        "efficiency",
        "fraction",
        "porosity",
        "ratio",
        "selectivity",
        "yield",
    }
)

_NON_UNIT_FOLLOWERS = frozenset(
    {
        "a",
        "about",
        "above",
        "across",
        "after",
        "against",
        "ago",
        "among",
        "an",
        "and",
        "approximately",
        "are",
        "around",
        "as",
        "at",
        "be",
        "before",
        "behind",
        "below",
        "beneath",
        "beside",
        "between",
        "beyond",
        "by",
        "despite",
        "during",
        "et",
        "except",
        "for",
        "from",
        "has",
        "have",
        "in",
        "inside",
        "into",
        "is",
        "near",
        "next",
        "no",
        "not",
        "of",
        "on",
        "onto",
        "or",
        "outside",
        "over",
        "past",
        "per",
        "regarding",
        "respectively",
        "roughly",
        "since",
        "than",
        "that",
        "the",
        "then",
        "through",
        "throughout",
        "to",
        "toward",
        "towards",
        "under",
        "underneath",
        "until",
        "unto",
        "upon",
        "versus",
        "via",
        "vs",
        "was",
        "were",
        "well",
        "when",
        "where",
        "which",
        "with",
        "within",
        "all",
        "also",
        "both",
        "cold",
        "cool",
        "dry",
        "each",
        "even",
        "fold",
        "full",
        "half",
        "held",
        "here",
        "high",
        "hot",
        "just",
        "kept",
        "less",
        "low",
        "made",
        "more",
        "most",
        "new",
        "old",
        "once",
        "only",
        "pure",
        "raw",
        "run",
        "runs",
        "same",
        "set",
        "some",
        "soon",
        "such",
        "thus",
        "time",
        "very",
        "warm",
        "wet",
        "yet",
        "zero",
    }
) | PROPERTY_KEYWORDS | STAT_QUALIFIERS | COUNT_KEYWORDS

_BOUND_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"\b(?:did|does|do)\s+not\s+exceed\b|\bnot\s+exceed(?:ing)?\b|"
            r"\bat\s+or\s+below\b|\bat\s+or\s+under\b|"
            r"\b(?:less\s+than\s+or\s+equal\s+to|at\s+most|no\s+more\s+than|upper\s+bound|maximum|max)\b|<=|≤",
            re.IGNORECASE,
        ),
        "upper_inclusive",
    ),
    (
        re.compile(
            r"\b(?:greater\s+than\s+or\s+equal\s+to|at\s+least|no\s+less\s+than|lower\s+bound|minimum|min)\b|>=|≥",
            re.IGNORECASE,
        ),
        "lower_inclusive",
    ),
    (re.compile(r"\b(?:greater\s+than|more\s+than|exceed(?:s|ed)?|surpass(?:es|ed)?|above)\b|>", re.IGNORECASE), "lower_strict"),
    (re.compile(r"\b(?:less\s+than|fewer\s+than|below|under)\b|<", re.IGNORECASE), "upper_strict"),
)
_PRECISION_APPROX_RE = re.compile(r"\b(?:approximately|approx|about|roughly)\b|~", re.IGNORECASE)
_PRECISION_EXACT_RE = re.compile(r"\b(?:exactly|precisely)\b", re.IGNORECASE)


def parse_numeric_token(raw_num: str) -> tuple[float, bool]:
    """Parse plain decimal or unambiguous scientific notation cleanly."""
    if _PLAIN_NUM_RE.match(raw_num):
        try:
            val = float(raw_num)
        except ValueError:
            return (0.0, False)
        return (val, True) if math.isfinite(val) else (0.0, False)

    x10_match = _SCI_X10_VALID_RE.match(raw_num)
    if x10_match is not None:
        mantissa_str, exp_str = x10_match.group(1), x10_match.group(2)
        try:
            exp = int(exp_str)
            if abs(exp) > 308:
                return (0.0, False)
            val = float(f"{mantissa_str}e{exp}")
        except (ValueError, OverflowError):
            return (0.0, False)
        return (val, True) if math.isfinite(val) else (0.0, False)

    e_match = _SCI_E_VALID_RE.match(raw_num)
    if e_match is not None:
        mantissa_str, exp_str = e_match.group(1), e_match.group(2)
        try:
            exp = int(exp_str)
            if abs(exp) > 308:
                return (0.0, False)
            val = float(f"{mantissa_str}e{exp}")
        except (ValueError, OverflowError):
            return (0.0, False)
        return (val, True) if math.isfinite(val) else (0.0, False)

    return (0.0, False)


def _is_valid_single_letter_unit(raw_unit: str, text: str, end_pos: int) -> bool:
    if raw_unit == "M":
        next_ch = text[end_pos : end_pos + 1]
        return not (next_ch and (next_ch.isdigit() or next_ch in ("-", "_")))
    low = raw_unit.lower()
    if low not in ("h", "d", "m", "g", "s", "k", "c", "j", "l"):
        return True
    # Uppercase "D" / "H" / "L" (e.g. "3 D scan", "2 H2O") vs standalone unit; note "L" allowed for volume after digit.
    if raw_unit in ("H", "D"):
        return False
    next_ch = text[end_pos : end_pos + 1]
    return not (next_ch and (next_ch.isdigit() or next_ch in ("-", "_")))


def _extract_precision_and_bound(text_slice: str) -> tuple[str | None, str | None]:
    precision: str | None = None
    if _PRECISION_EXACT_RE.search(text_slice):
        precision = "exact"
    elif _PRECISION_APPROX_RE.search(text_slice):
        precision = "approx"

    bound: str | None = None
    for pat, label in _BOUND_PATTERNS:
        if pat.search(text_slice):
            bound = label
            break
    return (precision, bound)


def _classify_unit(
    raw_unit: str | None,
    raw_unit_cased: str | None,
    text: str,
    end_pos: int,
) -> tuple[str, float, bool, bool]:
    """Return ``(unit_family, scale_factor, known_unit, unit_consumed)``."""
    unit_key = raw_unit.lower() if raw_unit else ""
    if raw_unit_cased and len(raw_unit_cased) == 1 and raw_unit_cased.lower() in ("h", "d", "m", "g", "s", "k", "c", "j", "l"):
        if not _is_valid_single_letter_unit(raw_unit_cased, text, end_pos):
            return (f"unknown:{unit_key}", 1.0, False, True)
    elif unit_key in ("h", "d", "m", "g", "s", "k", "c", "j", "l") and raw_unit_cased is None:
        return (f"unknown:{unit_key}", 1.0, False, True)
    if raw_unit_cased and raw_unit_cased in _CASE_SENSITIVE_UNIT_CANONICAL:
        family, factor = _CASE_SENSITIVE_UNIT_CANONICAL[raw_unit_cased]
        return (family, factor, True, True)
    if unit_key and unit_key in UNIT_CANONICAL:
        family, factor = UNIT_CANONICAL[unit_key]
        return (family, factor, True, True)
    if unit_key and unit_key in ("percentage",) and "points" in text[end_pos : end_pos + 12].lower():
        return ("percent", 1.0, True, True)
    if unit_key and unit_key not in _NON_UNIT_FOLLOWERS:
        # Ignore common English words following numbers (only treat short/symbolic or unknown units)
        if "/" in unit_key or "^" in unit_key or unit_key in {"furlong", "furlongs", "knots", "cubits", "sigma", "band"}:
            return (f"unknown:{unit_key}", 1.0, False, True)
        # Unknown short alphabetic token directly after a number when not a capitalized noun:
        is_cap = bool(raw_unit_cased and raw_unit_cased[:1].isupper())
        if len(unit_key) <= 4 and not is_cap:
            return (f"unknown:{unit_key}", 1.0, False, True)
        return ("unitless", 1.0, True, False)
    return ("unitless", 1.0, True, False)


def _ignored_spans(text: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    for pat in (_TIME_OF_DAY_RE, _ISO_DATE_RE, _ORDINAL_RE, _COUNT_RATIO_SPAN_RE, _DESIGNATION_SPAN_RE, _PH_RE, _CONFIDENCE_FILTER_RE):
        for m in pat.finditer(text):
            spans.append((m.start(), m.end()))
    for m in _YEAR_RE.finditer(text):
        tail = text[m.end() :].lstrip()
        next_unit_m = _UNIT_EXPR_START_RE.match(tail)
        if next_unit_m and (
            next_unit_m.group(1).lower() in UNIT_CANONICAL
            or next_unit_m.group(1).lower() in COUNT_KEYWORDS
        ):
            continue
        if tail.startswith(("±", "+/-")):
            continue
        spans.append((m.start(), m.end()))
    return spans


def _in_spans(start: int, end: int, spans: Sequence[tuple[int, int]]) -> bool:
    return any(s <= start and end <= e for s, e in spans)


def _overlap_spans(start: int, end: int, spans: Sequence[tuple[int, int]]) -> bool:
    return any(not (end <= s or start >= e) for s, e in spans)


def _clause_spans(lowered: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    start = 0
    for m in _CLAUSE_BREAK_RE.finditer(lowered):
        spans.append((start, m.start()))
        start = m.end()
    spans.append((start, len(lowered)))
    return spans


def _clause_index_for(pos: int, clause_spans: Sequence[tuple[int, int]]) -> int:
    for idx, (s, e) in enumerate(clause_spans):
        if s <= pos <= e:
            return idx
    for idx, (s, _) in enumerate(clause_spans):
        if pos < s:
            return max(0, idx - 1)
    return max(0, len(clause_spans) - 1)


def _is_crate_context(
    text: str,
    num_start: int,
    num_end: int,
    unit_start: int | None,
    match_end: int,
    clause_start: int,
    clause_end: int,
    prev_meas_end: int,
    next_meas_start: int,
) -> bool:
    pre_num = text[max(0, num_end - 1) : unit_start if unit_start is not None else num_end]
    if _DEGREE_MARKER_RE.search(pre_num):
        return False
    clause_win = text[clause_start:clause_end]
    if not _CRATE_CONTEXT_RE.search(clause_win):
        return False
    local_lo = max(clause_start, prev_meas_end, num_start - 36)
    local_hi = min(clause_end, next_meas_start, match_end + 36)
    local_win = text[local_lo:local_hi]
    if _THERMAL_CONTEXT_RE.search(local_win):
        return False
    if _CRATE_LOCAL_RE.search(local_win):
        return True
    return not _THERMAL_CONTEXT_RE.search(clause_win)


def _split_local_context(
    lowered: str,
    num_start: int,
    fwd_anchor: int,
    prev_end: int,
    next_start: int,
) -> tuple[set[str], set[str], set[str], set[str], set[str], set[str], str | None, str]:
    back_lo = max(prev_end, num_start - 96)
    back_slice = lowered[back_lo:num_start]
    breaks = list(_CLAUSE_BREAK_RE.finditer(back_slice))
    if breaks:
        back_slice = back_slice[breaks[-1].end() :]
    back_tokens = set(_WORD_RE.findall(back_slice))
    back_props = set(back_tokens & PROPERTY_KEYWORDS)
    back_quals = set(_normalize_stat_qualifiers(back_tokens & STAT_QUALIFIERS))
    back_counts = set(back_tokens & COUNT_KEYWORDS)

    fwd_hi = min(next_start, fwd_anchor + 36)
    fwd_slice = lowered[fwd_anchor:fwd_hi]
    fbreak = _CLAUSE_BREAK_RE.search(fwd_slice)
    if fbreak is not None:
        fwd_slice = fwd_slice[: fbreak.start()]
    fwd_props: set[str] = set()
    fwd_quals: set[str] = set()
    fwd_counts: set[str] = set()
    for tok in _WORD_RE.findall(fwd_slice):
        if tok in PROPERTY_KEYWORDS:
            fwd_props.add(tok)
        elif tok in STAT_QUALIFIERS:
            fwd_quals.add(_STAT_QUALIFIER_CANONICAL.get(tok, tok))
        elif tok in COUNT_KEYWORDS:
            fwd_counts.add(tok)
        elif tok in ("of", "the", "a", "an", "in", "by"):
            continue
        else:
            break

    ver_match = list(_VERSION_TAG_RE.finditer(back_slice))
    version_tag = ver_match[-1].group(1).lower() if ver_match else None
    return (
        back_props,
        fwd_props,
        back_quals,
        fwd_quals,
        back_counts,
        fwd_counts,
        version_tag,
        back_slice,
    )


def _local_context(
    lowered: str,
    num_start: int,
    fwd_anchor: int,
    prev_end: int,
    next_start: int,
    *,
    clause_meas_count: int = 1,
    has_later_primary: bool = False,
) -> tuple[set[str], set[str], set[str], str | None, str]:
    (
        back_props,
        fwd_props,
        back_quals,
        fwd_quals,
        back_counts,
        fwd_counts,
        version_tag,
        back_slice,
    ) = _split_local_context(lowered, num_start, fwd_anchor, prev_end, next_start)
    if (
        clause_meas_count >= 2
        and has_later_primary
        and _PREP_COND_AT_UNDER_RE.search(back_slice)
        and not _PRIMARY_COMPLEMENT_VERB_AT_RE.search(back_slice)
    ):
        return (fwd_props, fwd_quals, fwd_counts, version_tag, back_slice)
    return (
        back_props | fwd_props,
        back_quals | fwd_quals,
        back_counts | fwd_counts,
        version_tag,
        back_slice,
    )


@dataclass
class _MeasCandidate:
    kind: str  # "pm" | "range" | "scalar"
    span_start: int
    span_end: int
    num_start: int
    fwd_anchor: int
    value: float
    value_high: float | None
    is_interval: bool
    unit_raw: str
    unit_family: str
    known_unit: bool
    consumed: bool
    num_valid: bool
    is_signed_explicit: bool
    is_noise: bool
    raw_text: str
    clause_idx: int


def extract_measurements(
    text: str,
    *,
    clause_entities: frozenset[str] = frozenset(),
) -> tuple[MeasurementIR, ...]:
    """Extract normalized ``MeasurementIR`` items with intervals and qualifiers."""
    lowered = text.lower()
    skip_spans = _ignored_spans(text)
    clause_spans = _clause_spans(lowered)
    claimed_spans: list[tuple[int, int]] = []
    candidates: list[_MeasCandidate] = []

    # 1. Extract +/- uncertainty intervals (e.g., "11.0 +/- 0.5 kg")
    for m in _PM_INTERVAL_RE.finditer(text):
        if _overlap_spans(m.start(), m.end(), skip_spans):
            continue
        center, c_ok = parse_numeric_token(m.group(1))
        err, e_ok = parse_numeric_token(m.group(2))
        raw_unit_cased = m.group(3)
        raw_unit = raw_unit_cased.lower() if raw_unit_cased else ""
        if c_ok and e_ok and err >= 0.0:
            family, factor, known_unit, consumed = _classify_unit(
                raw_unit, raw_unit_cased, text, m.end()
            )
            span_end = m.end() if consumed else m.end(2)
            c_idx = _clause_index_for(m.start(), clause_spans)
            c_start, c_end = clause_spans[c_idx]
            if family == "temp_c" and raw_unit == "c" and _is_crate_context(
                text, m.start(), m.end(2), m.start(3) if raw_unit_cased else None, span_end, c_start, c_end, c_start, c_end
            ):
                family, factor, known_unit, consumed = ("c_rate", 1.0, True, True)
            lo = (center - err) * factor
            hi = (center + err) * factor
            claimed_spans.append((m.start(), span_end))
            candidates.append(
                _MeasCandidate(
                    kind="pm",
                    span_start=m.start(),
                    span_end=span_end,
                    num_start=m.start(),
                    fwd_anchor=span_end,
                    value=lo,
                    value_high=hi,
                    is_interval=True,
                    unit_raw=raw_unit if consumed else "",
                    unit_family=family,
                    known_unit=known_unit,
                    consumed=consumed,
                    num_valid=True,
                    is_signed_explicit=m.group(1).lstrip().startswith(("+", "-")),
                    is_noise=False,
                    raw_text=text[m.start() : span_end],
                    clause_idx=c_idx,
                )
            )

    # 2. Extract "between A [unit] and B [unit]" and static "from A [unit] to B [unit]" intervals
    for pat, check_shift in ((_BETWEEN_INTERVAL_RE, False), (_FROM_TO_INTERVAL_RE, True)):
        for m in pat.finditer(text):
            if _overlap_spans(m.start(), m.end(), skip_spans) or _overlap_spans(m.start(), m.end(), claimed_spans):
                continue
            if check_shift:
                lead = lowered[max(0, m.start() - 48) : m.start()]
                if _SHIFT_TREND_RE.search(lead):
                    continue
            v1, ok1 = parse_numeric_token(m.group(1))
            v2, ok2 = parse_numeric_token(m.group(3))
            if not (ok1 and ok2):
                continue
            u1_cased = m.group(2)
            u2_cased = m.group(4)
            c_idx = _clause_index_for(m.start(), clause_spans)
            c_start, c_end = clause_spans[c_idx]
            if u1_cased and u2_cased and u1_cased.lower() != u2_cased.lower():
                f1, k1, ku1, c1 = _classify_unit(u1_cased.lower(), u1_cased, text, m.end(2))
                f2, k2, ku2, c2 = _classify_unit(u2_cased.lower(), u2_cased, text, m.end())
                if not _families_equivalent_or_affine(f1, f2):
                    continue
                if f1 != f2:
                    sv1 = _to_affine_kelvin(v1 * k1, f1)
                    sv2 = _to_affine_kelvin(v2 * k2, f2)
                    family = "temp_k"
                else:
                    sv1 = v1 * k1
                    sv2 = v2 * k2
                    family = f2
                lo, hi = min(sv1, sv2), max(sv1, sv2)
                known_unit = ku1 and ku2
                consumed = c1 or c2
                u_low = u2_cased.lower()
            else:
                u_cased = u2_cased or u1_cased
                u_low = u_cased.lower() if u_cased else ""
                family, factor, known_unit, consumed = _classify_unit(
                    u_low, u_cased, text, m.end()
                )
                if family == "temp_c" and u_low == "c" and _is_crate_context(
                    text, m.start(), m.end(3), None, m.end(), c_start, c_end, c_start, c_end
                ):
                    family, factor, known_unit, consumed = ("c_rate", 1.0, True, True)
                lo, hi = min(v1, v2) * factor, max(v1, v2) * factor
            claimed_spans.append((m.start(), m.end()))
            candidates.append(
                _MeasCandidate(
                    kind="range",
                    span_start=m.start(),
                    span_end=m.end(),
                    num_start=m.start(),
                    fwd_anchor=m.end(),
                    value=lo,
                    value_high=hi,
                    is_interval=True,
                    unit_raw=u_low if consumed else "",
                    unit_family=family,
                    known_unit=known_unit,
                    consumed=consumed,
                    num_valid=True,
                    is_signed_explicit=False,
                    is_noise=False,
                    raw_text=text[m.start() : m.end()],
                    clause_idx=c_idx,
                )
            )

    # 3a. Extract fractional electrochemistry C-rate notation (e.g., "C/2", "C/5")
    for cm in _CRATE_DIV_RE.finditer(text):
        if _overlap_spans(cm.start(), cm.end(), skip_spans) or _overlap_spans(cm.start(), cm.end(), claimed_spans):
            continue
        c_idx = _clause_index_for(cm.start(), clause_spans)
        c_start, c_end = clause_spans[c_idx]
        if not _CRATE_CONTEXT_RE.search(text[c_start:c_end]):
            continue
        denom, ok = parse_numeric_token(cm.group(1))
        if not ok or denom <= 0.0:
            continue
        claimed_spans.append((cm.start(), cm.end()))
        candidates.append(
            _MeasCandidate(
                kind="scalar",
                span_start=cm.start(),
                span_end=cm.end(),
                num_start=cm.start(),
                fwd_anchor=cm.end(),
                value=1.0 / denom,
                value_high=None,
                is_interval=False,
                unit_raw="c",
                unit_family="c_rate",
                known_unit=True,
                consumed=True,
                num_valid=True,
                is_signed_explicit=False,
                is_noise=False,
                raw_text=text[cm.start() : cm.end()],
                clause_idx=c_idx,
            )
        )

    # 3b. Extract remaining scalar / scientific-notation measurements (single regex pass)
    raw_matches = list(_MEASUREMENT_RE.finditer(text))
    for idx, match in enumerate(raw_matches):
        num_start, num_end = match.start(1), match.end(1)
        if _in_spans(num_start, num_end, skip_spans) or _overlap_spans(num_start, match.end(), claimed_spans):
            continue

        raw_num = match.group(1)
        raw_unit_cased = match.group(2)
        raw_unit = raw_unit_cased.lower() if raw_unit_cased else None
        num, num_valid = parse_numeric_token(raw_num)
        after_num = lowered[match.end(1) : match.end(1) + 2]
        trailing_ch = lowered[match.end() : match.end() + 1]
        if (
            not num_valid
            or (len(after_num) == 2 and after_num[0] == "." and after_num[1].isdigit())
            or trailing_ch == "^"
        ):
            num_valid = False

        c_idx = _clause_index_for(num_start, clause_spans)
        c_start, c_end = clause_spans[c_idx]
        if not num_valid:
            family = "malformed"
            scaled = 0.0
            meas_end = match.end() if raw_unit else match.end(1)
            known_unit = False
            consumed = bool(raw_unit)
        else:
            wt_m = _WT_PERCENT_RE.match(text[match.end(1) :])
            if wt_m:
                family, factor, known_unit, consumed = ("percent", 1.0, True, True)
                raw_unit = "weight percent"
                meas_end = match.end(1) + wt_m.end()
            else:
                family, factor, known_unit, consumed = _classify_unit(
                    raw_unit, raw_unit_cased, text, match.end()
                )
                meas_end = match.end() if consumed else match.end(1)
                if family == "temp_c" and raw_unit == "c":
                    prev_raw_end = raw_matches[idx - 1].end() if idx > 0 else c_start
                    next_raw_start = raw_matches[idx + 1].start(1) if idx + 1 < len(raw_matches) else c_end
                    if _is_crate_context(
                        text,
                        num_start,
                        match.end(1),
                        match.start(2) if match.group(2) else None,
                        meas_end,
                        c_start,
                        c_end,
                        prev_raw_end,
                        next_raw_start,
                    ):
                        family, factor, known_unit, consumed = ("c_rate", 1.0, True, True)
            scaled = num * factor

        fwd_anchor = meas_end if (num_valid and known_unit and consumed) else match.end(1)
        has_explicit_unit = consumed and family != "unitless"
        is_noise = (
            raw_num.isdigit()
            and not has_explicit_unit
            and any(k in lowered[max(0, num_start - 16) : min(len(lowered), meas_end + 16)] for k in ("fold", "times", "trial", "step"))
        )
        candidates.append(
            _MeasCandidate(
                kind="scalar",
                span_start=num_start,
                span_end=meas_end,
                num_start=num_start,
                fwd_anchor=fwd_anchor,
                value=scaled,
                value_high=None,
                is_interval=False,
                unit_raw=(raw_unit or "") if consumed else "",
                unit_family=family,
                known_unit=known_unit,
                consumed=consumed,
                num_valid=num_valid,
                is_signed_explicit=raw_num.lstrip().startswith(("+", "-")),
                is_noise=is_noise,
                raw_text=text[num_start:meas_end],
                clause_idx=c_idx,
            )
        )

    candidates.sort(key=lambda c: c.span_start)

    # 4. Resolve local context in text order within each clause, preventing prepositional
    #    condition measurements ("at 1550 nm", "under 5 GPa") from stealing subject properties.
    results: list[MeasurementIR] = []
    idx = 0
    n_cands = len(candidates)
    while idx < n_cands:
        c_idx = candidates[idx].clause_idx
        end_idx = idx + 1
        while end_idx < n_cands and candidates[end_idx].clause_idx == c_idx:
            end_idx += 1
        clause_cands = candidates[idx:end_idx]
        c_start, c_end = clause_spans[c_idx]

        prev_end = c_start
        deferred_props: set[str] = set()
        deferred_quals: set[str] = set()
        deferred_counts: set[str] = set()
        prev_was_prep_cond = False

        for ci, cand in enumerate(clause_cands):
            if cand.is_noise:
                continue
            next_start = clause_cands[ci + 1].num_start if ci + 1 < len(clause_cands) else c_end
            (
                back_props,
                fwd_props,
                back_quals,
                fwd_quals,
                back_counts,
                fwd_counts,
                version_tag,
                back_slice,
            ) = _split_local_context(lowered, cand.num_start, cand.fwd_anchor, prev_end, next_start)
            prev_end = cand.span_end

            is_prep_cond = bool(
                _PREP_COND_AT_UNDER_RE.search(back_slice)
                and not _PRIMARY_COMPLEMENT_VERB_AT_RE.search(back_slice)
            )
            is_coord_prep = prev_was_prep_cond and back_slice.strip() in {"and", "or", "&"}
            has_later_primary = False
            if (is_prep_cond or is_coord_prep) and ci + 1 < len(clause_cands):
                for lj in range(ci + 1, len(clause_cands)):
                    lc = clause_cands[lj]
                    if lc.is_noise:
                        continue
                    lc_back = lowered[max(c_start, lc.num_start - 56) : lc.num_start]
                    if _PREP_COND_AT_UNDER_RE.search(lc_back) and not _PRIMARY_COMPLEMENT_VERB_AT_RE.search(lc_back):
                        continue
                    has_later_primary = True
                    break

            if (is_prep_cond or is_coord_prep) and len(clause_cands) >= 2 and has_later_primary:
                deferred_props.update(back_props)
                deferred_quals.update(back_quals)
                deferred_counts.update(back_counts)
                props = set(fwd_props)
                quals = set(fwd_quals)
                counts = set(fwd_counts)
                prev_was_prep_cond = True
            else:
                props = deferred_props | back_props | fwd_props
                quals = deferred_quals | back_quals | fwd_quals
                counts = deferred_counts | back_counts | fwd_counts
                deferred_props.clear()
                deferred_quals.clear()
                deferred_counts.clear()
                prev_was_prep_cond = False

            # Propagate clause-leading statistical qualifiers across paired comparative values
            # ("from 6.1 months to 9.4 months" / "9.4 months vs 6.1 months").
            if (
                not quals
                and results
                and results[-1].unit_family == cand.unit_family
                and results[-1].stat_qualifiers
                and cand.num_start - results[-1].span_end <= 10
            ):
                conj_between = lowered[results[-1].span_end : cand.num_start].strip()
                if conj_between in {"to", "vs", "versus", "and", "or", "-"}:
                    quals = set(results[-1].stat_qualifiers)

            has_explicit_unit = cand.consumed and cand.unit_family != "unitless"
            if cand.kind == "scalar" and cand.num_valid and not has_explicit_unit and not props and not quals and not counts and not version_tag:
                continue

            family = cand.unit_family
            val = cand.value
            val_high = cand.value_high
            if (
                cand.num_valid
                and family == "percent"
                and (props & RATIO_DIMENSIONLESS_PROPERTIES)
                and not (props - DIMENSIONLESS_PROPERTIES)
            ):
                family = "unitless"
                val = val * 0.01
                if val_high is not None:
                    val_high = val_high * 0.01

            if not cand.num_valid:
                unit_resolved = False
            elif family == "unitless":
                unit_resolved = bool((props & DIMENSIONLESS_PROPERTIES) or counts)
            else:
                unit_resolved = cand.known_unit

            precision_mod: str | None = None
            bound_mod: str | None = None
            if cand.kind in ("pm", "scalar"):
                precision_mod, bound_mod = _extract_precision_and_bound(back_slice[-56:])

            prop_tokens = frozenset(props | counts) if cand.kind == "scalar" else frozenset(props)
            results.append(
                MeasurementIR(
                    raw_text=cand.raw_text,
                    value=val,
                    value_high=val_high,
                    is_interval=cand.is_interval,
                    unit_raw=cand.unit_raw,
                    unit_family=family,
                    unit_resolved=unit_resolved,
                    is_signed_explicit=cand.is_signed_explicit,
                    property_tokens=prop_tokens,
                    stat_qualifiers=_normalize_stat_qualifiers(quals),
                    version_tag=version_tag,
                    precision_mod=precision_mod,
                    bound_mod=bound_mod,
                    clause_entities=clause_entities,
                    span_start=cand.span_start,
                    span_end=cand.span_end,
                )
            )

        idx = end_idx

    return tuple(results)


def parse_structured_quantity(quantity: Any) -> tuple[MeasurementIR, ...]:
    """Convert optional ``DraftClaim.quantity`` into ``MeasurementIR`` constraints."""
    if quantity is None:
        return ()
    if isinstance(quantity, (int, float)) and not isinstance(quantity, bool):
        if not math.isfinite(float(quantity)):
            return (
                MeasurementIR(
                    raw_text=str(quantity),
                    value=0.0,
                    unit_family="malformed",
                    unit_resolved=False,
                ),
            )
        return (
            MeasurementIR(
                raw_text=str(quantity),
                value=float(quantity),
                unit_family="unitless",
                unit_resolved=False,
            ),
        )
    if isinstance(quantity, str) and quantity.strip():
        parsed = extract_measurements(quantity)
        if parsed:
            return parsed
        val, ok = parse_numeric_token(quantity.strip())
        if ok:
            return (
                MeasurementIR(
                    raw_text=quantity.strip(),
                    value=val,
                    unit_family="unitless",
                    unit_resolved=False,
                ),
            )
        return (
            MeasurementIR(
                raw_text=quantity.strip(),
                value=0.0,
                unit_family="unknown:unparsed",
                unit_resolved=False,
            ),
        )
    if isinstance(quantity, Mapping):
        raw_val = quantity.get("value")
        raw_unit = quantity.get("unit")
        if raw_val is not None:
            combined = f"{raw_val} {raw_unit}".strip() if raw_unit else str(raw_val)
            return parse_structured_quantity(combined)
    return (
        MeasurementIR(
            raw_text=str(quantity),
            value=0.0,
            unit_family="unknown:structured",
            unit_resolved=False,
        ),
    )


def _qualifiers_compatible(cm: MeasurementIR, em: MeasurementIR, *, strict: bool) -> bool:
    if cm.version_tag and em.version_tag and cm.version_tag != em.version_tag:
        return False
    c_quals = _normalize_stat_qualifiers(cm.stat_qualifiers)
    e_quals = _normalize_stat_qualifiers(em.stat_qualifiers)
    if c_quals and e_quals and c_quals != e_quals:
        return False
    if strict and (c_quals != e_quals):
        return False
    if cm.property_tokens and em.property_tokens and not (cm.property_tokens & em.property_tokens):
        return False
    if strict and not cm.property_tokens and em.property_tokens:
        # Allow unit-only matches when evidence mentions a property name absent in claim phrasing,
        # provided statistical qualifiers still match.
        return c_quals == e_quals
    return True


def _entities_compatible(a: frozenset[str], b: frozenset[str]) -> bool:
    if not a and not b:
        return True
    a_alnum = {x for x in a if any(c.isdigit() for c in x)}
    b_alnum = {x for x in b if any(c.isdigit() for c in x)}
    # Empty entity set on one side must not act as a wildcard against a concrete alphanumeric target.
    if not a or not b:
        return not (a_alnum or b_alnum)
    if not any(_entity_tokens_compatible(x, y) for x in a for y in b):
        return False
    if a_alnum and b_alnum:
        a_covered = all(any(_entity_tokens_compatible(x, y) for y in b_alnum) for x in a_alnum)
        b_covered = all(any(_entity_tokens_compatible(x, y) for x in a_alnum) for y in b_alnum)
        if not a_covered and not b_covered:
            return False
    a_unmatched = any(not any(_entity_tokens_compatible(x, y) for y in b) for x in a)
    b_unmatched = any(not any(_entity_tokens_compatible(x, y) for x in a) for y in b)
    return not (a_unmatched and b_unmatched)


def _families_equivalent_or_affine(f1: str, f2: str) -> bool:
    return f1 == f2 or {f1, f2} == {"temp_c", "temp_k"}


def _to_affine_kelvin(val: float, family: str) -> float:
    return (val + 273.15) if family == "temp_c" else val


def measurements_conflict(
    cm: MeasurementIR,
    em: MeasurementIR,
    *,
    rel_tolerance: float = 1e-4,
) -> bool:
    """Return True when two compatible-scope measurements assert incompatible values."""
    if not cm.unit_resolved or not em.unit_resolved:
        return False
    if not _families_equivalent_or_affine(cm.unit_family, em.unit_family):
        return False
    if not _entities_compatible(cm.clause_entities, em.clause_entities):
        return False
    if not _qualifiers_compatible(cm, em, strict=False):
        return False
    if cm.property_tokens and em.property_tokens and not (cm.property_tokens & em.property_tokens):
        return False

    c_v = _to_affine_kelvin(cm.value, cm.unit_family) if cm.unit_family != em.unit_family else cm.value
    e_v = _to_affine_kelvin(em.value, em.unit_family) if cm.unit_family != em.unit_family else em.value
    c_hi = (
        _to_affine_kelvin(cm.value_high, cm.unit_family)
        if cm.unit_family != em.unit_family and cm.value_high is not None
        else cm.value_high
    )
    e_hi = (
        _to_affine_kelvin(em.value_high, em.unit_family)
        if cm.unit_family != em.unit_family and em.value_high is not None
        else em.value_high
    )

    # Bound violation: e.g. evidence says "below 0.001 ppm" vs claimed "0.05 ppm" (symmetric across claim/evidence bounds)
    if cm.bound_mod != em.bound_mod:
        tol_b = max(1e-9, rel_tolerance * max(abs(c_v), abs(e_v)))
        if cm.bound_mod is None and em.bound_mod == "upper_strict":
            return c_v >= (e_v - tol_b)
        if cm.bound_mod is None and em.bound_mod == "upper_inclusive":
            return c_v > (e_v + tol_b)
        if cm.bound_mod is None and em.bound_mod == "lower_strict":
            return c_v <= (e_v + tol_b)
        if cm.bound_mod is None and em.bound_mod == "lower_inclusive":
            return c_v < (e_v - tol_b)
        if em.bound_mod is None and cm.bound_mod == "upper_strict":
            return e_v >= (c_v - tol_b)
        if em.bound_mod is None and cm.bound_mod == "upper_inclusive":
            return e_v > (c_v + tol_b)
        if em.bound_mod is None and cm.bound_mod == "lower_strict":
            return e_v <= (c_v + tol_b)
        if em.bound_mod is None and cm.bound_mod == "lower_inclusive":
            return e_v < (c_v - tol_b)
        if cm.bound_mod == "lower_strict" and em.bound_mod in ("upper_strict", "upper_inclusive"):
            return c_v >= (e_v - tol_b)
        if cm.bound_mod == "lower_inclusive" and em.bound_mod == "upper_strict":
            return c_v >= (e_v - tol_b)
        if cm.bound_mod == "lower_inclusive" and em.bound_mod == "upper_inclusive":
            return c_v > (e_v + tol_b)
        if cm.bound_mod == "upper_strict" and em.bound_mod in ("lower_strict", "lower_inclusive"):
            return c_v <= (e_v + tol_b)
        if cm.bound_mod == "upper_inclusive" and em.bound_mod == "lower_strict":
            return c_v <= (e_v + tol_b)
        if cm.bound_mod == "upper_inclusive" and em.bound_mod == "lower_inclusive":
            return c_v < (e_v - tol_b)
        return False

    # Sign reversal on explicitly signed flux/delta metrics (e.g. +3.2 vs -1.8)
    if cm.is_signed_explicit and em.is_signed_explicit and ((cm.value > 0) != (em.value > 0)):
        return True

    if em.is_interval and e_hi is not None and not cm.is_interval:
        span_tol = max(1e-9, rel_tolerance * max(abs(c_v), abs(e_hi)))
        return c_v < (e_v - span_tol) or c_v > (e_hi + span_tol)

    if cm.is_interval and c_hi is not None and not em.is_interval:
        span_tol = max(1e-9, rel_tolerance * max(abs(e_v), abs(c_hi)))
        return e_v < (c_v - span_tol) or e_v > (c_hi + span_tol)

    if cm.is_interval and c_hi is not None and em.is_interval and e_hi is not None:
        return c_hi < e_v or e_hi < c_v

    tol = max(1e-9, rel_tolerance * max(abs(c_v), abs(e_v)))
    return abs(c_v - e_v) > tol


def measurements_match(
    cm: MeasurementIR,
    em: MeasurementIR,
    *,
    rel_tolerance: float = 1e-4,
) -> bool:
    """Return True only when two measurements are dimensionally and contextually equivalent."""
    if not cm.unit_resolved or not em.unit_resolved:
        return False
    if not _families_equivalent_or_affine(cm.unit_family, em.unit_family):
        return False
    if not _entities_compatible(cm.clause_entities, em.clause_entities):
        return False
    if cm.version_tag != em.version_tag and (cm.version_tag is not None or em.version_tag is not None):
        return False
    if _normalize_stat_qualifiers(cm.stat_qualifiers) != _normalize_stat_qualifiers(em.stat_qualifiers):
        return False
    if cm.precision_mod != em.precision_mod:
        return False
    if cm.property_tokens and em.property_tokens and not (cm.property_tokens & em.property_tokens):
        return False

    c_v = _to_affine_kelvin(cm.value, cm.unit_family) if cm.unit_family != em.unit_family else cm.value
    e_v = _to_affine_kelvin(em.value, em.unit_family) if cm.unit_family != em.unit_family else em.value

    if cm.bound_mod != em.bound_mod:
        if cm.bound_mod is None and em.bound_mod is not None:
            tol_b = max(1e-9, rel_tolerance * max(abs(c_v), abs(e_v)))
            if em.bound_mod == "lower_strict":
                return c_v > (e_v + tol_b)
            if em.bound_mod == "lower_inclusive":
                return c_v >= (e_v - tol_b)
            if em.bound_mod == "upper_strict":
                return c_v < (e_v - tol_b)
            if em.bound_mod == "upper_inclusive":
                return c_v <= (e_v + tol_b)
        return False

    if not cm.is_interval and em.is_interval and em.value_high is not None:
        e_hi = _to_affine_kelvin(em.value_high, em.unit_family) if cm.unit_family != em.unit_family else em.value_high
        span_tol = max(1e-9, rel_tolerance * max(abs(c_v), abs(e_hi)))
        return (e_v - span_tol) <= c_v <= (e_hi + span_tol)

    if cm.is_interval != em.is_interval:
        return False
    if cm.is_interval and em.is_interval:
        assert cm.value_high is not None and em.value_high is not None
        c_hi = _to_affine_kelvin(cm.value_high, cm.unit_family) if cm.unit_family != em.unit_family else cm.value_high
        e_hi = _to_affine_kelvin(em.value_high, em.unit_family) if cm.unit_family != em.unit_family else em.value_high
        t_lo = max(1e-9, rel_tolerance * max(abs(c_v), abs(e_v)))
        t_hi = max(1e-9, rel_tolerance * max(abs(c_hi), abs(e_hi)))
        return abs(c_v - e_v) <= t_lo and abs(c_hi - e_hi) <= t_hi

    tol = max(1e-9, rel_tolerance * max(abs(c_v), abs(e_v)))
    return abs(c_v - e_v) <= tol
