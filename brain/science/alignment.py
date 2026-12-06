"""Structured ClaimIR-to-EvidenceIR alignment and full-bundle contradiction engine.

Implements M2.4.11 Phase 4 verification logic cleanly separated from text parsing.
Operates exclusively on frozen IR records:
- Scans ALL retrieved evidence for relevant contradictions, numeric/interval conflicts,
  statistical-null refutations, retractions, and instrumental-artifact invalidations.
- Evaluates cited evidence clause-by-clause on subject/entity identity, normalized
  relations (active & passive), polarity, epistemic modality, quantifier scope,
  temporal/condition compatibility, and unit-normalized measurements.
- Fails closed on ambiguity or unresolved units without inflating cosine overlap.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from ..knowledge.index import vectorize_text
from .claims import ClaimKind, ClaimStatus
from .decompose import ANTONYM_PAIRS, _norm_lemma
from .ir import (
    AlignmentReport,
    ClaimIR,
    ClauseIR,
    EntityRef,
    EpistemicStatus,
    EvidenceIR,
    MeasurementIR,
    Polarity,
    QuantifierScope,
    RelationIR,
    TemporalEpoch,
)
from .measurements import (
    PROPERTY_KEYWORDS,
    STAT_QUALIFIERS,
    UNIT_CANONICAL,
    _entities_compatible,
    _families_equivalent_or_affine,
    _normalize_stat_qualifiers,
    measurements_conflict,
    measurements_match,
)

_ANTONYM_MAP: dict[str, frozenset[str]] = {}
for _a, _b in ANTONYM_PAIRS:
    _na = _norm_lemma(_a)
    _nb = _norm_lemma(_b)
    _ANTONYM_MAP[_na] = _ANTONYM_MAP.get(_na, frozenset()) | {_nb}
    _ANTONYM_MAP[_nb] = _ANTONYM_MAP.get(_nb, frozenset()) | {_na}

REGIME_SCOPES = frozenset({"in_vivo", "ex_vivo", "in_vitro", "clinical"})
_NEUTRAL_ATTR_OPS = frozenset({"ATTR:exhibit", "ATTR:reach", "ATTR:maintain", "ATTR:produce"})
_FULL_COHORT_RE = re.compile(
    r"\b(?:across\s+\d+\s+samples|all\s+(?:tested\s+|\d+\s+)?samples|every\s+sample)\b",
    re.IGNORECASE,
)
_WITHOUT_NP_RE = re.compile(
    r"\bwithout\s+([a-z0-9][a-z0-9\s-]{0,40})(?=[,;.\n]|$)",
    re.IGNORECASE,
)
_NON_WITHOUT_NEG_RE = re.compile(
    r"\b(?:no|not|never|none|neither|nor|absent|false|cannot|can't|dont|don't|doesnt|doesn't|"
    r"didnt|didn't|isnt|isn't|arent|aren't|wasnt|wasn't|werent|weren't|hasnt|hasn't|havent|"
    r"haven't|wont|won't|fails?\s+to|failed\s+to|failing\s+to|absence\s+of|lack\s+of|"
    r"zero\s+|sterile|devoid\s+of|free\s+of|unchanged|excluded)\b",
    re.IGNORECASE,
)
_WITHOUT_GENERIC_VERBS = frozenset(
    {
        "detecting",
        "observing",
        "finding",
        "seeing",
        "using",
        "requiring",
        "needing",
        "causing",
        "having",
        "showing",
        "getting",
        "making",
        "any",
    }
)
_COPULAR_STOP_TOKENS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "being",
        "by",
        "for",
        "from",
        "has",
        "have",
        "had",
        "in",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "these",
        "those",
        "to",
        "was",
        "were",
        "with",
        "over",
        "after",
        "before",
        "during",
        "prior",
        "near",
        "remain",
        "remains",
        "remained",
        "stay",
        "stays",
        "stayed",
        "exist",
        "exists",
        "existed",
        "persist",
        "persists",
        "persisted",
        "behave",
        "behaves",
        "behaved",
        "cleanly",
        "severely",
        "severe",
        "rapid",
        "completely",
    }
)
_ROLE_COPULAR_IGNORE = frozenset({"behave", "remain", "stay", "is", "are", "was", "were", "be", "been"})
_PATH_B_PRED_SPLIT_RE = re.compile(
    r"\b(?:"
    r"is|are|was|were|be|been|being|has|have|had|"
    r"remain|remains|remained|stay|stays|stayed|exist|exists|existed|persist|persists|persisted|"
    r"measure|measures|measured|average|averages|averaged|record|records|recorded|"
    r"reach|reaches|reached|achieve|achieves|achieved|attain|attains|attained|"
    r"exhibit|exhibits|exhibited|show|shows|showed|display|displays|displayed|"
    r"demonstrate|demonstrates|demonstrated|maintain|maintains|maintained|"
    r"preserve|preserves|preserved|sustain|sustains|sustained|retain|retains|retained|"
    r"improve|improves|improved|increase|increases|increased|decrease|decreases|decreased|"
    r"drop|drops|dropped|fall|falls|fell|decline|declines|declined|reduce|reduces|reduced|"
    r"exceed|exceeds|exceeded|surpass|surpasses|surpassed|operate|operates|operated|"
    r"shift|shifts|shifted|vary|varies|varied|drift|drifts|drifted|"
    r"stabilize|stabilizes|stabilized|equilibrate|equilibrates|equilibrated|"
    r"boil|boils|boiled|melt|melts|melted|peak|peaks|peaked"
    r")\b",
    re.IGNORECASE,
)
_WORD_TOK_RE = re.compile(r"[^\W_]+")
_PEAK_OP_TOKENS = frozenset({"peak", "peaks", "peaked", "optimal", "optimum"})
_COLLAPSE_OP_TOKENS = frozenset(
    {"collapse", "collapses", "collapsed", "vanish", "vanishes", "vanished", "fail", "fails", "failed", "drop", "drops", "dropped"}
)
_ASSAY_ENDPOINT_ESTIMATORS = frozenset({"ic50", "ec50", "ld50", "ed50"})
_SUMMARY_EXTREMUM_ESTIMATORS = frozenset(
    {"peak", "p95", "percentile", "outlier", "min", "minimum", "max", "maximum"}
)
_EXTREMUM_MIN = frozenset({"min", "minimum"})
_EXTREMUM_MAX = frozenset({"max", "maximum"})
_FORMER_LATTER_RE = re.compile(r"\bthe\s+(?:former|latter)\b", re.IGNORECASE)
_PRE_PHASE_RE = re.compile(r"\b(?:pre[-\s]?treatment|before\s+treatment|baseline)\b", re.IGNORECASE)
_POST_PHASE_RE = re.compile(r"\b(?:post[-\s]?treatment|after\s+treatment|follow[-\s]?up)\b", re.IGNORECASE)
_WHEN_COND_RE = re.compile(r"\bwhen\b", re.IGNORECASE)
_SPECTRAL_LENGTH_TOKENS = frozenset({"wavelength", "emission", "spectrum"})


def _lexical_overlap(text_a: str, text_b: str) -> float:
    vec_a = vectorize_text(text_a)
    vec_b = vectorize_text(text_b)
    if not vec_a or not vec_b:
        return 0.0
    dot = sum(w * vec_b[t] for t, w in vec_a.items() if t in vec_b)
    return round(min(1.0, max(0.0, dot)), 12)


def _entity_refs_compatible(a: EntityRef, b: EntityRef) -> bool:
    if a.canonical == b.canonical:
        return True
    a_base = a.base_id or a.canonical
    b_base = b.base_id or b.canonical
    if a_base != b_base:
        return False
    return not (a.prefix and b.prefix and a.prefix != b.prefix)


def _entities_aligned_strict(
    c_ents: Sequence[EntityRef],
    e_ents: Sequence[EntityRef],
) -> bool:
    if not c_ents or not e_ents:
        return True
    if not any(_entity_refs_compatible(ce, ee) for ce in c_ents for ee in e_ents):
        return False
    c_alnum = [ce for ce in c_ents if ce.is_alphanumeric]
    e_alnum = [ee for ee in e_ents if ee.is_alphanumeric]
    if c_alnum and e_alnum:
        return not any(not any(_entity_refs_compatible(ce, ee) for ee in e_alnum) for ce in c_alnum)
    c_unmatched = any(not any(_entity_refs_compatible(ce, ee) for ee in e_ents) for ce in c_ents)
    e_unmatched = any(not any(_entity_refs_compatible(ce, ee) for ce in c_ents) for ee in e_ents)
    return not (c_unmatched and e_unmatched)


def _norm_role_token(tok: str) -> str:
    low = tok.lower()
    if low.endswith("ically") and len(low) > 7:
        return low[:-4]
    return _norm_lemma(low)


def _canon_rel_op(op: str) -> str:
    if op in _NEUTRAL_ATTR_OPS:
        return "ATTR_STATE"
    if op.startswith("REL:"):
        stem = op[4:]
        if len(stem) > 3 and stem.endswith("e"):
            return f"REL:{stem[:-1]}"
    return op


def _clause_targets_compatible_subject(c_clause: ClauseIR, e_clause: ClauseIR) -> bool:
    if not _entities_aligned_strict(c_clause.entities, e_clause.entities):
        return False
    if c_clause.entities and e_clause.entities and any(
        _entity_refs_compatible(ce, ee) for ce in c_clause.entities for ee in e_clause.entities
    ):
        return True
    shared_props = (
        {t for m in c_clause.measurements for t in m.property_tokens}
        & {t for m in e_clause.measurements for t in m.property_tokens}
    )
    if shared_props:
        return True
    c_fams = {m.unit_family for m in c_clause.measurements if m.unit_resolved and m.unit_family != "unitless"}
    e_fams = {m.unit_family for m in e_clause.measurements if m.unit_resolved and m.unit_family != "unitless"}
    if not c_clause.entities and not e_clause.entities and len(c_fams) == 1 and c_fams == e_fams:
        c_p = {t for m in c_clause.measurements for t in m.property_tokens}
        e_p = {t for m in e_clause.measurements for t in m.property_tokens}
        spectral_ok = (
            c_fams == {"length_m"}
            and bool(c_clause.content_tokens & _SPECTRAL_LENGTH_TOKENS)
            and bool(e_clause.content_tokens & _SPECTRAL_LENGTH_TOKENS)
        )
        if not (c_p and e_p and not (c_p & e_p)) and (
            bool(c_clause.subject_tokens & e_clause.subject_tokens)
            or (bool(c_p) and c_p == e_p)
            or spectral_ok
        ):
            return True
    return len(c_clause.subject_tokens & e_clause.subject_tokens) >= 2 or (
        len(c_clause.subject_tokens & e_clause.subject_tokens) >= 1
        and _clause_antonym_conflict(c_clause, e_clause)
    )


def _role_tokens_and_entity_matches(
    c_toks: frozenset[str],
    c_ent_ids: frozenset[str],
    e_toks: frozenset[str],
    e_ent_ids: frozenset[str],
    c_clause_ents: Sequence[EntityRef],
    e_clause_ents: Sequence[EntityRef],
) -> tuple[set[str], set[str], int]:
    c_set = {_norm_role_token(t) for t in (c_toks | c_ent_ids)}
    e_set = {_norm_role_token(t) for t in (e_toks | e_ent_ids)}
    overlap = len(c_set & e_set)
    if c_ent_ids and e_ent_ids and c_clause_ents and e_clause_ents:
        c_refs = [ce for ce in c_clause_ents if ce.canonical in c_ent_ids]
        e_refs = [ee for ee in e_clause_ents if ee.canonical in e_ent_ids]
        if c_refs and e_refs:
            if any(_entity_refs_compatible(ce, ee) for ce in c_refs for ee in e_refs):
                overlap = max(overlap, 1)
            else:
                overlap = 0
    return (c_set, e_set, overlap)


def _relations_aligned(
    c_rels: Sequence[RelationIR],
    e_rels: Sequence[RelationIR],
    *,
    measurements_aligned: bool = False,
    c_ents: Sequence[EntityRef] = (),
    e_ents: Sequence[EntityRef] = (),
) -> tuple[bool, bool, str]:
    """Return ``(ok, is_reversed, reason)`` for clause relational compatibility."""
    if not c_rels and not e_rels:
        return (True, False, "")
    if not c_rels or not e_rels:
        return (
            False,
            False,
            "Directional relationship in claim or evidence is unverified by counterpart.",
        )

    for cr in c_rels:
        matched = False
        cr_op = _canon_rel_op(cr.op)
        for er in e_rels:
            er_op = _canon_rel_op(er.op)
            if cr_op != er_op:
                continue
            _c_l, _e_l, direct_l = _role_tokens_and_entity_matches(
                cr.agent_tokens, cr.agent_entities, er.agent_tokens, er.agent_entities, c_ents, e_ents
            )
            c_r, e_r, direct_r = _role_tokens_and_entity_matches(
                cr.patient_tokens, cr.patient_entities, er.patient_tokens, er.patient_entities, c_ents, e_ents
            )
            _, _, swap_l = _role_tokens_and_entity_matches(
                cr.agent_tokens, cr.agent_entities, er.patient_tokens, er.patient_entities, c_ents, e_ents
            )
            _, _, swap_r = _role_tokens_and_entity_matches(
                cr.patient_tokens, cr.patient_entities, er.agent_tokens, er.agent_entities, c_ents, e_ents
            )

            if (swap_l > direct_l and swap_r > direct_r) or (
                cr.op == "TRANSFER" and (swap_l + swap_r) > (direct_l + direct_r) and swap_l > 0 and swap_r > 0
            ):
                return (
                    False,
                    True,
                    f"Reversed relational or causal direction detected for {cr.op}.",
                )

            c_r_mod = c_r - _ROLE_COPULAR_IGNORE
            e_r_mod = e_r - _ROLE_COPULAR_IGNORE
            # Guard against mismatched modifier nouns on same generic object noun ("chloride ions" vs "sodium ions")
            if (
                (c_r_mod - e_r_mod)
                and (e_r_mod - c_r_mod)
                and len(c_r_mod & e_r_mod) <= 1
                and not (
                    measurements_aligned
                    and cr.patient_tokens
                    and er.patient_tokens
                    and all(t.isdigit() for t in cr.patient_tokens)
                    and all(t.isdigit() for t in er.patient_tokens)
                    and not cr.patient_entities
                    and not er.patient_entities
                )
            ):
                continue

            if (
                direct_r == 0
                and direct_l > 0
                and measurements_aligned
                and cr.patient_tokens
                and er.patient_tokens
                and all(t.isdigit() for t in cr.patient_tokens)
                and all(t.isdigit() for t in er.patient_tokens)
                and not cr.patient_entities
                and not er.patient_entities
            ):
                direct_r = 1

            if direct_l > 0 and direct_r > 0 and (direct_l + direct_r) >= (swap_l + swap_r):
                matched = True
                break
        if not matched:
            return (
                False,
                False,
                f"Relational arguments for {cr.op} do not align with cited evidence.",
            )
    return (True, False, "")


def _env_conditions_compatible(
    c_clause: ClauseIR,
    e_clause: ClauseIR,
    *,
    rel_tolerance: float,
) -> tuple[bool, bool, str]:
    """Return ``(ok, direct_conflict, reason)`` for environmental condition values."""
    c_env = c_clause.condition.env_conditions
    e_env = e_clause.condition.env_conditions
    for ce in c_env:
        same_fam_ee = [
            ee for ee in e_env if _families_equivalent_or_affine(ce.unit_family, ee.unit_family)
        ]
        if same_fam_ee and not any(
            measurements_match(ce, ee, rel_tolerance=rel_tolerance) for ee in same_fam_ee
        ):
            for ee in same_fam_ee:
                if measurements_conflict(ce, ee, rel_tolerance=rel_tolerance):
                    return (
                        False,
                        False,
                        f"Experimental condition mismatch ({ce.raw_text} vs {ee.raw_text}).",
                    )

    c_sc = c_clause.condition.domain_scopes
    e_sc = e_clause.condition.domain_scopes
    if c_sc != e_sc:
        c_reg = c_sc & REGIME_SCOPES
        e_reg = e_sc & REGIME_SCOPES
        if c_reg != e_reg:
            return (False, False, "Experimental regime scope mismatch between claim and cited evidence.")
        c_taxa = {s for s in c_sc if s.startswith("taxon:")}
        e_taxa = {s for s in e_sc if s.startswith("taxon:")}
        if c_taxa and e_taxa and c_taxa != e_taxa:
            return (False, False, "Taxon or species scope mismatch between claim and evidence.")
        if (c_taxa and not e_taxa) or (e_taxa and not c_taxa):
            return (False, False, "Taxon or species scope is mismatched between claim and evidence.")
        c_geno = {s for s in c_sc if s.startswith("genotype:")}
        e_geno = {s for s in e_sc if s.startswith("genotype:")}
        if c_geno and e_geno and c_geno != e_geno:
            return (False, False, "Genotype scope mismatch between claim and evidence.")
        if (c_geno and not e_geno) or (e_geno and not c_geno):
            return (False, False, "Genotype scope is mismatched between claim and evidence.")
        c_coh = {s for s in c_sc if s.startswith("cohort:")}
        e_coh = {s for s in e_sc if s.startswith("cohort:")}
        if c_coh and e_coh and c_coh != e_coh:
            return (False, False, "Clinical cohort or subgroup scope mismatch between claim and evidence.")
        if (c_coh and not e_coh) or (e_coh and not c_coh):
            return (False, False, "Clinical cohort or subgroup scope is mismatched between claim and evidence.")
        if "bounded_subset" in e_sc and "bounded_subset" not in c_sc:
            return (False, False, "Evidence scope is restricted relative to general claim.")
        if "ambient_pressure" in c_sc and e_env and any(em.unit_family == "press_pa" for em in e_env):
            return (False, True, "Claim asserts ambient pressure whereas evidence requires elevated compression.")

    # Restrictive location ("only at 180 GPa") cannot validate unrestricted claim
    if e_clause.condition.is_restrictive and not c_clause.condition.is_restrictive and e_env and not c_env:
        return (False, False, "Evidence imposes restrictive experimental conditions absent from claim.")

    return (True, False, "")


def _conditions_compatible(c_clause: ClauseIR, e_clause: ClauseIR) -> tuple[bool, str]:
    c_c = c_clause.condition
    e_c = e_clause.condition
    if e_c.is_conditional and not c_c.is_conditional:
        return (False, "Conditional evidence cannot support an unconditional claim.")
    if c_c.is_conditional and not e_c.is_conditional:
        return (False, "Unconditional evidence does not state the claim's conditional premise.")
    if c_c.is_conditional and e_c.is_conditional:
        if not c_c.premise_tokens or not e_c.premise_tokens or not (c_c.premise_tokens & e_c.premise_tokens):
            return (False, "Conditional premises differ between claim and cited evidence.")
        if (c_c.premise_tokens - e_c.premise_tokens) and (e_c.premise_tokens - c_c.premise_tokens):
            return (False, "Conditional premises introduce conflicting condition terms.")
        if c_c.premise_negated != e_c.premise_negated:
            return (False, "Conditional premise polarity differs between claim and evidence.")
    return (True, "")


def _temporal_compatible(c_clause: ClauseIR, e_clause: ClauseIR) -> tuple[bool, str]:
    c_t = c_clause.temporal
    e_t = e_clause.temporal
    if (
        c_t.epoch is not TemporalEpoch.UNSPECIFIED
        and e_t.epoch is not TemporalEpoch.UNSPECIFIED
        and c_t.epoch is not e_t.epoch
    ):
        return (False, "Temporal epoch conflicts between claim and evidence.")
    if e_t.epoch is TemporalEpoch.PROJECTED_FUTURE and c_t.epoch is not TemporalEpoch.PROJECTED_FUTURE:
        return (False, "Future projection cannot validate historical or current factual claim.")
    if c_t.years and e_t.years and not (c_t.years & e_t.years):
        return (False, "Observation years differ between claim and cited evidence.")
    if (
        c_t.epoch is TemporalEpoch.CURRENT
        and (e_t.epoch is TemporalEpoch.HISTORICAL or bool(e_t.years))
        and not (c_t.years & e_t.years)
    ):
        return (False, "Historical or dated evidence cannot establish current conditions unverified.")
    return (True, "")


def _clause_antonym_conflict(c_clause: ClauseIR, e_clause: ClauseIR) -> bool:
    e_norm = frozenset(_norm_lemma(t) for t in e_clause.content_tokens) | e_clause.antonym_tags
    for tok in c_clause.content_tokens:
        ntok = _norm_lemma(tok)
        opposites = _ANTONYM_MAP.get(ntok) or _ANTONYM_MAP.get(tok.lower())
        if opposites and (opposites & e_norm):
            return True
    for tag in c_clause.antonym_tags:
        opposites = _ANTONYM_MAP.get(tag)
        if opposites and (opposites & e_norm):
            return True
    return False


def _estimators_mutually_incompatible(
    c_quals: frozenset[str],
    e_quals: frozenset[str],
) -> bool:
    if not c_quals or not e_quals or c_quals == e_quals:
        return False
    if ("mean" in c_quals and "median" in e_quals) or ("median" in c_quals and "mean" in e_quals):
        return True
    if ("mean" in c_quals and bool(e_quals & _SUMMARY_EXTREMUM_ESTIMATORS)) or (
        "mean" in e_quals and bool(c_quals & _SUMMARY_EXTREMUM_ESTIMATORS)
    ):
        return True
    if ("median" in c_quals and bool(e_quals & _SUMMARY_EXTREMUM_ESTIMATORS)) or (
        "median" in e_quals and bool(c_quals & _SUMMARY_EXTREMUM_ESTIMATORS)
    ):
        return True
    c_assay = c_quals & _ASSAY_ENDPOINT_ESTIMATORS
    e_assay = e_quals & _ASSAY_ENDPOINT_ESTIMATORS
    return bool(c_assay and e_assay and c_assay != e_assay)


def _without_np_matches(neg_cl: ClauseIR, aff_cl: ClauseIR) -> bool:
    aff_norm = {_norm_lemma(t) for t in aff_cl.content_tokens}
    for m in _WITHOUT_NP_RE.finditer(neg_cl.text):
        np_toks = [
            _norm_lemma(w)
            for w in _WORD_TOK_RE.findall(m.group(1).lower())
            if w not in _WITHOUT_GENERIC_VERBS and w not in _COPULAR_STOP_TOKENS
        ]
        if any(t in aff_norm for t in np_toks):
            return True
    return False


def _is_reversed_contradiction_eligible(c_clause: ClauseIR, e_clause: ClauseIR) -> bool:
    c_low = c_clause.text.lower()
    e_low = e_clause.text.lower()
    return any(
        r.op == "PRECEDES"
        or "converted" in c_low
        or "converted" in e_low
        or "arrived" in c_low
        or "precipitated" in c_low
        or _canon_rel_op(r.op) in {"REL:phosphorylat", "REL:dephosphorylat"}
        for r in c_clause.relations
    )


def _has_peak_predicate(clause: ClauseIR) -> bool:
    return any(r.op == "PROCESS:peak" for r in clause.relations) or bool(clause.content_tokens & _PEAK_OP_TOKENS)


def _has_collapse_predicate(clause: ClauseIR) -> bool:
    return any(r.op in {"PROCESS:collapse", "PROCESS:fail"} for r in clause.relations) or bool(
        clause.content_tokens & _COLLAPSE_OP_TOKENS
    )


def _bound_estimator_conflict_consistent(
    cm: MeasurementIR,
    em: MeasurementIR,
    c_quals: frozenset[str],
    e_quals: frozenset[str],
) -> bool:
    """Return True when a strict inequality bound on a quantile is strictly consistent with a central summary."""
    upper_quals = frozenset({"peak", "p95", "percentile", "max", "maximum"})
    central_quals = frozenset({"mean", "median"})
    lower_quals = frozenset({"min", "minimum"})
    if (
        cm.bound_mod in ("upper_strict", "upper_inclusive")
        and em.bound_mod is None
        and (c_quals & upper_quals)
        and (e_quals & central_quals)
    ):
        return em.value < cm.value
    if (
        em.bound_mod in ("upper_strict", "upper_inclusive")
        and cm.bound_mod is None
        and (e_quals & upper_quals)
        and (c_quals & central_quals)
    ):
        return cm.value < em.value
    if (
        cm.bound_mod in ("lower_strict", "lower_inclusive")
        and em.bound_mod is None
        and (c_quals & lower_quals)
        and (e_quals & central_quals)
    ):
        return em.value > cm.value
    if (
        em.bound_mod in ("lower_strict", "lower_inclusive")
        and cm.bound_mod is None
        and (e_quals & lower_quals)
        and (c_quals & central_quals)
    ):
        return cm.value > em.value
    return False


def _detect_clause_contradiction(
    c_clause: ClauseIR,
    e_clause: ClauseIR,
    *,
    claim_structured_meas: tuple[MeasurementIR, ...],
    rel_tolerance: float,
) -> tuple[bool, str]:
    """Detect genuine contradiction on compatible-subject propositions."""
    if not _clause_targets_compatible_subject(c_clause, e_clause):
        return (False, "")

    # Retraction / invalidation / instrumental-artifact targeting this subject
    if e_clause.is_retracted_or_artifact and not c_clause.is_retracted_or_artifact:
        return (True, "Evidence marks finding as retracted, superseded, or instrumental artifact.")

    # Do not contradict across disjoint clinical cohorts, taxa, genotypes, or experimental regimes
    c_sc = c_clause.condition.domain_scopes
    e_sc = e_clause.condition.domain_scopes
    if c_sc != e_sc:
        c_coh = {s for s in c_sc if s.startswith("cohort:")}
        e_coh = {s for s in e_sc if s.startswith("cohort:")}
        if c_coh and e_coh and c_coh != e_coh:
            return (False, "")
        c_taxa = {s for s in c_sc if s.startswith("taxon:")}
        e_taxa = {s for s in e_sc if s.startswith("taxon:")}
        if c_taxa and e_taxa and c_taxa != e_taxa:
            return (False, "")
        c_geno = {s for s in c_sc if s.startswith("genotype:")}
        e_geno = {s for s in e_sc if s.startswith("genotype:")}
        if c_geno and e_geno and c_geno != e_geno:
            return (False, "")
        c_reg = c_sc & REGIME_SCOPES
        e_reg = e_sc & REGIME_SCOPES
        if c_reg and e_reg and c_reg != e_reg:
            return (False, "")

    c_props_all = c_clause.content_tokens & PROPERTY_KEYWORDS
    e_props_all = e_clause.content_tokens & PROPERTY_KEYWORDS
    if c_props_all and e_props_all and not (c_props_all & e_props_all):
        return (False, "")

    # Skip stressor-induced collapse contradiction when the stressor agent (e.g. "water vapor")
    # is absent from an unperturbed baseline claim (H15-HED-11b vs H15-HED-11a).
    if any(r.op == "PROCESS:collapse" for r in e_clause.relations):
        c_norm_all = {_norm_lemma(t) for t in c_clause.content_tokens}
        stressor_toks = {
            _norm_lemma(t)
            for r in e_clause.relations
            if r.op == "PROCESS:collapse"
            for t in r.agent_tokens
        }
        has_humidity_cue = bool(c_norm_all & {"humid", "humidity", "moisture", "wet"}) and bool(
            stressor_toks & {"water", "vapor", "humid", "moisture"}
        )
        if stressor_toks and not (stressor_toks & c_norm_all) and not has_humidity_cue:
            return (False, "")

    c_meas_all = tuple(c_clause.measurements) + (
        claim_structured_meas if c_clause.clause_index == 0 else ()
    )
    skip_cond_meas_conflict = (
        c_clause.condition.is_conditional
        and (e_clause.condition.is_conditional or bool(_WHEN_COND_RE.search(e_clause.text)))
        and not _conditions_compatible(c_clause, e_clause)[0]
    )
    skip_phase_meas_conflict = (
        (bool(_PRE_PHASE_RE.search(c_clause.text)) and bool(_POST_PHASE_RE.search(e_clause.text)))
        or (bool(_POST_PHASE_RE.search(c_clause.text)) and bool(_PRE_PHASE_RE.search(e_clause.text)))
    )
    if not skip_cond_meas_conflict and not skip_phase_meas_conflict:
        for cm in c_meas_all:
            # If the evidence already contains a measurement matching cm (e.g. "from 6.1 to 9.4" vs "9.4 vs 6.1"),
            # do not treat other measurements inside that multi-value bundle clause as contradicting cm.
            if e_clause.measurements and any(
                measurements_match(cm, em_ok, rel_tolerance=rel_tolerance)
                for em_ok in e_clause.measurements
            ):
                continue
            for em in e_clause.measurements:
                if (
                    cm.unit_resolved
                    and em.unit_resolved
                    and _families_equivalent_or_affine(cm.unit_family, em.unit_family)
                    and not (cm.property_tokens and em.property_tokens and not (cm.property_tokens & em.property_tokens))
                    and _entities_compatible(cm.clause_entities, em.clause_entities)
                ):
                    c_quals = _normalize_stat_qualifiers(cm.stat_qualifiers)
                    e_quals = _normalize_stat_qualifiers(em.stat_qualifiers)
                    if _estimators_mutually_incompatible(c_quals, e_quals):
                        if _bound_estimator_conflict_consistent(cm, em, c_quals, e_quals):
                            continue
                        return (True, f"Statistical estimator conflict ({cm.raw_text} vs {em.raw_text}).")
                if measurements_conflict(cm, em, rel_tolerance=rel_tolerance):
                    return (True, f"Numeric or unit conflict ({cm.raw_text} vs {em.raw_text}).")

    # Conflated statistical estimator ("Peak X averaged 120" vs "Mean X averaged 95 while peak reached 120")
    if (
        len(c_meas_all) == 1
        and ("averaged" in c_clause.content_tokens or "mean" in c_clause.content_tokens)
        and "peak" in c_clause.content_tokens
    ):
        for em in e_clause.measurements:
            if (
                em.unit_family == c_meas_all[0].unit_family
                and "mean" in em.stat_qualifiers
                and abs(em.value - c_meas_all[0].value) > max(1e-9, rel_tolerance * max(abs(em.value), abs(c_meas_all[0].value)))
            ):
                return (True, f"Statistical estimator conflict ({c_meas_all[0].raw_text} vs mean {em.raw_text}).")

    # Skip semantic/polarity/antonym/relation/quantifier contradictions on unresolved ambiguous referents (H15-ENT-12a)
    if e_clause.has_ambiguous_referent or c_clause.has_ambiguous_referent:
        return (False, "")

    # Direct relational direction contradiction (Section 3.4 policy: PRECEDES, conversion/motion, phosphorylat/dephosphorylat)
    _rel_ok, rel_rev, rel_reason = _relations_aligned(
        c_clause.relations,
        e_clause.relations,
        c_ents=c_clause.entities,
        e_ents=e_clause.entities,
    )
    if rel_rev and _is_reversed_contradiction_eligible(c_clause, e_clause):
        return (True, rel_reason)

    # Peak/optimal experimental condition conflicts (H15-CON-11a)
    shared_non_stop = c_clause.subject_tokens & e_clause.subject_tokens
    c_env = c_clause.condition.env_conditions
    e_env = e_clause.condition.env_conditions
    if len(shared_non_stop) >= 1 and c_env and e_env:
        if (
            _has_peak_predicate(c_clause)
            and _has_peak_predicate(e_clause)
            and len(c_env) == 1
            and len(e_env) == 1
            and measurements_conflict(c_env[0], e_env[0], rel_tolerance=rel_tolerance)
        ):
            return (True, f"Opposing peak/optimal condition conflict ({c_env[0].raw_text} vs {e_env[0].raw_text}).")
        if (
            (_has_peak_predicate(c_clause) and _has_collapse_predicate(e_clause))
            or (_has_collapse_predicate(c_clause) and _has_peak_predicate(e_clause))
        ) and any(measurements_match(ce, ee, rel_tolerance=rel_tolerance) for ce in c_env for ee in e_env):
            return (True, "Opposing peak vs collapse outcome at matching experimental condition.")

    # Environmental scope direct negation ("ambient pressure" vs elevated GPa only)
    _, env_contra, env_reason = _env_conditions_compatible(
        c_clause, e_clause, rel_tolerance=rel_tolerance
    )
    if env_contra:
        return (True, env_reason)

    if len(shared_non_stop) >= 1 and _clause_antonym_conflict(c_clause, e_clause):
        return (True, "Opposing scientific outcomes or antonyms detected across compatible subjects.")

    if len(shared_non_stop) >= 2:
        if e_clause.has_stat_null_result and c_clause.polarity is Polarity.AFFIRMATIVE and not c_clause.has_stat_null_result:
            return (True, "Evidence reports non-significant or null statistical result.")

        if (
            c_clause.quantifier is QuantifierScope.UNIVERSAL
            and e_clause.quantifier is QuantifierScope.EXISTENTIAL_PARTIAL
        ):
            return (True, "Universal claim contradicted by partial or restricted-subset evidence.")

        if (
            c_clause.quantifier is QuantifierScope.EXCLUSIVE_RESTRICTIVE
            and (
                e_clause.quantifier is QuantifierScope.EXISTENTIAL_PARTIAL
                or e_clause.is_inclusive_multi_target
                or "as well as" in e_clause.text.lower()
            )
        ):
            return (True, "Exclusive scope claim contradicted by broader distribution evidence.")

        if (
            c_clause.negated_conjuncts
            and (c_clause.negated_conjuncts & e_clause.content_tokens)
            and e_clause.polarity is Polarity.AFFIRMATIVE
            and len(c_clause.predicate_tokens & e_clause.predicate_tokens) >= 2
        ):
            return (True, "Correlative negation ('neither...nor') contradicted by positive evidence.")

        # Targeted polarity negation conflict (including targeted "without <np>")
        e_pred_shared = bool(shared_non_stop & (c_clause.predicate_tokens | e_clause.predicate_tokens))
        if (
            e_pred_shared
            and c_clause.polarity is not Polarity.INDETERMINATE
            and e_clause.polarity is not Polarity.INDETERMINATE
            and c_clause.polarity is not e_clause.polarity
            and not e_clause.is_procedural_rejection
            and not c_clause.is_procedural_rejection
            and e_clause.epistemic is not EpistemicStatus.PROTOCOL_PLANNED
        ):
            e_has_without = "without " in e_clause.text.lower()
            c_has_without = "without " in c_clause.text.lower()
            if e_clause.polarity is Polarity.NEGATED and e_has_without:
                if _without_np_matches(e_clause, c_clause) or bool(_NON_WITHOUT_NEG_RE.search(e_clause.text)):
                    return (True, "Explicit polarity negation conflict against evidence.")
            elif c_clause.polarity is Polarity.NEGATED and c_has_without:
                if _without_np_matches(c_clause, e_clause) or bool(_NON_WITHOUT_NEG_RE.search(c_clause.text)):
                    return (True, "Explicit polarity negation conflict against evidence.")
            else:
                return (True, "Explicit polarity negation conflict against evidence.")

    return (False, "")


def find_ir_pair_conflicts(
    evidences: Sequence[EvidenceIR],
    *,
    rel_tolerance: float = 1e-4,
) -> tuple[tuple[str, str], ...]:
    """Identify pairs of distinct ``EvidenceIR`` items that conflict with one another."""
    conflicts: list[tuple[str, str]] = []
    for idx, ev_a in enumerate(evidences):
        for ev_b in evidences[idx + 1 :]:
            if ev_a.evidence_id == ev_b.evidence_id:
                continue
            found = False
            for ca in ev_a.clauses:
                for cb in ev_b.clauses:
                    if not _clause_targets_compatible_subject(ca, cb):
                        continue
                    ca_sc = ca.condition.domain_scopes
                    cb_sc = cb.condition.domain_scopes
                    if ca_sc != cb_sc:
                        ca_coh = {s for s in ca_sc if s.startswith("cohort:")}
                        cb_coh = {s for s in cb_sc if s.startswith("cohort:")}
                        if ca_coh and cb_coh and ca_coh != cb_coh:
                            continue
                        ca_taxa = {s for s in ca_sc if s.startswith("taxon:")}
                        cb_taxa = {s for s in cb_sc if s.startswith("taxon:")}
                        if ca_taxa and cb_taxa and ca_taxa != cb_taxa:
                            continue
                        ca_geno = {s for s in ca_sc if s.startswith("genotype:")}
                        cb_geno = {s for s in cb_sc if s.startswith("genotype:")}
                        if ca_geno and cb_geno and ca_geno != cb_geno:
                            continue
                        ca_reg = ca_sc & REGIME_SCOPES
                        cb_reg = cb_sc & REGIME_SCOPES
                        if ca_reg and cb_reg and ca_reg != cb_reg:
                            continue
                    for ma in ca.measurements:
                        for mb in cb.measurements:
                            if measurements_conflict(ma, mb, rel_tolerance=rel_tolerance):
                                found = True
                                break
                        if found:
                            break
                    ca_alnum = {e.canonical for e in ca.entities if e.is_alphanumeric}
                    cb_alnum = {e.canonical for e in cb.entities if e.is_alphanumeric}
                    if not found and bool(ca_alnum) == bool(cb_alnum):
                        shared = ca.subject_tokens & cb.subject_tokens
                        if len(shared) >= 2 and (
                            _clause_antonym_conflict(ca, cb)
                            or cb.is_retracted_or_artifact
                            or ca.is_retracted_or_artifact
                            or (
                                ca.polarity is not Polarity.INDETERMINATE
                                and cb.polarity is not Polarity.INDETERMINATE
                                and ca.polarity is not cb.polarity
                                and not ca.is_procedural_rejection
                                and not cb.is_procedural_rejection
                            )
                        ):
                            found = True
                    if found:
                        break
                if found:
                    break
            if found:
                conflicts.append((ev_a.evidence_id, ev_b.evidence_id))
    return tuple(conflicts)


def _retraction_applies_to_claim(c_cl: ClauseIR, e_cl: ClauseIR) -> bool:
    if not e_cl.is_retracted_or_artifact or not c_cl.entities or not e_cl.entities:
        return False
    if not any(_entity_refs_compatible(ce, ee) for ce in c_cl.entities for ee in e_cl.entities):
        return False
    c_alnum = [ce for ce in c_cl.entities if ce.is_alphanumeric]
    e_alnum = [ee for ee in e_cl.entities if ee.is_alphanumeric]
    if e_alnum and not all(any(_entity_refs_compatible(ce, ee) for ce in c_alnum) for ee in e_alnum):
        return False
    c_pred_norm = {_norm_lemma(t) for t in c_cl.predicate_tokens}
    e_pred_norm = {_norm_lemma(t) for t in e_cl.predicate_tokens}
    if c_pred_norm & e_pred_norm:
        return True
    return bool(e_alnum)


def _path_b_subject_head_aligned(c_cl: ClauseIR, e_cl: ClauseIR) -> bool:
    """Require pre-predicate subject/material head-noun alignment when Path B lacks paired EntityRefs/RelationIRs."""
    if (c_cl.entities and e_cl.entities) or (c_cl.relations and e_cl.relations):
        return True
    e_norm = {_norm_lemma(t) for t in e_cl.content_tokens}
    pred_m = _PATH_B_PRED_SPLIT_RE.search(c_cl.text)
    if pred_m is not None:
        pre_span = c_cl.text[: pred_m.start()]
    elif c_cl.measurements:
        pre_span = c_cl.text[: c_cl.measurements[0].span_start]
    else:
        pre_span = c_cl.text
    pre_toks = {
        _norm_lemma(t)
        for t in _WORD_TOK_RE.findall(pre_span.lower())
        if t not in _COPULAR_STOP_TOKENS
        and t not in STAT_QUALIFIERS
        and t not in UNIT_CANONICAL
        and not t.isdigit()
    }
    if pre_toks and not pre_toks.issubset(e_norm):
        return False
    if not pre_toks or pre_toks.issubset(PROPERTY_KEYWORDS):
        c_mat = {
            _norm_lemma(t)
            for t in c_cl.subject_tokens
            if t not in _COPULAR_STOP_TOKENS
            and t not in PROPERTY_KEYWORDS
            and t not in STAT_QUALIFIERS
            and t not in UNIT_CANONICAL
            and not _PATH_B_PRED_SPLIT_RE.fullmatch(t)
            and not t.isdigit()
        }
        if c_mat and not c_mat.issubset(e_norm):
            return False
    return bool(pre_toks or (c_cl.subject_tokens & e_cl.subject_tokens))


def _path_b_verbs_compatible(
    c_cl: ClauseIR,
    e_cl: ClauseIR,
    c_meas_all: Sequence[MeasurementIR],
    matched_meas_count: int,
) -> bool:
    c_rels = c_cl.relations
    e_rels = e_cl.relations
    if c_rels and e_rels:
        rel_ok, _, _ = _relations_aligned(
            c_rels,
            e_rels,
            measurements_aligned=(matched_meas_count == len(c_meas_all)),
            c_ents=c_cl.entities,
            e_ents=e_cl.entities,
        )
        if rel_ok:
            return True
        # Allow neutral ATTR_STATE <-> PROCESS:<lemma> when process stem matches claim content ("melting point" <-> "melts")
        if len(c_rels) == 1 and len(e_rels) == 1:
            cr, er = c_rels[0], e_rels[0]
            c_norm = {_norm_lemma(t) for t in c_cl.content_tokens}
            e_norm = {_norm_lemma(t) for t in e_cl.content_tokens}
            if cr.op in _NEUTRAL_ATTR_OPS and er.op.startswith("PROCESS:"):
                proc = er.op.split(":", 1)[1]
                _, _, ag_overlap = _role_tokens_and_entity_matches(
                    cr.agent_tokens, cr.agent_entities, er.agent_tokens, er.agent_entities, c_cl.entities, e_cl.entities
                )
                return ag_overlap > 0 and proc in c_norm
            if er.op in _NEUTRAL_ATTR_OPS and cr.op.startswith("PROCESS:"):
                proc = cr.op.split(":", 1)[1]
                _, _, ag_overlap = _role_tokens_and_entity_matches(
                    cr.agent_tokens, cr.agent_entities, er.agent_tokens, er.agent_entities, c_cl.entities, e_cl.entities
                )
                return ag_overlap > 0 and proc in e_norm
        return False

    if not c_rels and not e_rels:
        return True

    if not c_rels and e_rels:
        for er in e_rels:
            if er.op in _NEUTRAL_ATTR_OPS or er.op in {
                "PROCESS:melt",
                "PROCESS:boil",
                "PROCESS:peak",
                "PROCESS:equilibrate",
            }:
                continue
            if er.op.startswith("REL:") and (
                bool({t for m in c_meas_all for t in m.property_tokens} & {t for m in e_cl.measurements for t in m.property_tokens})
                or (len(c_cl.subject_tokens & e_cl.subject_tokens) >= 2)
            ):
                continue
            return False
        return True

    # c_rels non-empty and e_rels empty
    for cr in c_rels:
        if cr.op in _NEUTRAL_ATTR_OPS:
            continue
        if (
            cr.op in {"ATTR:increase", "ATTR:decrease"}
            and e_cl.is_copular_state
            and len(c_meas_all) >= 2
            and matched_meas_count == len(c_meas_all)
        ):
            ordered = sorted(c_meas_all, key=lambda m: m.span_start)
            if cr.op == "ATTR:increase" and ordered[0].value <= ordered[-1].value:
                continue
            if cr.op == "ATTR:decrease" and ordered[0].value >= ordered[-1].value:
                continue
        return False
    return True


def _path_c_aligned(c_cl: ClauseIR, e_cl: ClauseIR) -> bool:
    if c_cl.has_unmodeled_predicate or e_cl.has_unmodeled_predicate:
        return False
    if c_cl.is_copular_state and not c_cl.relations:
        if e_cl.relations and not all(er.op in {"ATTR:exhibit", "ATTR:maintain"} for er in e_cl.relations):
            return False
        if not e_cl.relations and not e_cl.is_copular_state:
            return False
    elif c_cl.relations and all(r.op.startswith("PROCESS:") for r in c_cl.relations):
        rel_ok, _, _ = _relations_aligned(
            c_cl.relations,
            e_cl.relations,
            c_ents=c_cl.entities,
            e_ents=e_cl.entities,
        )
        if not rel_ok:
            return False
    else:
        return False

    c_required = {
        _norm_lemma(t)
        for t in c_cl.content_tokens
        if t not in _COPULAR_STOP_TOKENS and not t.isdigit()
    }
    if not c_required:
        return False
    e_norm = {_norm_lemma(t) for t in e_cl.content_tokens}
    if "activity" in e_norm:
        e_norm = e_norm | {"active"}
    return c_required.issubset(e_norm)


def align_claim_to_evidence(
    claim: ClaimIR,
    evidence_by_id: dict[str, EvidenceIR],
    *,
    support_threshold: float = 0.45,
    partial_threshold: float = 0.15,
    rel_tolerance: float = 1e-4,
) -> AlignmentReport:
    """Align ``ClaimIR`` against retrieved ``EvidenceIR`` bundle deterministically."""
    _ = support_threshold
    orig_upper = claim.original_kind.strip().upper()

    if claim.citation is not None:
        if not claim.citation.strip():
            return AlignmentReport(
                cited_present=False,
                provenance_valid=False,
                unsupported_reasons=("Draft citation is blank.",),
                recommended_status=ClaimStatus.UNSUPPORTED,
            )
        if claim.citation not in evidence_by_id:
            return AlignmentReport(
                cited_present=False,
                provenance_valid=False,
                unsupported_reasons=("Citation ID not present in retrieved evidence.",),
                recommended_status=ClaimStatus.UNSUPPORTED,
            )

    if not evidence_by_id:
        return AlignmentReport(
            cited_present=False,
            provenance_valid=False,
            insufficiency_reasons=("No retrieved evidence available for verification.",),
            recommended_status=ClaimStatus.INSUFFICIENT_EVIDENCE,
        )

    # Full-bundle contradiction, retraction, and explicit conflict sweep
    contra_ids: list[str] = list(claim.contradicts)
    seen_contra = set(contra_ids)
    contra_reasons: list[str] = []

    for ev_id, ev in evidence_by_id.items():
        # Scoped full-bundle retraction applicability: EntityRef base_id/prefix + topical/alnum match (SEC-05)
        if ev.is_retracted_or_artifact:
            for c_cl in claim.clauses:
                for e_cl in ev.clauses:
                    if _retraction_applies_to_claim(c_cl, e_cl):
                        contra_reasons.append(
                            "Evidence marks finding as retracted, superseded, or instrumental artifact."
                        )
                        if ev_id not in seen_contra:
                            seen_contra.add(ev_id)
                            contra_ids.append(ev_id)

        for c_cl in claim.clauses:
            if c_cl.has_ambiguous_referent:
                continue
            for e_cl in ev.clauses:
                is_contra, c_reason = _detect_clause_contradiction(
                    c_cl,
                    e_cl,
                    claim_structured_meas=claim.structured_measurements,
                    rel_tolerance=rel_tolerance,
                )
                if is_contra:
                    contra_reasons.append(c_reason)
                    if ev_id not in seen_contra:
                        seen_contra.add(ev_id)
                        contra_ids.append(ev_id)

    if contra_ids:
        return AlignmentReport(
            cited_present=claim.citation in evidence_by_id if claim.citation else False,
            provenance_valid=True,
            contradiction_reasons=tuple(dict.fromkeys(contra_reasons)) or (
                "Explicit numeric, polarity, or invalidation conflict detected against evidence.",
            ),
            contradicting_evidence_ids=tuple(contra_ids),
            recommended_status=ClaimStatus.CONTRADICTED,
        )

    if claim.citation is None:
        if orig_upper == ClaimKind.MISSING_DATA.value:
            return AlignmentReport(
                cited_present=False,
                provenance_valid=False,
                insufficiency_reasons=("Draft reports missing data without supporting citation.",),
                recommended_status=ClaimStatus.INSUFFICIENT_EVIDENCE,
            )
        return AlignmentReport(
            cited_present=False,
            provenance_valid=False,
            unsupported_reasons=("Claim lacks a verified citation in retrieved evidence.",),
            recommended_status=ClaimStatus.UNSUPPORTED,
        )

    cited_ev = evidence_by_id[claim.citation]
    if not cited_ev.provenance.strip() or not cited_ev.source_identity.strip():
        return AlignmentReport(
            cited_present=True,
            provenance_valid=False,
            insufficiency_reasons=("Cited evidence lacks required source identity or provenance.",),
            recommended_status=ClaimStatus.INSUFFICIENT_EVIDENCE,
        )

    if orig_upper in (ClaimKind.MISSING_DATA.value, ClaimKind.UNVERIFIED_HYPOTHESIS.value):
        return AlignmentReport(
            cited_present=True,
            provenance_valid=True,
            insufficiency_reasons=("Unverified or missing-data claim kind cannot be marked supported.",),
            recommended_status=ClaimStatus.INSUFFICIENT_EVIDENCE,
        )

    overlap = _lexical_overlap(claim.text, cited_ev.text)
    if overlap < partial_threshold:
        return AlignmentReport(
            cited_present=True,
            provenance_valid=True,
            overlap_score=overlap,
            insufficiency_reasons=("Cited evidence does not overlap sufficiently with claim text.",),
            recommended_status=ClaimStatus.INSUFFICIENT_EVIDENCE,
        )

    if cited_ev.is_retracted_or_artifact:
        return AlignmentReport(
            cited_present=True,
            provenance_valid=True,
            overlap_score=overlap,
            contradiction_reasons=("Cited evidence is marked retracted or instrumental artifact.",),
            contradicting_evidence_ids=(cited_ev.evidence_id,),
            recommended_status=ClaimStatus.CONTRADICTED,
        )

    matched_indices: list[int] = []
    partial_indices: list[int] = []
    unmatched_indices: list[int] = []
    insuff_reasons: list[str] = []
    unsup_reasons: list[str] = []
    supporting_ids: list[str] = [cited_ev.evidence_id]
    any_unresolved = any(
        not m.unit_resolved
        for cl in claim.clauses
        for m in cl.measurements
    ) or any(not m.unit_resolved for m in claim.structured_measurements) or any(
        not m.unit_resolved
        for ecl in cited_ev.clauses
        for m in ecl.measurements
    )
    any_hedged_ev = False

    # Candidate evidence pool: primary clause must use cited_ev; subsequent independent clauses can match cited_ev or non-retracted bundle evidence with provenance
    other_valid_evs = [
        ev for ev_id, ev in evidence_by_id.items()
        if ev_id != cited_ev.evidence_id and ev.provenance.strip() and not ev.is_retracted_or_artifact
    ]

    for c_cl in claim.clauses:
        if c_cl.has_ambiguous_referent:
            unmatched_indices.append(c_cl.clause_index)
            insuff_reasons.append("Claim contains ambiguous pronoun/coreference antecedent.")
            continue

        c_meas_all = tuple(c_cl.measurements) + (
            claim.structured_measurements if c_cl.clause_index == 0 else ()
        )
        clause_supported = False
        clause_partial = False
        best_reject_reason = "No cited evidence clause aligns structurally with claim proposition."
        saw_ambig_ev = False
        saw_entity_mismatch = False
        saw_entity_aligned_clause = False

        cand_evs = [cited_ev] + (other_valid_evs if len(claim.clauses) >= 2 and c_cl.clause_index > 0 else [])
        for cand_ev in cand_evs:
            for e_cl in cand_ev.clauses:
                if e_cl.has_ambiguous_referent:
                    saw_ambig_ev = True
                    best_reject_reason = "Cited evidence contains an ambiguous pronoun referent."
                    continue

                c_alnum = [ce for ce in c_cl.entities if ce.is_alphanumeric]
                e_alnum = [ee for ee in e_cl.entities if ee.is_alphanumeric]
                strict_ents = _entities_aligned_strict(c_cl.entities, e_cl.entities)
                partial_ents_only = False
                if not strict_ents:
                    # Allow strictly partial clause coverage only when evidence entities are a non-empty subset
                    # of a compound multi-target claim clause without introducing foreign entities.
                    if (
                        c_alnum
                        and e_alnum
                        and all(any(_entity_refs_compatible(ce, ee) for ce in c_alnum) for ee in e_alnum)
                        and all(any(_entity_refs_compatible(ce, ee) for ce in c_cl.entities) for ee in e_cl.entities)
                    ):
                        partial_ents_only = True
                    else:
                        if not saw_entity_aligned_clause:
                            saw_entity_mismatch = True
                            best_reject_reason = "Cited evidence entity identifiers do not strictly align with claim."
                        continue
                saw_entity_aligned_clause = True
                saw_entity_mismatch = False

                if (e_cl.is_procedural_rejection and not c_cl.is_procedural_rejection) or e_cl.epistemic in (
                    EpistemicStatus.HYPOTHESIS,
                    EpistemicStatus.PROTOCOL_PLANNED,
                    EpistemicStatus.RETRACTED_OR_ARTIFACT,
                ) or (
                    e_cl.epistemic is EpistemicStatus.HEDGED
                    and c_cl.epistemic is not EpistemicStatus.HEDGED
                ):
                    best_reject_reason = (
                        f"Cited evidence clause is non-definitive ({e_cl.epistemic.value}) or procedural non-endorsement."
                    )
                    continue

                if c_cl.polarity is Polarity.INDETERMINATE or e_cl.polarity is Polarity.INDETERMINATE or c_cl.polarity is not e_cl.polarity:
                    best_reject_reason = "Clause polarity is indeterminate or does not match evidence."
                    continue

                if c_cl.quantifier is QuantifierScope.UNIVERSAL:
                    if e_cl.quantifier is QuantifierScope.EXISTENTIAL_PARTIAL:
                        best_reject_reason = "Universal claim cannot be established by partial/existential evidence."
                        continue
                    if (
                        e_cl.quantifier is QuantifierScope.UNSPECIFIED
                        and not _FULL_COHORT_RE.search(e_cl.text)
                    ):
                        best_reject_reason = "Universal claim requires explicit universal or full-cohort evidence."
                        continue

                if c_cl.quantifier is QuantifierScope.EXCLUSIVE_RESTRICTIVE and (
                    e_cl.quantifier is QuantifierScope.EXISTENTIAL_PARTIAL
                    or e_cl.is_inclusive_multi_target
                ):
                    best_reject_reason = "Exclusive scope claim cannot be established by non-exclusive evidence."
                    continue

                if c_cl.has_unmodeled_predicate or e_cl.has_unmodeled_predicate:
                    best_reject_reason = "Unmodeled finite predicate cannot be verified via token overlap alone."
                    continue

                temp_ok, temp_reason = _temporal_compatible(c_cl, e_cl)
                if not temp_ok:
                    best_reject_reason = temp_reason
                    continue

                cond_ok, cond_reason = _conditions_compatible(c_cl, e_cl)
                if not cond_ok:
                    best_reject_reason = cond_reason
                    continue

                env_ok, _, env_reason = _env_conditions_compatible(
                    c_cl, e_cl, rel_tolerance=rel_tolerance
                )
                if not env_ok:
                    best_reject_reason = env_reason
                    continue

                # All measurements in c_cl (and structured DraftClaim.quantity) must resolve and match
                if any(not m.unit_resolved for m in c_meas_all):
                    any_unresolved = True
                    best_reject_reason = "Measurement contains an unrecognized or missing unit and cannot be dimensionally confirmed."
                    continue
                pre_rel_ok = False
                if c_cl.relations and e_cl.relations:
                    pre_rel_ok, _, _ = _relations_aligned(
                        c_cl.relations,
                        e_cl.relations,
                        measurements_aligned=True,
                        c_ents=c_cl.entities,
                        e_ents=e_cl.entities,
                    )
                struct_ok = True
                if claim.structured_measurements and c_cl.clause_index == 0:
                    struct_ok = all(
                        any(measurements_match(sm, em, rel_tolerance=rel_tolerance) for em in e_cl.measurements)
                        for sm in claim.structured_measurements
                    )
                matched_meas_count = 0
                if c_meas_all:
                    for cm in c_meas_all:
                        if any(
                            measurements_match(
                                cm,
                                (
                                    em.model_copy(update={"clause_entities": frozenset()})
                                    if (pre_rel_ok and not cm.clause_entities and em.clause_entities)
                                    else em
                                ),
                                rel_tolerance=rel_tolerance,
                            )
                            for em in e_cl.measurements
                        ):
                            matched_meas_count += 1
                    if matched_meas_count == 0 or not struct_ok:
                        best_reject_reason = "Quantities, units, or qualifiers do not align with cited evidence."
                        continue

                # Guard against mismatched properties or modal necessity/sufficiency claims (ADV_A4, LOG-03)
                c_prop_mod = c_cl.content_tokens & (PROPERTY_KEYWORDS | {"necessary", "sufficient"})
                if c_prop_mod and not (c_prop_mod & e_cl.content_tokens):
                    best_reject_reason = "Required scientific property or modal qualifier is unverified by evidence clause."
                    continue
                if c_prop_mod and not c_prop_mod.issubset(e_cl.content_tokens) and not (len(c_meas_all) >= 2 and matched_meas_count > 0):
                    best_reject_reason = "Required scientific property or modal qualifier is unverified by evidence clause."
                    continue

                # Guard against another clause in cand_ev explicitly marking a claimed term untested/rejected
                if not c_cl.is_procedural_rejection and any(
                    other_e.clause_index != e_cl.clause_index
                    and other_e.is_procedural_rejection
                    and (other_e.subject_tokens & c_cl.subject_tokens)
                    for other_e in cand_ev.clauses
                ):
                    best_reject_reason = "Cited evidence explicitly marks part of the claimed target as untested or unconfirmed."
                    continue

                # Strict Single-Clause Typed Alignment (Path A / Path B / Path C — hard BOW ban)
                shared_toks = len(c_cl.subject_tokens & e_cl.subject_tokens)
                denom = max(1, len(c_cl.subject_tokens))
                tok_cov = shared_toks / denom
                is_partial_meas = bool(c_meas_all) and matched_meas_count < len(c_meas_all)
                all_meas_matched = (not c_meas_all) or (matched_meas_count == len(c_meas_all) and struct_ok)

                path_a_ok = False
                rel_reason = "Directional relationship in claim or evidence is unverified by counterpart."
                if c_cl.relations and e_cl.relations:
                    rel_ok, _, rel_reason = _relations_aligned(
                        c_cl.relations,
                        e_cl.relations,
                        measurements_aligned=bool(c_meas_all and all_meas_matched),
                        c_ents=c_cl.entities,
                        e_ents=e_cl.entities,
                    )
                    path_a_ok = rel_ok and tok_cov >= 0.35

                path_b_ok = (
                    bool(c_meas_all)
                    and matched_meas_count >= 1
                    and struct_ok
                    and tok_cov >= (0.25 if partial_ents_only else (0.3 if is_partial_meas else 0.4))
                    and _path_b_subject_head_aligned(c_cl, e_cl)
                    and _path_b_verbs_compatible(c_cl, e_cl, c_meas_all, matched_meas_count)
                )

                path_c_ok = (
                    not path_a_ok
                    and not path_b_ok
                    and all_meas_matched
                    and _path_c_aligned(c_cl, e_cl)
                )

                if not (path_a_ok or path_b_ok or path_c_ok):
                    best_reject_reason = (
                        rel_reason
                        if (c_cl.relations or e_cl.relations)
                        else "Cited evidence lacks typed predicate or attribute alignment for claim clause."
                    )
                    continue

                if partial_ents_only and tok_cov >= 0.25:
                    clause_partial = True
                    best_reject_reason = "Cited evidence covers only a subset of claimed entities."
                    if e_cl.epistemic is EpistemicStatus.HEDGED:
                        any_hedged_ev = True
                    if cand_ev.evidence_id not in supporting_ids:
                        supporting_ids.append(cand_ev.evidence_id)
                    break
                if is_partial_meas and matched_meas_count >= 1 and tok_cov >= 0.3:
                    clause_partial = True
                    best_reject_reason = "Partial quantity coverage confirmed against cited evidence."
                    if e_cl.epistemic is EpistemicStatus.HEDGED:
                        any_hedged_ev = True
                    if cand_ev.evidence_id not in supporting_ids:
                        supporting_ids.append(cand_ev.evidence_id)
                    break
                if not is_partial_meas and not partial_ents_only:
                    clause_supported = True
                    if e_cl.epistemic is EpistemicStatus.HEDGED:
                        any_hedged_ev = True
                    if cand_ev.evidence_id not in supporting_ids:
                        supporting_ids.append(cand_ev.evidence_id)
                    break

                best_reject_reason = "Cited evidence lacks sufficient predicate coverage for claim clause."
            if clause_supported or clause_partial:
                break

        if clause_supported:
            matched_indices.append(c_cl.clause_index)
        elif clause_partial:
            partial_indices.append(c_cl.clause_index)
            insuff_reasons.append(best_reject_reason)
        else:
            unmatched_indices.append(c_cl.clause_index)
            if saw_entity_mismatch and not saw_ambig_ev:
                unsup_reasons.append(best_reject_reason)
            else:
                insuff_reasons.append(best_reject_reason)

    if any(cl.has_ambiguous_referent and _FORMER_LATTER_RE.search(cl.text) for cl in claim.clauses):
        return AlignmentReport(
            cited_present=True,
            provenance_valid=True,
            matched_clause_indices=(),
            unmatched_clause_indices=tuple(cl.clause_index for cl in claim.clauses),
            insufficiency_reasons=("Claim relies on unresolved 'former'/'latter' coreference.",),
            overlap_score=overlap,
            recommended_status=ClaimStatus.INSUFFICIENT_EVIDENCE,
        )

    all_clauses_matched = bool(claim.clauses) and not unmatched_indices and not partial_indices

    if not matched_indices and not partial_indices:
        if any_unresolved:
            return AlignmentReport(
                cited_present=True,
                provenance_valid=True,
                unmatched_clause_indices=tuple(unmatched_indices),
                insufficiency_reasons=(
                    "Measurement contains an unrecognized or missing unit and cannot be dimensionally confirmed.",
                ),
                has_unresolved_quantity=True,
                overlap_score=overlap,
                recommended_status=ClaimStatus.INSUFFICIENT_EVIDENCE,
            )
        if unsup_reasons and not insuff_reasons:
            return AlignmentReport(
                cited_present=True,
                provenance_valid=True,
                unmatched_clause_indices=tuple(unmatched_indices),
                unsupported_reasons=tuple(dict.fromkeys(unsup_reasons)),
                overlap_score=overlap,
                recommended_status=ClaimStatus.INSUFFICIENT_EVIDENCE,
            )
        return AlignmentReport(
            cited_present=True,
            provenance_valid=True,
            unmatched_clause_indices=tuple(unmatched_indices),
            insufficiency_reasons=tuple(dict.fromkeys(insuff_reasons)) or (
                "Cited evidence does not establish claim proposition.",
            ),
            has_unresolved_quantity=any_unresolved,
            overlap_score=overlap,
            recommended_status=ClaimStatus.INSUFFICIENT_EVIDENCE,
        )

    if any_unresolved:
        return AlignmentReport(
            cited_present=True,
            provenance_valid=True,
            matched_clause_indices=tuple(matched_indices),
            unmatched_clause_indices=tuple(unmatched_indices),
            supporting_evidence_ids=tuple(supporting_ids),
            insufficiency_reasons=(
                "Measurement contains an unrecognized or missing unit and cannot be dimensionally confirmed.",
            ),
            has_unresolved_quantity=True,
            overlap_score=overlap,
            recommended_status=ClaimStatus.PARTIALLY_SUPPORTED,
        )

    any_hedged_claim = any(cl.epistemic is EpistemicStatus.HEDGED for cl in claim.clauses)
    if (
        orig_upper == ClaimKind.SOURCE_BACKED_FACT.value
        and all_clauses_matched
        and not any_hedged_claim
        and not any_hedged_ev
    ):
        return AlignmentReport(
            cited_present=True,
            provenance_valid=True,
            matched_clause_indices=tuple(matched_indices),
            supporting_evidence_ids=tuple(supporting_ids),
            overlap_score=overlap,
            recommended_status=ClaimStatus.SUPPORTED,
        )

    if (any_hedged_claim or any_hedged_ev) and all_clauses_matched:
        insuff_reasons.append("Claim uses tentative or hedged modality and cannot be promoted to SUPPORTED.")

    return AlignmentReport(
        cited_present=True,
        provenance_valid=True,
        matched_clause_indices=tuple(matched_indices),
        unmatched_clause_indices=tuple(unmatched_indices),
        supporting_evidence_ids=tuple(supporting_ids),
        insufficiency_reasons=tuple(dict.fromkeys(insuff_reasons)),
        overlap_score=overlap,
        recommended_status=ClaimStatus.PARTIALLY_SUPPORTED,
    )
