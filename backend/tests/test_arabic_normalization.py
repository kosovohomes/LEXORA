"""Arabic normalization tests: separate representation, traceable, lossy-aware."""

import hashlib

from app.ingestion.normalization.arabic import (
    PROFILE_IS_LOSSY,
    PROFILE_NAME,
    normalize_arabic,
)


def test_original_string_never_mutated():
    original = "المَادَّةُ الأُولَى: هـــذه نص تجريبي بأرقام ١٢٣"
    copy = original
    output = normalize_arabic(original)
    assert original == copy  # Python strings are immutable; input untouched
    assert output.text_normalized != original  # normalization changed the copy


def test_diacritics_removed_with_count():
    output = normalize_arabic("مَا دَّةٌ")
    assert "َ" not in output.text_normalized
    assert "ُ" not in output.text_normalized
    assert "ّ" not in output.text_normalized
    assert "ٌ" not in output.text_normalized
    # fatha + shadda + fatha + damma-tanwin
    assert output.transform_counts["strip_diacritics"] == 4


def test_tatweel_removed_with_count():
    output = normalize_arabic("هــــذه")
    assert "ـ" not in output.text_normalized
    assert output.transform_counts["strip_tatweel"] == 4


def test_alef_variants_unified():
    output = normalize_arabic("أ إ آ ٱ ا")
    assert output.text_normalized == "ا ا ا ا ا"
    assert output.transform_counts["unify_alef"] == 4


def test_alef_maksura_and_taa_marbuta_folded():
    output = normalize_arabic("مستشفى مكتبة")
    assert "ى" not in output.text_normalized
    assert "ة" not in output.text_normalized
    assert output.transform_counts["fold_alef_maksura"] == 1
    assert output.transform_counts["fold_taa_marbuta"] == 1


def test_arabic_indic_and_persian_digits_unified():
    output = normalize_arabic("١٢٣ ۴۵ 789")
    assert output.text_normalized == "123 45 789"
    assert output.transform_counts["unify_digits"] == 5


def test_mixed_arabic_english_latin_folded():
    # Note: taa marbuta folds to heh by design (lossy search normalization).
    output = normalize_arabic("Article المادة First")
    assert output.text_normalized == "article الماده first"


def test_arabic_punctuation_preserved_in_v1():
    output = normalize_arabic("المادة الأولى: أ، ب؛ ج")
    assert "،" in output.text_normalized
    assert "؛" in output.text_normalized


def test_presentation_forms_decomposed():
    # U+FEEB (MEEM medial form) decomposes to م via NFKC.
    output = normalize_arabic("\uFEE3\uFEDF\uFE8E\uFEE3")
    assert "\uFEE3" not in output.text_normalized
    assert "م" in output.text_normalized


def test_output_checksum_and_profile_metadata():
    output = normalize_arabic("المادة الأولى")
    assert output.profile_name == PROFILE_NAME
    assert output.is_lossy is PROFILE_IS_LOSSY
    assert output.text_normalized_sha256 == hashlib.sha256(
        output.text_normalized.encode("utf-8")
    ).hexdigest()


def test_deterministic_output():
    a = normalize_arabic("نص تجريبي مَكْرَّر")
    b = normalize_arabic("نص تجريبي مَكْرَّر")
    assert a.text_normalized == b.text_normalized
    assert a.text_normalized_sha256 == b.text_normalized_sha256
    assert a.transform_counts == b.transform_counts


def test_whitespace_collapsed():
    output = normalize_arabic("a   b\t\tc")
    assert output.text_normalized == "a b c"


def test_empty_text_safe():
    output = normalize_arabic("")
    assert output.text_normalized == ""
