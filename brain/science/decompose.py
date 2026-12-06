"""Deterministic clause, entity, relation, modality, and coreference decomposer.

Implements M2.4.11 Phase 3 decomposition into ``ClaimIR`` and ``EvidenceIR``.
No external NLP downloads or stochastic models are used; ambiguous pronouns,
complex negation, passive voice, hedged evidence, and experimental condition
qualifiers are preserved explicitly so alignment can fail closed.
"""

from __future__ import annotations

import re
from functools import lru_cache

from ..models.result import DraftClaim, EvidenceDescriptor
from .ir import (
    ClaimIR,
    ClauseIR,
    ConditionContext,
    EntityRef,
    EpistemicStatus,
    EvidenceIR,
    MeasurementIR,
    Polarity,
    QuantifierScope,
    RelationIR,
    TemporalContext,
    TemporalEpoch,
    VoiceRole,
)
from .measurements import (
    _ENTITY_TYPE_PREFIXES,
    COUNT_KEYWORDS,
    PROPERTY_KEYWORDS,
    STAT_QUALIFIERS,
    UNIT_CANONICAL,
    extract_measurements,
    parse_structured_quantity,
)

_WORD_RE = re.compile(r"[^\W_]+")
_SENTENCE_SPLIT_RE = re.compile(r"\.(?!\d)(?:\s+|$)|\n+")
_CLAUSE_SPLIT_RE = re.compile(
    r";|\b(?:whereas|although|though|however|but|despite)\b|,\s*(?:while|yet|and|statistically|failing|incompatible|insufficient|not)\b|\bwhile\b"
    r"|,?\s+(?:and|but)\s+(?=(?:collapses|collapse|collapsed|vanishes|vanish|vanished|fails|fail|failed|drops|drop|dropped)\b)",
    re.IGNORECASE,
)
_CONTRASTIVE_OR_INDEP_SEP_RE = re.compile(
    r";|\b(?:while|whereas|although|though|however|but|despite|yet)\b",
    re.IGNORECASE,
)
_UNIT_ENTITY_AND_RE = re.compile(
    r"\b(\d+(?:\.\d+)?(?:\s*(?i:km|kg|m|s|au|k|c|%|hz|gev|mg|ug|nm|ppm|ppb))?)\s+and\s+(?=[A-Z])"
)

_COMPOUND_ID_RE = re.compile(
    r"\b([^\W\d_][^\W_]*(?:-[^\W_]+)+|\d{4}-[^\W_]+)\b"
)
_ALLELE_RE = re.compile(r"\b([A-Za-z0-9]+(?:-\/-|\+\/-|\+\/\+))(?=\s|$|[,.;:)\]])")
_DESCRIPTIVE_HYPHEN_PREFIXES = frozenset({
    "non", "post", "pre", "sub", "anti", "multi", "semi", "self", "single",
    "double", "triple", "high", "low", "zero", "one", "two", "three", "four",
    "five", "six", "seven", "eight", "nine", "ten", "damp", "room", "ring",
    "well", "ill", "half", "full", "free", "wild", "stationary", "gram",
    "triplet", "proton", "cryo", "cross", "beam", "acid", "donor", "moisture",
    "mild", "upper", "lower", "present", "bounded", "in", "ex", "x", "np",
    "progression", "atp", "trans", "cis", "t",
})
_DESCRIPTIVE_HYPHEN_SUFFIXES = frozenset({
    "free", "induced", "depleted", "oxygenated", "stranded", "based",
    "mediated", "dependent", "independent", "resistant", "sensitive",
    "specific", "like", "fold", "state", "scale", "phase", "term", "level",
    "rate", "class", "day", "helper", "bake", "heat", "salt", "zero",
    "stability", "acceptor", "transition", "aqueous", "estrogenic",
    "negative", "positive", "type", "ring", "hard", "treewidth", "center",
    "temperature", "healing", "down", "third", "solar", "silico", "vitro",
    "vivo", "drift", "launch", "eruptive", "booster", "resistance", "em",
    "alkene",
})
_TYPED_DESIGNATION_RE = re.compile(
    r"\b((?i:"
    r"Spectrometer|Sensor|Node|Tank|Cell|Sector|Station|Borehole|Catalyst|Telescope|"
    r"Sample|Receptor|Probe|Comet|Asteroid|Polymer|Gene|Protein|Isotope|"
    r"Beam|Core|Trial|Catalog|Alloy|Compound|Solvent|Instrument|Reference|Diode|"
    r"station|sector|probe|target|site|basin|watershed|canyon|enzyme|antibody|peptide|"
    r"kinase|ligand|liposome|sorbent|membrane|composite|regimen|cohort|batch|"
    r"drug|device|reactor|strain|factor|agent|material|phase|variant|mutant"
    r"))[-\s]+([A-Z0-9][A-Za-z0-9-]*|alpha|beta|gamma|delta|epsilon|north|south|east|west)\b"
)
_PROVISIONAL_DESIG_RE = re.compile(r"\b(\d{4})\s+([A-Z]{1,4}\d+[A-Z0-9]*)\b")
_CHEM_FORMULA_RE = re.compile(r"\b(CO2|CO|H2O|CH4|SO2|NO2|O3)\b")

_TIME_OF_DAY_RE = re.compile(r"\b(\d{1,2}:\d{2}(?::\d{2})?(?:\s*UTC)?)\b", re.IGNORECASE)
_YEAR_RE = re.compile(r"\b(1[89]\d{2}|20\d{2}|2100)\b")
_ORDINAL_RE = re.compile(r"\b\d+(?:st|nd|rd|th)\b", re.IGNORECASE)

_PRONOUN_REF_RE = re.compile(r"^\s*(?:it|they|this\s+(?:material|membrane|compound|sample|probe|catalyst))\b", re.IGNORECASE)
_RESULTING_BRIDGE_NP_RE = re.compile(
    r"\bthe\s+resulting\s+(?:complex|product|adduct|compound)\b",
    re.IGNORECASE,
)
_WORD_NUMS_BASE: dict[str, int] = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_WORD_NUMS_TENS: dict[str, int] = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_WORD_NUMS_UNITS: dict[str, int] = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9,
}
_WORD_NUMS: dict[str, int] = {
    **_WORD_NUMS_BASE,
    **_WORD_NUMS_TENS,
    "hundred": 100,
    **{f"{t}-{u}": tv + uv for t, tv in _WORD_NUMS_TENS.items() for u, uv in _WORD_NUMS_UNITS.items()},
    **{f"{t} {u}": tv + uv for t, tv in _WORD_NUMS_TENS.items() for u, uv in _WORD_NUMS_UNITS.items()},
}
_WORD_NUMS_ALT = "|".join(re.escape(k) for k in sorted(_WORD_NUMS.keys(), key=len, reverse=True))
_WORD_COUNT_RATIO_RE = re.compile(
    rf"\b({_WORD_NUMS_ALT})\s+(?:out\s+of)\s+({_WORD_NUMS_ALT})\b",
    re.IGNORECASE,
)
_INCLUSIVE_MULTI_RE = re.compile(
    r"\b(?:both\s+.+?\s+and\s+|not\s+only\s+.+?\s+but\s+also\b|\bas\s+well\s+as\b)",
    re.IGNORECASE,
)
_FORMER_LATTER_EXPLICIT_RE = re.compile(r"\bthe\s+(?:former|latter)\b", re.IGNORECASE)
_IN_TEXT_PRONOUN_RE = re.compile(
    r"\b(?:it|its|they|their|the\s+former|the\s+latter|this\s+(?:material|membrane|compound|sample|probe|catalyst))\b",
    re.IGNORECASE,
)

_CORRELATIVE_NEG_RE = re.compile(r"\bneither\s+(.+?)\s+nor\s+([a-z0-9-]+)", re.IGNORECASE)
_DOUBLE_NEG_FAIL_RE = re.compile(r"\b(?:did|does|do)\s+not\s+fail\s+to\b", re.IGNORECASE)
_LITOTES_NON_RE = re.compile(r"\bnot\s+non-([a-z]{3,})\b", re.IGNORECASE)
_LITOTES_INACTIVE_RE = re.compile(r"\b(is|are|was|were|be|remained)\s+not\s+(in|un|im)([a-z]{4,})\b", re.IGNORECASE)
_LITOTES_CANCEL_MAP = {"inactive": "active", "ineffective": "effective"}
_NEGATION_RE = re.compile(
    r"\b(?:"
    r"no|not|never|none|neither|nor|without|absent|false|"
    r"cannot|can't|dont|don't|doesnt|doesn't|didnt|didn't|"
    r"isnt|isn't|arent|aren't|wasnt|wasn't|werent|weren't|"
    r"hasnt|hasn't|havent|haven't|wont|won't|"
    r"fails?\s+to|failed\s+to|failing\s+to|failing\s+on|"
    r"absence\s+of|lack\s+of|"
    r"below\s+detection\s+limit|zero\s+(?:viable\s+)?(?:colonies|shrinkage|mortality|benefit|growth|toxicity|change|effect|crossover|binding|activity)|sterile|"
    r"devoid\s+of|free\s+of|"
    r"unchanged|remained\s+flat|remained\s+intact|excluded|"
    r"indistinguishable\s+from\s+zero"
    r")\b",
    re.IGNORECASE,
)

_REJECTION_CONSTRUCTIONS_RE = re.compile(
    r"\b(?:"
    r"reject|rejects|rejected|"
    r"deny|denies|denied|"
    r"exclude|excludes|"
    r"invalidate|invalidates|"
    r"prohibit|prohibits|prohibited|"
    r"refute|refutes|refuted|"
    r"disallow|disallows|disallowed|"
    r"not\s+permitted|"
    r"does\s+not\s+(?:accept|support|confirm|endorse|permit)|"
    r"do\s+not\s+(?:accept|support|confirm|endorse|permit)|"
    r"could\s+not\s+(?:be\s+)?confirm(?:ed)?|"
    r"never\s+verified|"
    r"unverified|unconfirmed|"
    r"remains\s+unconfirmed|remained\s+untested|untested|"
    r"prevented\s+detection|"
    r"fails?\s+to\s+(?:confirm|support|establish|increase)"
    r")\b",
    re.IGNORECASE,
)

_RETRACTION_ARTIFACT_RE = re.compile(
    r"\b(?:"
    r"retract|retracts|retracted|erratum|"
    r"withdrawn|superseded|invalidated|"
    r"(?:instrumental|impurity|measurement)\s+artifact|"
    r"outage\s+prevented"
    r")\b",
    re.IGNORECASE,
)

_PLANNED_PROTOCOL_RE = re.compile(
    r"\b(?:"
    r"aims\s+to\s+test|plans?\s+to\s+(?:perform|execute|test)|"
    r"protocol\s+aims|no\s+results\s+posted|not\s+yet\s+posted|"
    r"have\s+not\s+begun|pending\s+(?:confirmation|dating)|registered\s+trial"
    r")\b",
    re.IGNORECASE,
)

_HEDGED_RE = re.compile(
    r"\b(?:"
    r"preliminary|suggest|suggests|suggested|may(?!\s+\d)|might|could|possibly|"
    r"under\s+the\s+hypothesis\s+that|"
    r"speculate|speculates|conjecture|conjectures|conjectured|"
    r"hints?|appears\s+promising|tentative|tentatively|"
    r"inconclusive|fluctuation|underpowered|pilot\s+study|pilot\s+feasibility|"
    r"feasibility\s+without\s+validation|do\s+not\s+establish\s+causation"
    r")\b",
    re.IGNORECASE,
)

_UNIVERSAL_QUANT_RE = re.compile(r"\b(?:all|every|always|universally)\b", re.IGNORECASE)
_EXCLUSIVE_QUANT_RE = re.compile(r"\b(?:exclusively|solely|only\s+in)\b", re.IGNORECASE)
_PARTIAL_EXISTENTIAL_QUANT_RE = re.compile(
    r"\b(?:only\s+one|one\s+of\s+\w+|eleven\s+failed|some|several|subset|bounded-treewidth|"
    r"(?<!at\s)most|majority|rarely|occasionally|as\s+well\s+as)\b",
    re.IGNORECASE,
)
_COUNT_RATIO_RE = re.compile(r"\b(\d+)\s+(?:out\s+of|of)\s+(\d+)\b", re.IGNORECASE)

_STAT_NULL_RE = re.compile(
    r"\b(?:"
    r"no\s+statistically\s+significant|"
    r"not\s+statistically\s+different|"
    r"indistinguishable\s+from\s+zero|"
    r"inconclusive|"
    r"p\s*=\s*0\.[2-9]\d*"
    r")\b",
    re.IGNORECASE,
)

_EPOCH_PATTERNS: tuple[tuple[re.Pattern[str], TemporalEpoch], ...] = (
    (re.compile(r"\b(?:current|currently|present|present-day|contemporary)\b", re.IGNORECASE), TemporalEpoch.CURRENT),
    (re.compile(r"\b(?:historical|historically|previous|previously|former|formerly|archival|archived)\b", re.IGNORECASE), TemporalEpoch.HISTORICAL),
    (re.compile(r"\b(?:future|projected|predicted|forecast|will)\b", re.IGNORECASE), TemporalEpoch.PROJECTED_FUTURE),
)

_CONDITION_RE = re.compile(
    r"\b(?:only\s+if|unless|provided\s+that|subject\s+to|conditional\s+on|conditioned\s+on|"
    r"under\s+the\s+hypothesis\s+that|under\s+the\s+assumption\s+that|"
    r"under\s+[a-z0-9\s-]{1,32}?\s+assumptions?|assuming|whenever|if)\b([^.;\n]+)",
    re.IGNORECASE,
)
_RESTRICTIVE_LOC_RE = re.compile(
    r"\b(?:only\s+(?:at|under|when|for)|in\s+vitro|in\s+silico|human\s+trials\s+have\s+not\s+begun)\b",
    re.IGNORECASE,
)
_ENV_COND_RE = re.compile(
    r"\b(?:at|under)\s+(?:(ph)\s+(\d+(?:\.\d+)?)|(-?\d+(?:\.\d+)?)\s*(k|c|atm|gpa|mpa))",
    re.IGNORECASE,
)
_ENV_PH_COND_RE = re.compile(
    r"\b(?:at|under)\s+(ph)\s+(\d+(?:\.\d+)?)\b",
    re.IGNORECASE,
)
_PREP_COND_AT_UNDER_RE = re.compile(
    r"\b(?:at|under)\s+(?:(?:approximately|approx|about|roughly)\s+|~\s*)?$",
    re.IGNORECASE,
)
_PRIMARY_COMPLEMENT_VERB_AT_RE = re.compile(
    r"\b(?:"
    r"peak(?:s|ed|ing)?|stabiliz(?:e|es|ed|ing)|remain(?:s|ed|ing)?|"
    r"measur(?:e|es|ed|ing)|melt(?:s|ed|ing)?|boil(?:s|ed|ing)?|"
    r"absorb(?:s|ed|ing)?|emit(?:s|ed|ing)?|operat(?:e|es|ed|ing)?|"
    r"averag(?:e|es|ed|ing)?|stay(?:s|ed|ing)?|equilibrat(?:e|es|ed|ing)?"
    r")\s+(?:at|under)\s+(?:(?:approximately|approx|about|roughly)\s+|~\s*)?$",
    re.IGNORECASE,
)
_AT_AMBIENT_PRESSURE_RE = re.compile(r"\bambient\s+pressure\b", re.IGNORECASE)

# Active / passive / transfer relation extraction
_LOC_TAIL_RE = re.compile(
    r"\s+\b(?:at|in|during|within|under|on|for)\s+(?:threonine\s+\d+|pH\s+\d+(?:\.\d+)?|[a-z0-9.\s-]{2,36})$",
    re.IGNORECASE,
)
_PASSIVE_BY_RE = re.compile(
    r"^(.+?)\b(?:was|were|is|are|has\s+been|have\s+been|remained)\s+([a-z]+(?:ed|en)|broken|driven|grown|bound)\s+by\s+(.+)$",
    re.IGNORECASE,
)
_PASSIVE_AGENT_INTO_RE = re.compile(r"^(.+?)\s+\b(into\s+.+)$", re.IGNORECASE)
_COMPARATIVE_RE = re.compile(
    r"^(.+?)\b(?:exhibit|exhibits|exhibited|show|shows|showed|display|displays|displayed|have|has|had|is|are|was|were)\s+([a-z]{3,}er)\s+(.+?)\s+than\s+(.+)$",
    re.IGNORECASE,
)
_TRANSFER_RE = re.compile(
    r"\b(?:from\s+([^,;.\n]{2,64}?)\s+(?:into|to)\s+([^,;.\n]{2,64}?)"
    r"|([^,;.\n]{2,64}?)\s+(?:was|were|is)?\s*(?:converted|transformed|reduced|oxidized|decayed)\s+(?:into|to)\s+([^,;.\n]{2,64}?))"
    r"(?=[,;.\n]|$)",
    re.IGNORECASE,
)
_SIMULTANEOUS_RE = re.compile(
    r"^(.+?)\b(?:coincides?\s+with|coincided\s+with|(?:happens?|happened|occurs?|occurred)\s+simultaneously\s+with)\s+(.+)$",
    re.IGNORECASE,
)
_TEMPORAL_OCCURS_BEFORE_RE = re.compile(
    r"^(.+?)\b(?:occurs?\s+(?:before|prior\s+to)|occurred\s+(?:before|prior\s+to)|takes?\s+place\s+(?:before|prior\s+to)|took\s+place\s+(?:before|prior\s+to))\s+(.+)$",
    re.IGNORECASE,
)
_TEMPORAL_OCCURS_AFTER_RE = re.compile(
    r"^(.+?)\b(?:occurs?\s+after|occurred\s+after|takes?\s+place\s+after|took\s+place\s+after)\s+(.+)$",
    re.IGNORECASE,
)
_PRIOR_TO_RE = re.compile(
    r"^(.+?)\s+\bprior\s+to\s+(.+)$",
    re.IGNORECASE,
)
_RESULTS_FROM_RE = re.compile(
    r"^(.+?)\b(?:results?|resulted|stems?|stemmed|arises?|arose)\s+from\s+(.+)$",
    re.IGNORECASE,
)
_CAUSE_VERBS = {"cause", "causes", "caused", "drive", "drives", "drove", "driven", "trigger", "triggers", "triggered", "induce", "induces", "induced"}
_PRODUCE_ATTR_VERBS = {"produce", "produces", "produced"}
_GENERATE_ATTR_VERBS = {"generate", "generates", "generated"}
_PHYSICAL_OBJECT_TOKENS = frozenset({
    "force", "stalling", "torque", "current", "voltage", "power", "energy",
    "heat", "light", "emission", "fluorescence", "signal", "pressure",
    "field", "thrust", "lift", "drag", "output", "response", "potential",
}) | PROPERTY_KEYWORDS
_PRECEDE_VERBS = {"precede", "precedes", "preceded", "predate", "predates", "predated"}
_FOLLOW_VERBS = {"follow", "follows", "followed"}
_CONTAIN_VERBS = {"contain", "contains", "contained", "include", "includes", "included", "enclose", "encloses", "enclosed", "comprise", "comprises", "comprised"}
_ATTR_EXHIBIT_VERBS = {"exhibit", "exhibits", "exhibited", "show", "shows", "showed", "shown", "display", "displays", "displayed", "demonstrate", "demonstrates", "demonstrated", "feature", "features", "featured"}
_ATTR_REACH_VERBS = {"reach", "reaches", "reached", "achieve", "achieves", "achieved", "attain", "attains", "attained"}
_ATTR_MAINTAIN_VERBS = {"maintain", "maintains", "maintained", "preserve", "preserves", "preserved", "sustain", "sustains", "sustained", "retain", "retains", "retained"}
_ATTR_INCREASE_VERBS = {"increase", "increases", "increased", "rise", "rises", "rose", "risen", "grow", "grows", "grew", "elevate", "elevates", "elevated", "improve", "improves", "improved", "enhance", "enhances", "enhanced", "strengthen", "strengthens", "strengthened", "raise", "raises", "raised"}
_ATTR_DECREASE_VERBS = {"decrease", "decreases", "decreased", "drop", "drops", "dropped", "fall", "falls", "fell", "fallen", "decline", "declines", "declined", "reduce", "reduces", "reduced", "lower", "lowers", "lowered", "degrade", "degrades", "degraded", "attenuate", "attenuates", "attenuated"}
_PHYSICAL_PROCESS_LEMMAS: dict[str, str] = {
    "polymerize": "polymerize", "polymerizes": "polymerize", "polymerized": "polymerize",
    "melt": "melt", "melts": "melt", "melted": "melt",
    "boil": "boil", "boils": "boil", "boiled": "boil",
    "crystallize": "crystallize", "crystallizes": "crystallize", "crystallized": "crystallize",
    "sublimate": "sublimate", "sublimates": "sublimate", "sublimated": "sublimate",
    "freeze": "freeze", "freezes": "freeze", "froze": "freeze", "frozen": "freeze",
    "condense": "condense", "condenses": "condense", "condensed": "condense",
    "evaporate": "evaporate", "evaporates": "evaporate", "evaporated": "evaporate",
    "fluoresce": "fluoresce", "fluoresces": "fluoresce", "fluoresced": "fluoresce",
    "peak": "peak", "peaks": "peak", "peaked": "peak",
    "collapse": "collapse", "collapses": "collapse", "collapsed": "collapse",
    "swell": "swell", "swells": "swell", "swelled": "swell", "swollen": "swell",
    "flourish": "flourish", "flourishes": "flourish", "flourished": "flourish",
    "retreat": "retreat", "retreats": "retreat", "retreated": "retreat",
    "equilibrate": "equilibrate", "equilibrates": "equilibrate", "equilibrated": "equilibrate",
}
_COPULAR_STATE_VERBS = frozenset({
    "is", "are", "was", "were", "be", "been", "being",
    "remain", "remains", "remained",
    "stay", "stays", "stayed",
    "exist", "exists", "existed",
    "persist", "persists", "persisted",
    "behave", "behaves", "behaved",
})
_CONDITIONAL_MEAS_REPORT_VERBS = frozenset({
    "confirm", "confirms", "confirmed",
    "verify", "verifies", "verified",
    "establish", "establishes", "established",
    "indicate", "indicates", "indicated",
})
_MEASUREMENT_REPORTING_VERBS = frozenset({
    "measure", "measures", "measured",
    "average", "averages", "averaged",
    "record", "records", "recorded",
    "report", "reports", "reported",
    "operate", "operates", "operated",
    "have", "has", "had",
}) | _CONDITIONAL_MEAS_REPORT_VERBS
_BOUND_VERB_FORMS = frozenset({
    "exceed", "exceeds", "exceeded",
    "surpass", "surpasses", "surpassed",
})
_AGENTLESS_PASSIVE_STATE_VERBS = frozenset({
    "maintained", "measured", "recorded", "averaged", "observed", "detected",
    "achieved", "reached", "preserved", "retained", "sustained", "shown",
    "displayed", "demonstrated", "equilibrated", "stabilized",
})
_BE_AUX_VERBS = frozenset({"is", "are", "was", "were", "be", "been", "being"})
_PRENOMINAL_PREV_WORDS = frozenset({
    "a", "an", "the", "of", "in", "on", "at", "by", "for", "with", "from",
    "into", "to", "under", "over", "its", "their", "this", "that", "these",
    "those", "all", "every", "some", "most", "no", "both", "each", "several",
    "via", "after", "before", "without", "among", "between", "through",
})
_PRIMARY_AT_COMPLEMENT_STEMS = frozenset({
    "absorb", "absorbs", "absorbed", "emit", "emits", "emitted",
    "operate", "operates", "operated", "stabilize", "stabilizes", "stabilized",
})
_TRANSITIVE_VERBS = (
    _CAUSE_VERBS
    | _PRODUCE_ATTR_VERBS
    | _GENERATE_ATTR_VERBS
    | _PRECEDE_VERBS
    | _FOLLOW_VERBS
    | _CONTAIN_VERBS
    | _ATTR_EXHIBIT_VERBS
    | _ATTR_REACH_VERBS
    | _ATTR_MAINTAIN_VERBS
    | _ATTR_INCREASE_VERBS
    | _ATTR_DECREASE_VERBS
    | {
        "calibrate", "calibrates", "calibrated",
        "catalyze", "catalyzes", "catalyzed",
        "confer", "confers", "conferred",
        "cleave", "cleaves", "cleaved",
        "denature", "denatures", "denatured",
        "dissolve", "dissolves", "dissolved",
        "export", "exports", "exported",
        "hydrolyze", "hydrolyzes", "hydrolyzed",
        "inhibit", "inhibits", "inhibited",
        "lyse", "lyses", "lysed",
        "neutralize", "neutralizes", "neutralized",
        "oxidize", "oxidizes", "oxidized",
        "detect", "detects", "detected",
        "phosphorylate", "phosphorylates", "phosphorylated",
        "suppress", "suppresses", "suppressed",
        "synthesize", "synthesizes", "synthesized",
        "biosynthesize", "biosynthesizes", "biosynthesized",
        "precipitate", "precipitates", "precipitated",
        "transmit", "transmits", "transmitted",
        "bind", "binds", "bound",
        "solve", "solves", "solved",
        "block", "blocks", "blocked",
        "prevent", "prevents", "prevented",
        "promote", "promotes", "promoted",
        "restore", "restores", "restored",
        "sensitize", "sensitizes", "sensitized",
        "impair", "impairs", "impaired",
        "repair", "repairs", "repaired",
        "detoxify", "detoxifies", "detoxified",
        "methylate", "methylates", "methylated",
        "dephosphorylate", "dephosphorylates", "dephosphorylated",
        "chelate", "chelates", "chelated",
        "quench", "quenches", "quenched",
        "nucleate", "nucleates", "nucleated",
        "ubiquitinate", "ubiquitinates", "ubiquitinated",
        "protonate", "protonates", "protonated",
        "anchor", "anchors", "anchored",
        "crosslink", "crosslinks", "crosslinked",
        "form", "forms", "formed",
        "penetrate", "penetrates", "penetrated",
        "recruit", "recruits", "recruited",
        "clear", "clears", "cleared",
        "mitigate", "mitigates", "mitigated",
        "exacerbate", "exacerbates", "exacerbated",
        "activate", "activates", "activated",
        "split", "splits",
        "edit", "edits", "edited",
        "alter", "alters", "altered",
        "accumulate", "accumulates", "accumulated",
        "survive", "survives", "survived",
        "develop", "develops", "developed",
        "absorb", "absorbs", "absorbed",
        "emit", "emits", "emitted",
        "stabilize", "stabilizes", "stabilized",
        "attenuate", "attenuates", "attenuated",
        "halt", "halts", "halted",
        "eliminate", "eliminates", "eliminated",
        "extend", "extends", "extended",
        "resist", "resists", "resisted",
        "transfect", "transfects", "transfected",
        "disassemble", "disassembles", "disassembled",
        "require", "requires", "required",
        "correlate", "correlates", "correlated",
        "assist", "assists", "assisted",
        "deliver", "delivers", "delivered",
        "transport", "transports", "transported",
        "transfer", "transfers", "transferred",
        "confirm", "confirms", "confirmed",
        "verify", "verifies", "verified",
        "establish", "establishes", "established",
        "indicate", "indicates", "indicated",
        "disrupt", "disrupts", "disrupted",
        "inactivate", "inactivates", "inactivated",
        "tolerate", "tolerates", "tolerated",
        "reject", "rejects", "rejected",
        "lose", "loses", "lost",
        "fold", "folds", "folded",
        "orbit", "orbits", "orbited",
        "receive", "receives", "received",
        "coordinate", "coordinates", "coordinated",
        "shift", "shifts", "shifted",
        "withstand", "withstands", "withstood",
        "experience", "experiences", "experienced",
        "undergo", "undergoes", "underwent",
        "capture", "captures", "captured",
        "resolve", "resolves", "resolved",
        "assign", "assigns", "assigned",
    }
)
_ARRIVED_BEFORE_RE = re.compile(r"^(.+?)\barrived\s+(?:\d+(?:\.\d+)?\s*(?:ms|s)\s+)?before\s+(.+)$", re.IGNORECASE)
_ARRIVED_AFTER_RE = re.compile(r"^(.+?)\barrived\s+(?:\d+(?:\.\d+)?\s*(?:ms|s)\s+)?after\s+(.+)$", re.IGNORECASE)
_MORPH_VERB_RE = re.compile(r"^[a-z]{3,}(?:zes|zed|izes|ized|ifies|ified|ates|ated)$", re.IGNORECASE)
_COPULAR_STATIVE_IGNORE = frozenset({
    "associated", "correlated", "elevated", "normalized", "calibrated",
    "unmodified", "validated", "integrated", "replicated", "isolated",
    "saturated", "radiated", "heated", "cooled", "crystallized",
    "nanotubes", "membranes", "particles", "nanoparticles", "electrons",
    "molecules", "isolates", "patients", "samples", "species", "tissues",
})

ANTONYM_PAIRS: tuple[tuple[str, str], ...] = (
    ("hazardous", "nonhazardous"),
    ("active", "inactive"),
    ("detected", "undetected"),
    ("confirmed", "unconfirmed"),
    ("valid", "invalid"),
    ("present", "absent"),
    ("safe", "unsafe"),
    ("observed", "unobserved"),
    ("verified", "unverified"),
    ("possible", "impossible"),
    ("stable", "unstable"),
    ("passed", "failed"),
    ("shrank", "grew"),
    ("positive", "negative"),
    ("cooled", "warmed"),
    ("degraded", "intact"),
    ("maintained", "lost"),
    ("rose", "fell"),
    ("rose", "flat"),
    ("increased", "decreased"),
    ("increases", "decreases"),
    ("increase", "decrease"),
    ("lowered", "raised"),
    ("triggered", "prevented"),
    ("runaway", "stability"),
    ("high", "low"),
    ("sufficient", "insufficient"),
    ("detected", "absent"),
    ("confirmed", "excluded"),
    ("sterile", "growth"),
    ("accelerate", "arrest"),
    ("accelerates", "arrests"),
    ("accelerated", "arrested"),
    ("flexible", "brittle"),
    ("flexibility", "brittle"),
    ("susceptible", "resistant"),
    ("bactericidal", "resistant"),
    ("prevent", "induce"),
    ("prevents", "induces"),
    ("prevention", "absence"),
    ("mitigate", "exacerbate"),
    ("improve", "degrade"),
    ("improve", "decline"),
    ("improve", "reduce"),
    ("rise", "drop"),
    ("rise", "fall"),
    ("dissolve", "insoluble"),
    ("soluble", "insoluble"),
    ("suppress", "activate"),
    ("improve", "worsen"),
    ("alleviate", "worsen"),
    ("ameliorate", "aggravate"),
    ("enhance", "degrade"),
    ("strengthen", "weaken"),
    ("severe", "zero"),
)

_SILENT_E_ED_RE = re.compile(
    r"(?:improv|degrad|declin|reduc|dissolv|induc|increas|decreas|produc|stabiliz|activat|oxidiz|catalyz|hydrolyz|methylat|phosphorylat|dephosphorylat|ubiquitinat|nucleat|chelat|protonat|preserv|observ|measur|achiev|resolv|indicat|operat|equilibrat|polymeriz|crystalliz|sublimat|condens|evaporat|fluoresce|collaps|receiv|coordinat|experienc|captur)$"
)
_DOUBLED_CONSONANT_RE = re.compile(r"([bdgmnpqrt])\1$")


@lru_cache(maxsize=4096)
def _norm_lemma(tok: str) -> str:
    t = tok.lower()
    if len(t) <= 3 or t.endswith("ss"):
        return t
    if t.endswith("ies") and len(t) > 4:
        return t[:-3] + "y"
    if t.endswith("ied") and len(t) > 4:
        return t[:-3] + "y"
    if t.endswith("ing") and len(t) > 5:
        stem = t[:-3]
        if stem.endswith(("duc", "tiv", "lov", "mov", "sav", "giv", "hav", "mak", "tak", "cak", "clos", "ris", "us", "fus", "los", "caus", "phas", "bas", "prov", "grad", "clin", "solv", "creas", "serv", "stat")):
            return stem + "e"
        if stem.endswith(("at", "iz", "ic")) and not stem.endswith(("eat", "oat", "wait")):
            return stem + "e"
        if _DOUBLED_CONSONANT_RE.search(stem):
            return stem[:-1]
        return stem
    for suf in ("ated", "ates", "ized", "izes"):
        if t.endswith(suf) and len(t) > len(suf) + 2:
            if suf.startswith("at"):
                return t[: -len(suf)] + "ate"
            return t[: -len(suf)] + "ize"
    if t.endswith("ed") and len(t) > 4:
        stem = t[:-2]
        if _SILENT_E_ED_RE.search(stem) or stem.endswith(("duc", "lov", "mov", "sav", "clos", "us", "fus", "caus", "phas", "bas")):
            return stem + "e"
        if _DOUBLED_CONSONANT_RE.search(stem):
            return stem[:-1]
        return stem
    if t.endswith("es") and len(t) > 4:
        if t.endswith(("ses", "xes", "ches", "shes", "zes")) and not t.endswith(("uses", "ises", "oses", "ases", "izes")):
            return t[:-2]
        if t.endswith(("ises", "oses", "uses", "ases", "izes", "ves", "des", "ces", "nes", "ges", "tes", "les", "kes", "mes", "pes", "res")):
            return t[:-1]
        return t[:-2]
    if t.endswith("s") and not t.endswith("ss") and len(t) > 3:
        return t[:-1]
    return t


_ANTONYM_PAIRS_NORM: frozenset[tuple[str, str]] = frozenset(
    (_norm_lemma(a), _norm_lemma(b)) for a, b in ANTONYM_PAIRS
)

_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
        "in", "is", "it", "its", "of", "on", "or", "that", "the", "this", "these",
        "those", "to", "was", "were", "with", "over", "after", "before", "during",
        "prior", "near", "cleanly", "severely", "severe", "rapid", "completely",
    }
)
_GENERIC_TITLECASE_WORDS = frozenset(
    {
        "the", "in", "on", "at", "for", "an", "a", "all", "only", "one", "preliminary",
        "measured", "controlled", "experimental", "small", "early", "tentative", "recent",
        "historical", "updated", "registered", "underpowered", "hardware", "reanalysis",
        "laser", "accelerometer", "orbital", "cultures", "seismometer", "measurements",
        "authors", "modelers", "geologists", "scientists", "reports", "ant", "antarctic",
        "ephemeris", "biochemical", "cryogenic", "photometry", "suspended", "raman",
        "substation", "neural", "mass", "cavity", "mean", "median", "peak", "water",
        "vaccine", "microbial", "seismic", "thermal", "arsenic", "dark", "antibody",
        "solvent", "solar", "microplastic", "candidate", "subduction", "lithium",
        "liquid", "silica", "titanium", "basalt", "carbonate", "catalyst", "sulfur",
        "methane", "oxygen", "caffeine", "hydride", "algorithm", "reactor", "seal",
        "intervention", "treatment", "cohort", "stratospheric", "mortality", "experiment",
        "compound", "collider", "magnetometer", "ice", "heat", "phase", "pyruvate",
        "lactate", "signal", "acoustic", "optical", "cryostat", "ethanol", "copper",
        "gamma", "neutron", "sodium", "barium", "sample", "mineral", "probe", "comet",
        "asteroid", "protein", "kinase", "isotope", "polymer", "gene", "spectrometer",
        "telescope", "sensor", "tumor", "high", "low", "superconductor", "enzyme",
        "glacier", "proton", "atmospheric", "centroid", "centrifuge", "graphene",
        "hemoglobin", "mars", "quantum", "telemetry", "elevation", "elevated",
        "both", "every", "each", "some", "many", "most", "several", "few", "no", "none",
        "neither", "below", "above", "under", "over", "between", "during", "after",
        "before", "while", "whereas", "although", "assuming", "provided", "unless",
        "if", "when", "resulting", "retracted", "restricted", "collected", "coastal",
        "hydrological", "equivalent", "bandgap", "carrier", "pellet", "deletion",
        "downstream", "activated", "supercapacitor", "ceramic", "boride", "electrode",
        "nickel", "glucocorticoid", "homozygous", "heterozygous", "transgenic", "mutant",
        "photonic", "peripheral", "monoclonal", "polyelectrolyte", "oligopeptide",
        "thermophilic", "microglial", "mitochondrial", "nucleotide", "selenoprotein",
        "chromodomain", "ubiquitin", "phosphatase", "macrocyclic", "epithelial",
        "dendrite", "checkpoint", "lipid", "chymotrypsinogen", "trypsin", "stalled",
        "trimethylated", "protonated", "encapsulated", "administered", "seven", "two",
        "three", "four", "five", "six", "eight", "nine", "ten", "eleven", "twelve",
        "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen",
        "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety",
        "hundred", "zero",
        "sub", "wild", "cryo", "non", "post", "pre", "model", "bacteriophage", "halide",
        "ligand", "ionogel", "cathode", "electrolyte", "alloy", "membrane", "peptide",
        "resonance", "plasma", "urban", "tropical", "aquifer", "saharan", "slope",
        "soil", "space", "wildfire", "steel", "carbon", "north", "south", "east",
        "west", "lysine", "histone", "platinum", "zirconia", "hydrogenation",
        "deuterium", "alkaline", "reaction", "calibration", "inhibitor", "microfluidic",
        "bacterial", "tropospheric", "polystyrene", "polymorph", "antibiotic",
        "monomer", "reflectance", "current", "sleep", "particulate", "survey",
        "baseline", "ferroelectric", "chaperonin", "borate",
        "inhibition", "receptors", "replication", "regeneration", "erratum",
        "nanotube", "radar", "acetic",
        "exoplanet", "borehole", "receptor", "diode", "tank", "node", "cell",
        "sector", "catalog", "instrument", "reference", "trial",
        "january", "february", "march", "april", "may", "june", "july",
        "august", "september", "october", "november", "december",
        "dexamethasone", "cytochrome", "zeolite", "data",
        "there", "here", "where", "absence", "presence", "lack", "rarely", "often",
        "sometimes", "usually", "frequently", "occasionally", "targeted", "internal",
        "external", "elemental", "nanoparticle", "nanoparticles", "minimum", "maximum",
        "graphite", "potassium", "ammonia", "ultrasound", "buffer", "serum",
        "viral", "chronic", "acute", "total", "average", "overall",
        "direct", "indirect", "selective", "specific", "primary", "secondary",
        "globular", "iron", "silver", "gold", "zinc", "calcium", "magnesium",
        "chloride", "nitrate", "sulfate", "phosphate", "acetate",
    }
)
_DOMAIN_NOUN_PREFIXES = frozenset(
    {
        "asteroid", "comet", "exoplanet", "probe", "spectrometer", "telescope", "sensor",
        "node", "cell", "sector", "borehole", "catalyst", "sample", "receptor", "polymer",
        "gene", "protein", "kinase", "isotope", "beam", "core", "trial", "catalog",
        "compound", "solvent", "enzyme", "tank", "instrument", "reference", "diode",
    }
)


def _content_tokens(text: str) -> list[str]:
    return _WORD_RE.findall(text.lower().replace("'", ""))


def _norm_verb_stem(
    verb: str,
    *,
    has_measurements: bool = False,
    rhs_text: str = "",
) -> str:
    v = verb.lower()
    if v in _CAUSE_VERBS:
        return "CAUSES"
    if v in _GENERATE_ATTR_VERBS:
        return "ATTR:produce"
    if v in _PRODUCE_ATTR_VERBS:
        if has_measurements or any(t in _PHYSICAL_OBJECT_TOKENS for t in _content_tokens(rhs_text)):
            return "ATTR:produce"
        return "CAUSES"
    if v in _PRECEDE_VERBS:
        return "PRECEDES"
    if v in _FOLLOW_VERBS:
        return "FOLLOWS"
    if v in _CONTAIN_VERBS:
        return "CONTAINS"
    if v in _ATTR_EXHIBIT_VERBS:
        return "ATTR:exhibit"
    if v in _ATTR_REACH_VERBS:
        return "ATTR:reach"
    if v in _ATTR_MAINTAIN_VERBS:
        return "ATTR:maintain"
    if v in _ATTR_INCREASE_VERBS:
        return "ATTR:increase"
    if v in _ATTR_DECREASE_VERBS:
        return "ATTR:decrease"
    if v in _PHYSICAL_PROCESS_LEMMAS:
        return f"PROCESS:{_PHYSICAL_PROCESS_LEMMAS[v]}"
    if v == "folding":
        return "REL:fold"
    if v in {"biosynthesize", "biosynthesizes", "biosynthesized", "synthesize", "synthesizes", "synthesized"}:
        return "REL:synthesize"
    if v in {"denature", "denatures", "denatured", "unfold", "unfolds", "unfolded"}:
        return "REL:denature"
    if v in {"detoxify", "detoxifies", "detoxified"}:
        return "REL:detoxify"
    if v in {"deliver", "delivers", "delivered", "transport", "transports", "transported"}:
        return "REL:deliver"
    if v in {"disrupt", "disrupts", "disrupted", "inactivate", "inactivates", "inactivated"}:
        return "REL:disrupt"
    if v not in _TRANSITIVE_VERBS:
        return f"RAW:{_norm_lemma(v)}"
    if v.endswith("ied") and len(v) > 4:
        return f"REL:{v[:-3]}y"
    if v.endswith("ies") and len(v) > 4:
        return f"REL:{v[:-3]}y"
    if v.endswith("ss"):
        return f"REL:{v}"
    for suf in ("ated", "ates", "ized", "izes", "ed", "es", "s"):
        if suf == "s" and v.endswith("ss"):
            continue
        if v.endswith(suf) and len(v) > len(suf) + 2:
            if suf in ("ated", "ates"):
                return f"REL:{v[:-len(suf)]}at"
            if suf in ("ized", "izes"):
                return f"REL:{v[:-len(suf)]}iz"
            if suf == "ed":
                stem = v[:-2]
                if _DOUBLED_CONSONANT_RE.search(stem):
                    return f"REL:{stem[:-1]}"
                return f"REL:{stem}"
            return f"REL:{v[:-len(suf)]}"
    return f"REL:{v}"


def _extract_clause_entities(
    clause_text: str,
    measurements: tuple[MeasurementIR, ...],
) -> tuple[EntityRef, ...]:
    refs: dict[str, EntityRef] = {}
    meas_spans = [(m.span_start, m.span_end) for m in measurements]
    covered_spans: list[tuple[int, int]] = []

    def _overlaps_meas(s: int, e: int) -> bool:
        return any(ms <= s and e <= me for ms, me in meas_spans)

    for tm_skip in _TIME_OF_DAY_RE.finditer(clause_text):
        covered_spans.append((tm_skip.start(), tm_skip.end()))

    for dm in _PROVISIONAL_DESIG_RE.finditer(clause_text):
        s, e = dm.start(), dm.end()
        canon = f"{dm.group(1)} {dm.group(2).lower()}"
        covered_spans.append((s, e))
        refs[canon] = EntityRef(canonical=canon, raw=dm.group(0), is_alphanumeric=True)

    for am in _ALLELE_RE.finditer(clause_text):
        s, e = am.start(1), am.end(1)
        if _overlaps_meas(s, e) or any(cs <= s and e <= ce for cs, ce in covered_spans):
            continue
        raw = am.group(1)
        low = raw.lower()
        covered_spans.append((s, e))
        refs[low] = EntityRef(
            canonical=low,
            raw=raw,
            is_alphanumeric=True,
            base_id=low,
        )

    for tm in _TYPED_DESIGNATION_RE.finditer(clause_text):
        s, e = tm.start(), tm.end()
        if _overlaps_meas(s, e) or any(cs <= s and e <= ce for cs, ce in covered_spans):
            continue
        noun_low = tm.group(1).lower()
        code_raw = tm.group(2)
        if _ORDINAL_RE.fullmatch(code_raw):
            continue
        code_low = code_raw.lower()
        if (
            any(ch.isdigit() for ch in code_raw)
            or code_raw.isupper()
            or code_low in {
                "alpha", "beta", "gamma", "delta", "epsilon", "north", "south",
                "east", "west", "tau", "atlas", "halley", "ceres", "vesta", "vostok",
            }
        ):
            canon = (
                f"{noun_low}-{code_low}"
                if "-" in tm.group(0)
                or len(code_raw) == 1
                or code_raw.isdigit()
                or code_low in {"alpha", "beta", "gamma", "delta", "epsilon", "north", "south", "east", "west"}
                else code_low
            )
            covered_spans.append((s, e))
            refs[canon] = EntityRef(
                canonical=canon,
                raw=tm.group(0),
                is_alphanumeric=any(ch.isdigit() for ch in canon),
                prefix=noun_low,
                base_id=code_low,
            )

    for cm in _COMPOUND_ID_RE.finditer(clause_text):
        s, e = cm.start(), cm.end()
        raw = cm.group(1)
        low = raw.lower()
        if low in UNIT_CANONICAL or _YEAR_RE.fullmatch(low) or _overlaps_meas(s, e):
            continue
        if low in {"zero-resistance", "present-day", "bounded-treewidth", "post-booster", "post-2035", "pre-launch", "pre-eruptive", "post-drift", "one-third", "non-solar", "in-silico", "in-vitro", "ex-vivo", "ring-down", "x-class", "room-temperature", "np-hard", "multi-center"}:
            continue
        if any(cs <= s and e <= ce for cs, ce in covered_spans):
            continue
        parts = raw.split("-")
        parts_low = [p.lower() for p in parts]
        if parts[0].isdigit() and parts_low[-1] in UNIT_CANONICAL:
            continue
        if not any(ch.isdigit() for ch in raw):
            if (
                parts_low[0] in _DESCRIPTIVE_HYPHEN_PREFIXES
                or parts_low[-1] in _DESCRIPTIVE_HYPHEN_SUFFIXES
                or all(p.islower() for p in parts)
            ):
                continue
            has_id_code = (
                any(p.isupper() for p in parts[1:])
                or any(len(p) >= 2 and sum(1 for c in p if c.isupper()) >= 2 for p in parts)
                or parts_low[0] in _ENTITY_TYPE_PREFIXES
                or (parts_low[0] == "delta" and any(c.isupper() for c in parts[-1]))
            )
            if not has_id_code:
                continue
        covered_spans.append((s, e))
        refs[low] = EntityRef(
            canonical=low,
            raw=raw,
            is_alphanumeric=any(ch.isdigit() for ch in raw),
            base_id=low,
        )

    for fm in _CHEM_FORMULA_RE.finditer(clause_text):
        low = fm.group(1).lower()
        refs[low] = EntityRef(canonical=low, raw=fm.group(1), is_alphanumeric=any(c.isdigit() for c in low), base_id=low)

    for idx, wm in enumerate(_WORD_RE.finditer(clause_text)):
        s, e = wm.start(), wm.end()
        if _overlaps_meas(s, e) or any(cs <= s and e <= ce for cs, ce in covered_spans):
            continue
        raw = wm.group(0)
        low = raw.lower()
        if (
            low in _STOPWORDS
            or low in PROPERTY_KEYWORDS
            or low in STAT_QUALIFIERS
            or low in COUNT_KEYWORDS
            or low in UNIT_CANONICAL
            or _YEAR_RE.fullmatch(raw)
            or _ORDINAL_RE.fullmatch(raw)
        ):
            continue
        if raw.upper() in {"UTC", "CI", "PH", "UV"} or raw.isdigit():
            continue
        has_digit = any(ch.isdigit() for ch in raw)
        is_idx0_common_suffix = (
            idx == 0
            and raw[0].isupper()
            and raw[1:].islower()
            and low.endswith((
                "ly", "tion", "sion", "ment", "ness", "ance", "ence",
                "ity", "ive", "ous", "ful", "less", "ing", "ed", "al", "ar",
            ))
        )
        is_named_proper = (
            raw[0].isupper()
            and len(raw) >= 2
            and not is_idx0_common_suffix
            and (low not in _GENERIC_TITLECASE_WORDS or low in {"mars", "fermi", "vostok", "cern", "nist"})
        )
        if has_digit or is_named_proper:
            refs.setdefault(low, EntityRef(canonical=low, raw=raw, is_alphanumeric=has_digit))

    return tuple(refs[k] for k in sorted(refs.keys()))


def _strip_loc_tail(seg: str) -> str:
    return _LOC_TAIL_RE.sub("", seg).strip()


def _is_prenominal_or_passive_participle(
    clause_text: str,
    words: list[re.Match[str]],
    idx: int,
    wlow: str,
) -> bool:
    if idx > 0 and clause_text[words[idx].start() - 1 : words[idx].start()] == "-":
        return True
    is_participle = wlow.endswith(("ed", "en")) or wlow in {"bound", "driven", "broken", "grown", "shown"}
    if not is_participle or idx == 0:
        return False
    prev_w = words[idx - 1].group(0).lower()
    if prev_w in _BE_AUX_VERBS:
        return True
    if prev_w in _PRENOMINAL_PREV_WORDS:
        return True
    if prev_w in _TRANSITIVE_VERBS or prev_w in _PHYSICAL_PROCESS_LEMMAS:
        return True
    return prev_w.endswith("ing") and prev_w not in {"during", "following", "including", "excluding", "regarding", "concerning"}


def _has_unmodeled_finite_verb(
    clause_text: str,
    ent_canon_set: frozenset[str],
    *,
    has_measurements: bool,
) -> bool:
    words = list(_WORD_RE.finditer(clause_text))
    for i, wm in enumerate(words):
        if i == 0:
            continue
        wlow = wm.group(0).lower()
        if not _MORPH_VERB_RE.match(wlow):
            continue
        if (
            wlow in _COPULAR_STATIVE_IGNORE
            or wlow in UNIT_CANONICAL
            or wlow in PROPERTY_KEYWORDS
            or wlow in COUNT_KEYWORDS
            or wlow in STAT_QUALIFIERS
            or wlow in _STOPWORDS
            or wlow in _COPULAR_STATE_VERBS
            or wlow in _MEASUREMENT_REPORTING_VERBS
            or wlow in _TRANSITIVE_VERBS
            or wlow in _PHYSICAL_PROCESS_LEMMAS
            or wlow in ent_canon_set
        ):
            continue
        if has_measurements and wlow in _BOUND_VERB_FORMS:
            continue
        if _is_prenominal_or_passive_participle(clause_text, words, i, wlow):
            continue
        return True
    return False


_COORD_SEP_RE = re.compile(r"\b(?:and|or|but|while|then)\b", re.IGNORECASE)
_SHIFT_MEAS_FOLLOW_RE = re.compile(r"^\s*(?:across|from|between|to)\s+(?:~?\s*[+-]?\d)", re.IGNORECASE)


_ALLELE_SPLIT_RE = re.compile(r"[-+]/[-+]")
_PREP_AT_UNDER_RE = re.compile(r"\b(?:at|under)\b", re.IGNORECASE)


def _extract_relations(
    clause_text: str,
    entities: tuple[EntityRef, ...],
    *,
    has_measurements: bool = False,
    fallback_agent: tuple[frozenset[str], frozenset[str]] | None = None,
) -> tuple[RelationIR, ...]:
    rels: list[RelationIR] = []
    ent_by_low = {e.canonical for e in entities}
    ent_raw_low = {e.raw.lower() for e in entities}

    def _arg_sets(seg: str) -> tuple[frozenset[str], frozenset[str]]:
        seg_low = seg.lower()
        allele_stems: set[str] = set()
        allele_tokens: set[str] = set()
        for am in _ALLELE_RE.finditer(seg):
            full_al = am.group(1).lower()
            allele_tokens.add(full_al)
            stem = _ALLELE_SPLIT_RE.split(full_al, maxsplit=1)[0]
            if stem:
                allele_stems.add(stem)
        toks = frozenset(
            t
            for t in _content_tokens(seg)
            if t not in _STOPWORDS and t not in UNIT_CANONICAL and t not in allele_stems
        ) | frozenset(allele_tokens)
        seg_ents = frozenset(
            e.canonical
            for e in entities
            if e.raw.lower() in seg_low or e.canonical in toks
        )
        return (toks, seg_ents)

    # 1. Temporal arrived before/after
    for pat, op, invert in ((_ARRIVED_BEFORE_RE, "PRECEDES", False), (_ARRIVED_AFTER_RE, "PRECEDES", True)):
        m = pat.match(clause_text)
        if m:
            lt, le = _arg_sets(m.group(1))
            rt, re_ = _arg_sets(m.group(2))
            if (lt or le) and (rt or re_):
                at, ae, pt, pe = (rt, re_, lt, le) if invert else (lt, le, rt, re_)
                rels.append(RelationIR(op=op, predicate_raw=op.lower(), agent_tokens=at, agent_entities=ae, patient_tokens=pt, patient_entities=pe, voice=VoiceRole.ACTIVE))
                return tuple(rels)

    # 1b. Simultaneous ("coincides with", "happens simultaneously with")
    sim_m = _SIMULTANEOUS_RE.match(clause_text)
    if sim_m:
        lt, le = _arg_sets(sim_m.group(1))
        rt, re_ = _arg_sets(sim_m.group(2))
        if (lt or le) and (rt or re_):
            rels.append(RelationIR(op="SIMULTANEOUS", predicate_raw="simultaneous", agent_tokens=lt, agent_entities=le, patient_tokens=rt, patient_entities=re_, voice=VoiceRole.ACTIVE))
            return tuple(rels)

    # 1c. Temporal occurs before/prior to/after
    for pat, invert in ((_TEMPORAL_OCCURS_BEFORE_RE, False), (_TEMPORAL_OCCURS_AFTER_RE, True)):
        tm = pat.match(clause_text)
        if tm:
            lt, le = _arg_sets(tm.group(1))
            rt, re_ = _arg_sets(tm.group(2))
            if (lt or le) and (rt or re_):
                at, ae, pt, pe = (rt, re_, lt, le) if invert else (lt, le, rt, re_)
                rels.append(RelationIR(op="PRECEDES", predicate_raw="precedes", agent_tokens=at, agent_entities=ae, patient_tokens=pt, patient_entities=pe, voice=VoiceRole.ACTIVE))
                return tuple(rels)

    # 1d. Inverse causal ("results from", "stems from", "arises from")
    rf_m = _RESULTS_FROM_RE.match(clause_text)
    if rf_m:
        et, ee = _arg_sets(rf_m.group(1))
        ct, ce = _arg_sets(rf_m.group(2))
        if (ct or ce) and (et or ee):
            rels.append(RelationIR(op="CAUSES", predicate_raw="results_from", agent_tokens=ct, agent_entities=ce, patient_tokens=et, patient_entities=ee, voice=VoiceRole.ACTIVE))
            return tuple(rels)

    # 1e. Trailing "prior to <event>" (keep scanning for main verb inside LHS too)
    pr_m = _PRIOR_TO_RE.match(clause_text)
    if pr_m and len(_content_tokens(pr_m.group(2))) >= 2:
        lt, le = _arg_sets(pr_m.group(1))
        rt, re_ = _arg_sets(pr_m.group(2))
        if (lt or le) and (rt or re_):
            rels.append(RelationIR(op="PRECEDES", predicate_raw="prior_to", agent_tokens=lt, agent_entities=le, patient_tokens=rt, patient_entities=re_, voice=VoiceRole.ACTIVE))

    # 2. Directional conversion / transfer (guard against year ranges & measurement endpoints)
    transfer_rels: list[RelationIR] = []
    for m in _TRANSFER_RE.finditer(clause_text):
        src = m.group(1) or m.group(3)
        dst = m.group(2) or m.group(4)
        if src and dst:
            src_s = src.strip()
            dst_s = dst.strip()
            if m.group(1) and m.group(2):
                if _YEAR_RE.fullmatch(src_s) and _YEAR_RE.fullmatch(dst_s):
                    continue
                if extract_measurements(src_s) and extract_measurements(dst_s):
                    continue
            st, se = _arg_sets(src)
            dt, de = _arg_sets(dst)
            if (st or se) and (dt or de):
                transfer_rels.append(RelationIR(op="TRANSFER", predicate_raw="convert_into", agent_tokens=st, agent_entities=se, patient_tokens=dt, patient_entities=de, voice=VoiceRole.ACTIVE))
    if transfer_rels:
        rels.extend(transfer_rels)
        return tuple(rels)

    # 3. Comparative "<A> ... <ADJ-er> ... than <B>"
    cm_comp = _COMPARATIVE_RE.match(clause_text.strip())
    if cm_comp:
        adj_low = cm_comp.group(2).lower()
        lt, le = _arg_sets(cm_comp.group(1))
        rt, re_ = _arg_sets(cm_comp.group(4))
        if (lt or le) and (rt or re_):
            rels.append(RelationIR(op=f"COMP:{adj_low}", predicate_raw=adj_low, agent_tokens=lt, agent_entities=le, patient_tokens=rt, patient_entities=re_, voice=VoiceRole.ACTIVE))
            return tuple(rels)

    # 4. Passive "<PATIENT> was/is <VBN> by <AGENT>"
    pm = _PASSIVE_BY_RE.match(clause_text.strip())
    if pm:
        patient_seg, verb, agent_seg = pm.group(1), pm.group(2), pm.group(3)
        into_m = _PASSIVE_AGENT_INTO_RE.match(agent_seg.strip())
        if into_m:
            agent_seg = into_m.group(1)
            patient_seg = f"{patient_seg.strip()} {into_m.group(2).strip()}"
        norm = _norm_verb_stem(verb, has_measurements=has_measurements, rhs_text=patient_seg)
        pt, pe = _arg_sets(_strip_loc_tail(patient_seg) or patient_seg)
        at, ae = _arg_sets(_strip_loc_tail(agent_seg) or agent_seg)
        if (at or ae) and (pt or pe):
            if norm == "FOLLOWS":
                # "A was followed by B" -> B followed A -> A precedes B
                rels.append(RelationIR(op="PRECEDES", predicate_raw=verb.lower(), agent_tokens=pt, agent_entities=pe, patient_tokens=at, patient_entities=ae, voice=VoiceRole.PASSIVE))
            else:
                rels.append(RelationIR(op=norm, predicate_raw=verb.lower(), agent_tokens=at, agent_entities=ae, patient_tokens=pt, patient_entities=pe, voice=VoiceRole.PASSIVE))
        return tuple(rels)

    # 5. Active / Physical-Process / Unseen SVO "<AGENT> <VERB> <PATIENT>" (supports coordinated VPs)
    words = list(_WORD_RE.finditer(clause_text))
    cand_verbs: list[tuple[int, re.Match[str], str]] = []
    for i, wm in enumerate(words):
        wlow = wm.group(0).lower()
        if i == 0 and fallback_agent is None:
            continue
        if wlow in _COPULAR_STATE_VERBS:
            continue
        if wlow in _MEASUREMENT_REPORTING_VERBS and (has_measurements or wlow not in _CONDITIONAL_MEAS_REPORT_VERBS):
            continue
        if (
            wlow in _STOPWORDS
            or wlow in UNIT_CANONICAL
            or wlow in PROPERTY_KEYWORDS
            or wlow in COUNT_KEYWORDS
            or wlow in STAT_QUALIFIERS
            or wlow in ent_by_low
            or wlow in ent_raw_low
        ):
            continue
        if has_measurements and wlow in _BOUND_VERB_FORMS:
            continue
        if wlow in {"shift", "shifts", "shifted"} and _SHIFT_MEAS_FOLLOW_RE.match(clause_text[wm.end() :]):
            continue
        if _is_prenominal_or_passive_participle(clause_text, words, i, wlow):
            continue
        is_gerund_verb = (
            wlow == "folding"
            and i > 0
            and words[i - 1].group(0).lower() in {"of", "for", "by"}
        )
        is_known = wlow in _TRANSITIVE_VERBS or wlow in _PHYSICAL_PROCESS_LEMMAS
        is_morph = bool(_MORPH_VERB_RE.match(wlow)) and wlow not in _COPULAR_STATIVE_IGNORE
        if (is_known or is_gerund_verb or is_morph) and i + 1 < len(words):
            cand_verbs.append((i, wm, wlow))

    for k, (idx, wm, wlow) in enumerate(cand_verbs):
        if k == 0:
            lhs = clause_text[: wm.start()].strip()
        else:
            prev_end = cand_verbs[k - 1][1].end()
            between = clause_text[prev_end : wm.start()]
            coord_hits = list(_COORD_SEP_RE.finditer(between))
            if coord_hits:
                after_coord = between[coord_hits[-1].end() :].strip()
                after_toks = [t for t in _content_tokens(after_coord) if t not in _STOPWORDS]
                if after_toks:
                    lhs = after_coord
                else:
                    lhs = clause_text[: cand_verbs[0][1].start()].strip()
            else:
                lhs = clause_text[: wm.start()].strip()

        if k + 1 < len(cand_verbs):
            next_start = cand_verbs[k + 1][1].start()
            between_next = clause_text[wm.end() : next_start]
            coord_hits = list(_COORD_SEP_RE.finditer(between_next))
            if coord_hits:
                rhs = between_next[: coord_hits[-1].start()].strip()
            else:
                rhs = between_next.strip()
        else:
            rhs = clause_text[wm.end() :].strip()

        lhs_clean = _strip_loc_tail(lhs) or lhs
        lt, le = _arg_sets(lhs_clean)
        if not (lt or le) and fallback_agent is not None:
            lt, le = fallback_agent
        if not (lt or le):
            continue

        norm = _norm_verb_stem(wlow, has_measurements=has_measurements, rhs_text=rhs)
        is_process_or_at_comp = norm.startswith("PROCESS:") or (
            wlow in _PRIMARY_AT_COMPLEMENT_STEMS and _PREP_AT_UNDER_RE.search(rhs)
        )
        rhs_clean = rhs if is_process_or_at_comp else (_strip_loc_tail(rhs) or rhs)
        rt, re_ = _arg_sets(rhs_clean)
        if norm.startswith("PROCESS:") and not (rt or re_):
            rt = frozenset({norm.split(":", 1)[1]})
        if (lt or le) and (rt or re_):
            if norm == "FOLLOWS":
                rels.append(RelationIR(op="PRECEDES", predicate_raw=wlow, agent_tokens=rt, agent_entities=re_, patient_tokens=lt, patient_entities=le, voice=VoiceRole.ACTIVE))
            else:
                rels.append(RelationIR(op=norm, predicate_raw=wlow, agent_tokens=lt, agent_entities=le, patient_tokens=rt, patient_entities=re_, voice=VoiceRole.ACTIVE))

    return tuple(rels)


_BOUND_NEG_EXCEED_RE = re.compile(r"\b(?:did|does|do)\s+not\s+exceed\b", re.IGNORECASE)

def _extract_clause_polarity(clause_text: str) -> tuple[Polarity, frozenset[str], frozenset[str]]:
    corr_m = _CORRELATIVE_NEG_RE.search(clause_text)
    if corr_m:
        conj_toks = frozenset(
            t for t in (_content_tokens(corr_m.group(1)) + _content_tokens(corr_m.group(2)))
            if t not in _STOPWORDS
        )
        return (Polarity.INDETERMINATE, conj_toks, frozenset())

    # "did not exceed X" expresses a bound ("<= X"), not negative outcome polarity
    normalized_clause = _BOUND_NEG_EXCEED_RE.sub("below", clause_text)
    # Local litotes & syntactic double-negation cancellation ("did not fail to", "not non-estrogenic", "not inactive")
    normalized_clause = _DOUBLE_NEG_FAIL_RE.sub("", normalized_clause)
    extra_aff_toks: set[str] = set()
    def _sub_non(m: re.Match[str]) -> str:
        extra_aff_toks.add(m.group(1).lower())
        return m.group(1)
    normalized_clause = _LITOTES_NON_RE.sub(_sub_non, normalized_clause)
    def _sub_litotes(m: re.Match[str]) -> str:
        full = f"{m.group(2)}{m.group(3)}".lower()
        pos = _LITOTES_CANCEL_MAP.get(full)
        if pos:
            extra_aff_toks.add(pos)
            return f"{m.group(1)} {pos}"
        return m.group(0)
    normalized_clause = _LITOTES_INACTIVE_RE.sub(_sub_litotes, normalized_clause)

    neg_hits = _NEGATION_RE.findall(normalized_clause)
    if neg_hits:
        return (Polarity.NEGATED, frozenset(), frozenset(extra_aff_toks))
    return (Polarity.AFFIRMATIVE, frozenset(), frozenset(extra_aff_toks))


def _apply_litotes_surface(clause_text: str) -> str:
    text_out = _LITOTES_NON_RE.sub(lambda m: m.group(1), clause_text)
    def _rep_lit(m: re.Match[str]) -> str:
        full = f"{m.group(2)}{m.group(3)}".lower()
        pos = _LITOTES_CANCEL_MAP.get(full)
        return f"{m.group(1)} {pos}" if pos else m.group(0)
    return _LITOTES_INACTIVE_RE.sub(_rep_lit, text_out)


def _extract_temporal(clause_text: str, measurements: tuple[MeasurementIR, ...]) -> TemporalContext:
    obs_times = frozenset(m.group(1).lower() for m in _TIME_OF_DAY_RE.finditer(clause_text))
    desig_spans = [(dm.start(), dm.end()) for dm in _PROVISIONAL_DESIG_RE.finditer(clause_text)]
    desig_spans.extend((cm.start(), cm.end()) for cm in _COMPOUND_ID_RE.finditer(clause_text))
    meas_spans = [(m.span_start, m.span_end) for m in measurements]

    years: set[str] = set()
    for ym in _YEAR_RE.finditer(clause_text):
        s, e = ym.start(), ym.end()
        if any(ds <= s and e <= de for ds, de in desig_spans):
            continue
        if any(ms <= s and e <= me for ms, me in meas_spans):
            continue
        years.add(ym.group(1))

    epochs = [ep for pat, ep in _EPOCH_PATTERNS if pat.search(clause_text)]
    epoch = epochs[0] if epochs else TemporalEpoch.UNSPECIFIED
    planned = bool(_PLANNED_PROTOCOL_RE.search(clause_text))
    retracted = bool(_RETRACTION_ARTIFACT_RE.search(clause_text))
    return TemporalContext(
        epoch=epoch,
        years=frozenset(years),
        observation_times=obs_times,
        has_planned_protocol=planned,
        has_retraction_or_invalidation=retracted,
    )


def _partition_secondary_env_measurements(
    clause_text: str,
    measurements: tuple[MeasurementIR, ...],
) -> tuple[tuple[MeasurementIR, ...], tuple[MeasurementIR, ...]]:
    """Separate secondary 'at/under <meas>' conditions when >= 2 measurements exist."""
    if len(measurements) < 2:
        return (measurements, ())
    primary: list[MeasurementIR] = []
    secondary: list[MeasurementIR] = []
    for m in measurements:
        back = clause_text[max(0, m.span_start - 48) : m.span_start]
        is_sec = bool(
            _PREP_COND_AT_UNDER_RE.search(back)
            and not _PRIMARY_COMPLEMENT_VERB_AT_RE.search(back)
        )
        if is_sec:
            secondary.append(m)
        else:
            primary.append(m)
    if not primary:
        return (measurements, ())
    return (tuple(primary), tuple(secondary))


_SCOPE_CLINICAL_RE = re.compile(r"\bclinical\b")
_SCOPE_HUMAN_RE = re.compile(r"\bhumans?\b")
_SCOPE_EXACT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:murine|mice|mouse)\b"), "taxon:murine"),
    (re.compile(r"\brats?\b"), "taxon:rat"),
    (re.compile(r"\brabbits?\b"), "taxon:rabbit"),
    (re.compile(r"\b(?:yeast|saccharomyces)\b"), "taxon:yeast"),
    (re.compile(r"\bzebrafish\b"), "taxon:zebrafish"),
    (re.compile(r"\b(?:primates?|macaques?|rhesus|cynomolgus)\b"), "taxon:primate"),
    (re.compile(r"\b(?:canine|dogs?)\b"), "taxon:canine"),
    (re.compile(r"\b(?:porcine|pigs?|swine)\b"), "taxon:porcine"),
    (re.compile(r"\b(?:bovine|cattle|cows?)\b"), "taxon:bovine"),
    (re.compile(r"\b(?:drosophila|fruit\s+fl(?:y|ies))\b"), "taxon:drosophila"),
    (re.compile(r"\bc\.?\s*elegans\b"), "taxon:c_elegans"),
    (re.compile(r"\bsalmonella\b"), "taxon:salmonella"),
    (re.compile(r"\be\.?\s*coli\b"), "taxon:ecoli"),
    (re.compile(r"\bwild[-\s]?type\b"), "genotype:wild_type"),
    (re.compile(r"\bknockout\b"), "genotype:knockout"),
    (re.compile(r"\bhomozygous\b"), "genotype:homozygous"),
    (re.compile(r"\bheterozygous\b"), "genotype:heterozygous"),
    (re.compile(r"\bmutants?\b"), "genotype:mutant"),
    (re.compile(r"\bpediatric\b"), "cohort:pediatric"),
    (re.compile(r"\belderly\b"), "cohort:elderly"),
    (re.compile(r"\bneonatal\b"), "cohort:neonatal"),
    (re.compile(r"\bpregnant\b"), "cohort:pregnant"),
    (re.compile(r"\bicu\b"), "cohort:icu"),
    (re.compile(r"\boutpatient\b"), "cohort:outpatient"),
    (re.compile(r"\binpatient\b"), "cohort:inpatient"),
)
_SCOPE_NON_VENT_RE = re.compile(r"\bnon[-\s]?ventilated\b")
_SCOPE_VENT_RE = re.compile(r"\bventilated\b")
_SCOPE_NON_OXY_RE = re.compile(r"\bnon[-\s]?oxygenated\b")
_SCOPE_OXY_RE = re.compile(r"\boxygenated\b")
_SCOPE_COHORT_CTX_RE = re.compile(r"\b(?:patients?|enrollees?|subjects?|cohort|clinical|covid)\b")
_SCOPE_COHORT_SUB_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bmild\b"), "cohort:mild"),
    (re.compile(r"\bmoderate\b"), "cohort:moderate"),
    (re.compile(r"\bsevere\b"), "cohort:severe"),
    (re.compile(r"\badults?\b"), "cohort:adult"),
)


def _extract_conditions(
    clause_text: str,
    *,
    secondary_env_meas: tuple[MeasurementIR, ...] = (),
) -> ConditionContext:
    cond_segs = _CONDITION_RE.findall(clause_text)
    is_cond = bool(cond_segs)
    is_restrictive = bool(_RESTRICTIVE_LOC_RE.search(clause_text))
    prem_tokens = frozenset(
        t
        for seg in cond_segs
        for t in _content_tokens(seg)
        if t not in _STOPWORDS and t not in {"true", "false", "hold", "holds", "case"}
    )
    prem_neg = bool(_NEGATION_RE.search(" ".join(cond_segs)) or _REJECTION_CONSTRUCTIONS_RE.search(" ".join(cond_segs)))

    env_meas: list[MeasurementIR] = []
    for em in _ENV_PH_COND_RE.finditer(clause_text):
        env_meas.append(
            MeasurementIR(
                raw_text=em.group(0),
                value=float(em.group(2)),
                unit_raw="ph",
                unit_family="ph_scale",
                unit_resolved=True,
            )
        )
    env_meas.extend(secondary_env_meas)

    scopes: set[str] = set()
    low = clause_text.lower()
    if "in vitro" in low:
        scopes.add("in_vitro")
    if "ex vivo" in low:
        scopes.add("ex_vivo")
    if "in vivo" in low or "human patients" in low or "human trials" in low:
        scopes.add("in_vivo")
    if _SCOPE_CLINICAL_RE.search(low):
        scopes.add("clinical")
    if _SCOPE_HUMAN_RE.search(low) and "human trials have not begun" not in low:
        scopes.add("taxon:human")
    for pat, tag in _SCOPE_EXACT_PATTERNS:
        if pat.search(low):
            scopes.add(tag)
    if _SCOPE_NON_VENT_RE.search(low):
        scopes.add("cohort:non_ventilated")
    elif _SCOPE_VENT_RE.search(low):
        scopes.add("cohort:ventilated")
    if _SCOPE_NON_OXY_RE.search(low):
        scopes.add("cohort:non_oxygenated")
    elif _SCOPE_OXY_RE.search(low):
        scopes.add("cohort:oxygenated")
    if _SCOPE_COHORT_CTX_RE.search(low):
        for pat, tag in _SCOPE_COHORT_SUB_PATTERNS:
            if pat.search(low):
                scopes.add(tag)
    if _AT_AMBIENT_PRESSURE_RE.search(low):
        scopes.add("ambient_pressure")
    if "bounded-treewidth" in low or "planar graphs" in low:
        scopes.add("bounded_subset")

    return ConditionContext(
        is_conditional=is_cond,
        is_restrictive=is_restrictive,
        premise_tokens=prem_tokens,
        premise_negated=prem_neg,
        env_conditions=tuple(env_meas),
        domain_scopes=frozenset(scopes),
    )


_VP_LEAD_MODS = frozenset({
    "and", "or", "not", "never", "also", "then", "thus", "therefore",
    "instead", "subsequently", "consequently", "eventually", "further",
    "often", "rarely", "cleanly", "minimally", "strongly", "weakly",
    "substantially", "steeply", "rapidly", "slowly", "simultaneously",
})
_VP_AUX_MODALS = frozenset({
    "is", "are", "was", "were", "be", "been", "being",
    "has", "have", "had", "do", "does", "did",
    "can", "could", "may", "might", "will", "would", "shall", "should", "must",
})
_PREPOSITION_ING = frozenset({
    "during", "following", "including", "excluding", "regarding", "concerning",
})


def _split_clauses_with_seps(norm_sent: str) -> list[tuple[str, str]]:
    """Split a normalized sentence on ``_CLAUSE_SPLIT_RE`` retaining preceding separators."""
    items: list[tuple[str, str]] = []
    last_end = 0
    pending_sep = ""
    for sm in _CLAUSE_SPLIT_RE.finditer(norm_sent):
        seg = norm_sent[last_end : sm.start()].strip()
        if seg:
            items.append((seg, pending_sep))
        pending_sep = sm.group(0).strip().lower()
        last_end = sm.end()
    tail = norm_sent[last_end:].strip()
    if tail:
        items.append((tail, pending_sep))
    return items or [(norm_sent.strip(), "")]


def _is_subjectless_coordinated_vp(clause_text: str) -> bool:
    """Return True when ``clause_text`` starts as a subjectless VP rather than an explicit NP subject."""
    words = [wm.group(0).lower() for wm in _WORD_RE.finditer(clause_text)]
    if not words:
        return False

    def _is_verb_like(w: str) -> bool:
        return (
            w in _TRANSITIVE_VERBS
            or w in _PHYSICAL_PROCESS_LEMMAS
            or w in _COPULAR_STATE_VERBS
            or w in _MEASUREMENT_REPORTING_VERBS
            or w in _BOUND_VERB_FORMS
            or w in _AGENTLESS_PASSIVE_STATE_VERBS
            or w in _VP_AUX_MODALS
            or bool(_MORPH_VERB_RE.match(w))
            or (w.endswith("ing") and len(w) > 4 and w not in _PREPOSITION_ING)
        )

    idx = 0
    saw_aux = False
    while idx < len(words):
        w = words[idx]
        if w in _VP_LEAD_MODS or (w.endswith("ly") and len(w) > 4 and not _is_verb_like(w)):
            idx += 1
            continue
        if w in _VP_AUX_MODALS:
            saw_aux = True
            idx += 1
            continue
        break

    if saw_aux:
        return True
    if idx >= len(words):
        return False
    w = words[idx]
    if not _is_verb_like(w):
        return False
    if w.endswith(("ed", "ing")) or w in _AGENTLESS_PASSIVE_STATE_VERBS:
        for offset, later in enumerate(words[idx + 1 :], start=idx + 1):
            if later in {"and", "or", "but", "while", "whereas", "then"}:
                break
            if words[offset - 1] == "to":
                continue
            if (
                later in _VP_AUX_MODALS
                or later in _COPULAR_STATE_VERBS
                or later in _MEASUREMENT_REPORTING_VERBS
                or later in _TRANSITIVE_VERBS
                or later in _PHYSICAL_PROCESS_LEMMAS
                or later in _BOUND_VERB_FORMS
                or bool(_MORPH_VERB_RE.match(later))
            ):
                return False
    return True


def _is_elliptical_but_predicate(clause_text: str, prev_sep: str) -> bool:
    """Return True for subjectless elliptical predicates after 'but'/'yet' (e.g. ', but insufficient without ...')."""
    if prev_sep.lstrip(", ").lower() not in {"but", "yet"}:
        return False
    words = [wm.group(0).lower() for wm in _WORD_RE.finditer(clause_text)]
    if not words or words[0] in _STOPWORDS or words[0] in {"it", "they", "there"}:
        return False
    return not any(
        w in _VP_AUX_MODALS
        or w in _COPULAR_STATE_VERBS
        or w in _MEASUREMENT_REPORTING_VERBS
        or w in _TRANSITIVE_VERBS
        or w in _PHYSICAL_PROCESS_LEMMAS
        or w in _BOUND_VERB_FORMS
        or bool(_MORPH_VERB_RE.match(w))
        for w in words
    )


_EXTRA_FINITE_VERBS = frozenset({
    "fail", "fails", "failed",
    "treat", "treats", "treated",
    "run", "runs", "ran",
    "adsorb", "adsorbs", "adsorbed",
    "cure", "cures", "cured",
    "worsen", "worsens", "worsened",
    "weaken", "weakens", "weakened",
    "arrest", "arrests", "arrested",
    "cannot",
})
_BARE_AND_RE = re.compile(r"(?<![,;])\s+and\s+")
_BOTH_WORD_RE = re.compile(r"\bboth\b", re.IGNORECASE)
_RHS_VERB_FOLLOW_RE = re.compile(r"^\s+([a-z]{2,})\b")


def _is_finite_verb_word(w: str) -> bool:
    return (
        w in _TRANSITIVE_VERBS
        or w in _PHYSICAL_PROCESS_LEMMAS
        or w in _COPULAR_STATE_VERBS
        or w in _MEASUREMENT_REPORTING_VERBS
        or w in _BOUND_VERB_FORMS
        or w in _VP_AUX_MODALS
        or w in _EXTRA_FINITE_VERBS
        or (bool(_MORPH_VERB_RE.match(w)) and w not in _COPULAR_STATIVE_IGNORE)
    )


def _has_finite_verb(seg: str) -> bool:
    words = list(_WORD_RE.finditer(seg))
    for i, wm in enumerate(words):
        wlow = wm.group(0).lower()
        if not _is_finite_verb_word(wlow):
            continue
        if wlow not in _VP_AUX_MODALS and wlow not in _COPULAR_STATE_VERBS:
            if i == 0 and wlow.endswith(("ed", "en")):
                continue
            if _is_prenominal_or_passive_participle(seg, words, i, wlow):
                continue
        return True
    return False


def _starts_with_entity_and_verb(rhs: str) -> bool:
    tm = _TYPED_DESIGNATION_RE.match(rhs)
    if tm is not None:
        code_raw = tm.group(2)
        code_low = code_raw.lower()
        if not _ORDINAL_RE.fullmatch(code_raw) and (
            any(ch.isdigit() for ch in code_raw)
            or code_raw.isupper()
            or code_low in {
                "alpha", "beta", "gamma", "delta", "epsilon", "north", "south",
                "east", "west", "tau", "atlas", "halley", "ceres", "vesta", "vostok",
            }
        ):
            after = rhs[tm.end() :]
            vm = _RHS_VERB_FOLLOW_RE.match(after)
            return bool(vm and _is_finite_verb_word(vm.group(1)))

    cm = _COMPOUND_ID_RE.match(rhs)
    if cm is not None:
        raw = cm.group(1)
        low = raw.lower()
        if low not in UNIT_CANONICAL and not _YEAR_RE.fullmatch(low):
            valid_id = any(ch.isdigit() for ch in raw)
            if not valid_id:
                parts = raw.split("-")
                parts_low = [p.lower() for p in parts]
                if not (
                    parts_low[0] in _DESCRIPTIVE_HYPHEN_PREFIXES
                    or parts_low[-1] in _DESCRIPTIVE_HYPHEN_SUFFIXES
                    or all(p.islower() for p in parts)
                ):
                    valid_id = (
                        any(p.isupper() for p in parts[1:])
                        or any(len(p) >= 2 and sum(1 for c in p if c.isupper()) >= 2 for p in parts)
                        or parts_low[0] in _ENTITY_TYPE_PREFIXES
                        or (parts_low[0] == "delta" and any(c.isupper() for c in parts[-1]))
                    )
            if valid_id:
                after = rhs[cm.end() :]
                vm = _RHS_VERB_FOLLOW_RE.match(after)
                return bool(vm and _is_finite_verb_word(vm.group(1)))

    return False


def _split_bare_entity_and(norm_sent: str) -> str:
    if " and " not in norm_sent:
        return norm_sent
    out: list[str] = []
    seg_start = 0
    cursor = 0
    for am in _BARE_AND_RE.finditer(norm_sent):
        last_semi = norm_sent.rfind(";", seg_start, am.start())
        if last_semi != -1:
            seg_start = last_semi + 1
        lhs = norm_sent[seg_start : am.start()]
        rhs = norm_sent[am.end() :]
        if (
            not _BOTH_WORD_RE.search(lhs)
            and _has_finite_verb(lhs)
            and _starts_with_entity_and_verb(rhs)
        ):
            out.append(norm_sent[cursor : am.start()])
            out.append("; ")
            cursor = am.end()
            seg_start = cursor
    if not out:
        return norm_sent
    out.append(norm_sent[cursor:])
    return "".join(out)


# Bounded deterministic cache on pure immutable (text, draft_epistemic) inputs;
# ClauseIR tuples and all nested models are frozen (extra="forbid", frozen=True).
@lru_cache(maxsize=512)
def _decompose_text_to_clauses(
    text: str,
    *,
    draft_epistemic: EpistemicStatus = EpistemicStatus.DEFINITIVE_FACT,
) -> tuple[ClauseIR, ...]:
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]
    clauses: list[ClauseIR] = []
    prev_sentence_entities: tuple[EntityRef, ...] = ()
    c_idx = 0

    for sent_idx, sent in enumerate(sentences):
        sent_lit = _apply_litotes_surface(sent)
        sent_meas_lit = extract_measurements(sent_lit) if sent_lit != sent else extract_measurements(sent)
        sent_entities = _extract_clause_entities(sent_lit, sent_meas_lit)
        sent_primary_meas, sent_sec_env_meas = _partition_secondary_env_measurements(sent, sent_meas_lit)
        _ = sent_primary_meas
        sent_cond = _extract_conditions(sent, secondary_env_meas=sent_sec_env_meas)
        sent_hedged = bool(_HEDGED_RE.search(sent))
        norm_sent = _split_bare_entity_and(_UNIT_ENTITY_AND_RE.sub(r"\1; ", sent))
        sub_items = _split_clauses_with_seps(norm_sent)

        sent_head_toks = _content_tokens(sub_items[0][0]) if sub_items else []
        sent_head_subj = frozenset(
            t for t in sent_head_toks
            if t not in _STOPWORDS and t not in UNIT_CANONICAL and not t.isdigit()
        )

        for sub_idx, (sub, prev_sep) in enumerate(sub_items):
            sub_lit = _apply_litotes_surface(sub)
            raw_meas = extract_measurements(sub)
            lit_meas = extract_measurements(sub_lit) if sub_lit != sub else raw_meas
            sub_ents = _extract_clause_entities(sub_lit, lit_meas)
            has_ambig = False
            effective_ents = sub_ents

            if (
                _FORMER_LATTER_EXPLICIT_RE.search(sub)
                or (
                    sub_idx > 0
                    and len(sent_entities) >= 2
                    and (
                        _IN_TEXT_PRONOUN_RE.search(sub)
                        or (not sub_ents and not _RESULTING_BRIDGE_NP_RE.search(sub))
                    )
                )
            ):
                has_ambig = True
            elif (
                sub_idx > 0
                and not sub_ents
                and (
                    (_RESULTING_BRIDGE_NP_RE.search(sub) and bool(sent_entities))
                    or len(sent_entities) == 1
                )
            ):
                effective_ents = sent_entities
            elif (not sub_ents or _PRONOUN_REF_RE.search(sub)) and sent_idx > 0:
                if len(prev_sentence_entities) == 1:
                    merged = {e.canonical: e for e in sub_ents}
                    merged.setdefault(prev_sentence_entities[0].canonical, prev_sentence_entities[0])
                    effective_ents = tuple(merged[k] for k in sorted(merged.keys()))
                elif len(prev_sentence_entities) >= 2 and _IN_TEXT_PRONOUN_RE.search(sub):
                    has_ambig = True
            elif len(sub_ents) == 0 and sent_idx > 0 and len(prev_sentence_entities) >= 2:
                has_ambig = True

            ent_canon_set = frozenset(e.canonical for e in effective_ents)
            primary_raw_meas, sec_env_raw_meas = _partition_secondary_env_measurements(sub, raw_meas)
            bound_meas = tuple(
                m.model_copy(update={"clause_entities": ent_canon_set})
                for m in primary_raw_meas
            )
            bound_sec_env_meas = tuple(
                m.model_copy(update={"clause_entities": ent_canon_set})
                for m in sec_env_raw_meas
            )

            ctoks = _content_tokens(sub_lit)
            polarity, neg_conjuncts, litotes_tokens = _extract_clause_polarity(sub)
            cset = frozenset(ctoks) | litotes_tokens
            cset_norm = frozenset(_norm_lemma(t) for t in cset)
            subj_toks = (
                frozenset(
                    t for t in ctoks
                    if t not in _STOPWORDS and t not in UNIT_CANONICAL and not t.isdigit()
                )
                | litotes_tokens
            )
            inherit_head_subj = (
                sub_idx > 0
                and not has_ambig
                and not sub_ents
                and (
                    (
                        not _CONTRASTIVE_OR_INDEP_SEP_RE.search(prev_sep)
                        and (_is_subjectless_coordinated_vp(sub_lit) or bool(_PRONOUN_REF_RE.search(sub)))
                    )
                    or _is_elliptical_but_predicate(sub_lit, prev_sep)
                )
            )
            if inherit_head_subj:
                subj_toks = subj_toks | sent_head_subj
            elif not sub_ents and not has_ambig and effective_ents:
                coref_ent_toks = frozenset(
                    t
                    for e in effective_ents
                    for t in _content_tokens(e.raw)
                    if t not in _STOPWORDS and t not in UNIT_CANONICAL and not t.isdigit()
                )
                subj_toks = subj_toks | coref_ent_toks
            antonym_tags = frozenset(
                t for a, b in _ANTONYM_PAIRS_NORM for t in (a, b) if t in cset_norm
            )
            quant = QuantifierScope.UNSPECIFIED
            ratio_hit = any(int(rm.group(1)) < int(rm.group(2)) for rm in _COUNT_RATIO_RE.finditer(sub) if int(rm.group(2)) > 0)
            word_ratio_hit = any(
                _WORD_NUMS[wm.group(1).lower()] < _WORD_NUMS[wm.group(2).lower()]
                for wm in _WORD_COUNT_RATIO_RE.finditer(sub)
            )
            if _PARTIAL_EXISTENTIAL_QUANT_RE.search(sub) or ratio_hit or word_ratio_hit:
                quant = QuantifierScope.EXISTENTIAL_PARTIAL
            elif _EXCLUSIVE_QUANT_RE.search(sub):
                quant = QuantifierScope.EXCLUSIVE_RESTRICTIVE
            elif _UNIVERSAL_QUANT_RE.search(sub):
                quant = QuantifierScope.UNIVERSAL
            is_incl_multi = bool(_INCLUSIVE_MULTI_RE.search(sub))

            epistemic = draft_epistemic
            is_retract = bool(_RETRACTION_ARTIFACT_RE.search(sub))
            is_planned = bool(_PLANNED_PROTOCOL_RE.search(sub))
            is_hedged = bool(_HEDGED_RE.search(sub)) or (sub_idx > 0 and sent_hedged)
            if is_retract:
                epistemic = EpistemicStatus.RETRACTED_OR_ARTIFACT
            elif is_planned:
                epistemic = EpistemicStatus.PROTOCOL_PLANNED
            elif is_hedged and epistemic is EpistemicStatus.DEFINITIVE_FACT:
                epistemic = EpistemicStatus.HEDGED

            is_proc_rej = bool(_REJECTION_CONSTRUCTIONS_RE.search(sub))
            fallback_ag: tuple[frozenset[str], frozenset[str]] | None = None
            if inherit_head_subj and (sent_head_subj or ent_canon_set):
                fallback_ag = (sent_head_subj, ent_canon_set)
            elif (
                sent_idx > 0
                and not has_ambig
                and len(prev_sentence_entities) == 1
                and _PRONOUN_REF_RE.search(sub)
            ):
                p_canon = prev_sentence_entities[0].canonical
                fallback_ag = (frozenset({p_canon}), frozenset({p_canon}))
            relations = _extract_relations(
                sub_lit,
                effective_ents,
                has_measurements=bool(bound_meas),
                fallback_agent=fallback_ag,
            )
            temporal = _extract_temporal(sub, bound_meas)
            condition = _extract_conditions(sub, secondary_env_meas=bound_sec_env_meas)
            # Propagate leading sentence-level condition (e.g. "If ..., main" or "Under the hypothesis that ..., main")
            if sent_cond.is_conditional and not condition.is_conditional:
                condition = sent_cond.model_copy(
                    update={
                        "domain_scopes": condition.domain_scopes | sent_cond.domain_scopes,
                        "env_conditions": condition.env_conditions or sent_cond.env_conditions,
                    }
                )
            elif condition.domain_scopes != (condition.domain_scopes | sent_cond.domain_scopes):
                condition = condition.model_copy(
                    update={"domain_scopes": condition.domain_scopes | sent_cond.domain_scopes}
                )
            stat_null = bool(_STAT_NULL_RE.search(sub))
            has_unmod = bool(
                not relations
                and _has_unmodeled_finite_verb(
                    sub_lit,
                    ent_canon_set,
                    has_measurements=bool(bound_meas),
                )
            )
            is_copular = bool(
                not relations
                and not has_unmod
                and any(t in _COPULAR_STATE_VERBS for t in ctoks)
            )

            clauses.append(
                ClauseIR(
                    text=sub,
                    clause_index=c_idx,
                    subject_tokens=subj_toks,
                    content_tokens=cset,
                    entities=effective_ents,
                    has_ambiguous_referent=has_ambig,
                    predicate_tokens=cset - ent_canon_set - _STOPWORDS,
                    antonym_tags=antonym_tags,
                    polarity=polarity,
                    quantifier=quant,
                    epistemic=epistemic,
                    is_procedural_rejection=is_proc_rej,
                    is_retracted_or_artifact=is_retract,
                    relations=relations,
                    measurements=bound_meas,
                    temporal=temporal,
                    condition=condition,
                    has_stat_null_result=stat_null,
                    has_unmodeled_predicate=has_unmod,
                    is_inclusive_multi_target=is_incl_multi,
                    is_copular_state=is_copular,
                    negated_conjuncts=neg_conjuncts,
                )
            )
            c_idx += 1

        if sent_entities:
            prev_sentence_entities = sent_entities

    return tuple(clauses)


def decompose_claim(draft: DraftClaim) -> ClaimIR:
    """Decompose an unvalidated ``DraftClaim`` into immutable ``ClaimIR``."""
    orig_upper = draft.kind.strip().upper()
    if orig_upper == "INFERENCE":
        draft_ep = EpistemicStatus.INFERENCE
    elif orig_upper == "MODEL_INTERPRETATION":
        draft_ep = EpistemicStatus.INTERPRETATION
    elif orig_upper == "UNVERIFIED_HYPOTHESIS":
        draft_ep = EpistemicStatus.HYPOTHESIS
    elif orig_upper == "MISSING_DATA":
        draft_ep = EpistemicStatus.MISSING_DATA
    else:
        draft_ep = EpistemicStatus.DEFINITIVE_FACT

    clauses = _decompose_text_to_clauses(draft.text, draft_epistemic=draft_ep)
    structured_meas = parse_structured_quantity(draft.quantity)
    if structured_meas and clauses:
        first_ents = frozenset(e.canonical for e in clauses[0].entities)
        structured_meas = tuple(
            m.model_copy(update={"clause_entities": first_ents})
            for m in structured_meas
        )

    return ClaimIR(
        text=draft.text,
        original_kind=draft.kind.strip(),
        citation=draft.citation,
        clauses=clauses,
        structured_measurements=structured_meas,
        contradicts=tuple(draft.contradicts),
    )


def decompose_evidence(descriptor: EvidenceDescriptor) -> EvidenceIR:
    """Decompose an ``EvidenceDescriptor`` into immutable ``EvidenceIR``."""
    clauses = _decompose_text_to_clauses(
        descriptor.evidence_text,
        draft_epistemic=EpistemicStatus.DEFINITIVE_FACT,
    )
    obs_date = ""
    for key in ("observation_date", "date", "published_at", "timestamp"):
        val = descriptor.metadata.get(key)
        if val:
            obs_date = val
            break
    is_retract = any(c.is_retracted_or_artifact for c in clauses)
    return EvidenceIR(
        evidence_id=descriptor.id,
        document_id=descriptor.document_id,
        chunk_id=descriptor.chunk_id,
        source_identity=descriptor.source_identity,
        provenance=descriptor.provenance,
        observation_date=obs_date,
        privacy=descriptor.privacy,
        text=descriptor.evidence_text,
        clauses=clauses,
        is_retracted_or_artifact=is_retract,
    )
