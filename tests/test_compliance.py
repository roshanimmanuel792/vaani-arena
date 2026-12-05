from arena.compliance import COMPLIANCE_RULES, normalize_number_words, redact


def test_compliance_rule_ids():
    assert [r.id for r in COMPLIANCE_RULES] == ["C1", "C2", "C3", "C4", "C5"]


def test_redact_aadhaar_and_pan():
    assert "[AADHAAR]" in redact("my aadhaar is 1234 5678 9012 thanks")
    assert "[PAN]" in redact("PAN ABCDE1234F ok")


def test_redact_mobile_and_otp():
    assert "[MOBILE]" in redact("call me on +91 9876543210 please")
    assert "[OTP]" in redact("the OTP is 482913 now")


def test_redact_card_luhn():
    # Visa test number 4111111111111111
    assert "[CARD]" in redact("card 4111 1111 1111 1111")
    bad = redact("card 4111 1111 1111 1112")  # fails Luhn — must not become [CARD]
    assert "[CARD]" not in bad
    assert "[AADHAAR]" not in bad


def test_normalize_spoken_digits():
    assert "987" in normalize_number_words("nine eight seven")
