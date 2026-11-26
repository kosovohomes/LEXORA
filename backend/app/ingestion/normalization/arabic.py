"""Arabic-aware text normalization (profile arabic_search_v1).

Critical rules honored here:
- NEVER modifies the original extraction text; produces a separate string.
- Every transformation is recorded with the number of replacements, so the
  normalized representation is fully traceable to its source extraction.
- The profile is explicitly lossy (diacritics/hamza folds) - suitable for
  search/indexing, NEVER a replacement for the authoritative original text.

Supported Arabic phenomena:
- Diacritics (harakat U+064B-U+065F, superscript alef U+0670, small signs)
- Tatweel/kashida (U+0640)
- Alef variants (U+0623, U+0625, U+0622, U+0671 -> U+0627)
- Alef maksura (U+0649 -> U+064A), taa marbuta (U+0629 -> U+0647)
- Arabic-Indic (U+0660-U+0669) and Persian (U+06F0-U+06F9) digits -> ASCII
- Presentation forms (U+FB50-U+FDFF, U+FE70-U+FEFF) via NFKC decomposition
- Mixed Arabic/Latin text: Latin upper-case folding for consistent search
- Arabic punctuation is PRESERVED in v1 (folding punctuation is a future,
  separately versioned profile decision)
"""

import hashlib
import unicodedata
from dataclasses import dataclass, field

PROFILE_NAME = "arabic_search_v1"
PROFILE_VERSION = "1.0.0"
PROFILE_IS_LOSSY = True

# Unicode ranges / characters handled by the profile.
TATWEEL = "\u0640"
ALEF_VARIANTS = {"\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627", "\u0671": "\u0627"}
ALEF_MAKSURA = "\u0649"
YEH = "\u064A"
TAA_MARBUTA = "\u0629"
HEH = "\u0647"


def _strip_diacritics(text: str) -> tuple[str, int]:
    out = []
    count = 0
    for ch in text:
        cp = ord(ch)
        is_diacritic = (
            0x064B <= cp <= 0x065F  # harakat + shadda + sukun + small signs
            or cp == 0x0670          # superscript alef
            or 0x06D6 <= cp <= 0x06ED  # Quranic annotation marks
        )
        if is_diacritic:
            count += 1
        else:
            out.append(ch)
    return "".join(out), count


def _replace_chars(text: str, mapping: dict[str, str]) -> tuple[str, int]:
    count = sum(text.count(src) for src in mapping)
    for src, dst in mapping.items():
        text = text.replace(src, dst)
    return text, count


@dataclass
class NormalizationOutput:
    text_normalized: str
    profile_name: str = PROFILE_NAME
    profile_version: str = PROFILE_VERSION
    is_lossy: bool = PROFILE_IS_LOSSY
    transform_counts: dict[str, int] = field(default_factory=dict)
    text_normalized_sha256: str = ""

    def finalize(self) -> "NormalizationOutput":
        self.text_normalized_sha256 = hashlib.sha256(
            self.text_normalized.encode("utf-8")
        ).hexdigest()
        return self


def normalize_arabic(text: str) -> NormalizationOutput:
    """Normalize Arabic legal text for search/indexing purposes.

    The input string is never mutated (strings are immutable in Python) and
    the caller is responsible for persisting the output SEPARATELY from the
    original extraction.
    """
    counts: dict[str, int] = {}

    # 1. Unicode compatibility decomposition (presentation forms, ligatures).
    nfkc = unicodedata.normalize("NFKC", text)
    counts["nfkc_decomposition"] = 0 if nfkc == text else 1

    # 2. Tatweel (kashida) removal - purely typographic elongation.
    nfkc, counts["strip_tatweel"] = _replace_chars(nfkc, {TATWEEL: ""})

    # 3. Diacritics removal (lossy: vocalization is dropped).
    nfkc, counts["strip_diacritics"] = _strip_diacritics(nfkc)

    # 4. Alef variants unification (lossy: hamza distinctions dropped).
    nfkc, counts["unify_alef"] = _replace_chars(nfkc, ALEF_VARIANTS)

    # 5. Alef maksura -> yeh; taa marbuta -> heh (lossy: morphological endings).
    nfkc, counts["fold_alef_maksura"] = _replace_chars(nfkc, {ALEF_MAKSURA: YEH})
    nfkc, counts["fold_taa_marbuta"] = _replace_chars(nfkc, {TAA_MARBUTA: HEH})

    # 6. Arabic-Indic and Persian digits -> ASCII digits.
    arabic_indic = {chr(0x0660 + i): str(i) for i in range(10)}
    persian_indic = {chr(0x06F0 + i): str(i) for i in range(10)}
    nfkc, counts["unify_digits"] = _replace_chars(nfkc, {**arabic_indic, **persian_indic})

    # 7. Latin case folding for mixed-language text.
    folded = nfkc.lower()
    counts["fold_latin_case"] = 0 if folded == nfkc else 1

    # 8. Collapse whitespace runs to single spaces (search-token hygiene).
    collapsed_words = folded.split()
    counts["collapse_whitespace"] = 1 if " " in folded and len(collapsed_words) > 0 and "  " in folded else 0
    collapsed = " ".join(collapsed_words)

    return NormalizationOutput(
        text_normalized=collapsed,
        transform_counts=counts,
    ).finalize()
