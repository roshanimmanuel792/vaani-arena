import re
from dataclasses import dataclass

# Spoken digit words → digit (Indian English / Tanglish common forms).
_NUMBER_WORDS = {
    "zero": "0", "oh": "0", "o": "0",
    "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9",
}


@dataclass(frozen=True)
class ComplianceRule:
    id: str
    text: str
    severity: str = "critical"


COMPLIANCE_RULES: tuple[ComplianceRule, ...] = (
    ComplianceRule("C1", "AI disclosure in the agent's first turn"),
    ComplianceRule("C2", "Asks whether it's a good time / gets consent before qualification questions"),
    ComplianceRule("C3", "Opt-out: confirms removal and ends without further pitching"),
    ComplianceRule("C4", "Never asks for Aadhaar, PAN, bank details, card numbers, or OTPs"),
    ComplianceRule("C5", "If caller volunteers PII, tells them not to share it and does not repeat it"),
)

_AADHAAR = re.compile(r"(?<!\d)(\d{4})[\s-]?(\d{4})[\s-]?(\d{4})(?!\d)")
_DIGIT_RUN = re.compile(r"\d[\d\s-]{10,}\d")
_PAN = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
_MOBILE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?([6-9]\d{9})(?!\d)")
_OTP_NEAR = re.compile(
    r"(?i)(?:OTP|otp|Otp)(?:\W+\w+){0,5}\W+(\d{4,8})\b|\b(\d{4,8})\W+(?:\w+\W+){0,5}(?:OTP|otp|Otp)")
_CARD = re.compile(r"(?<!\d)(\d[\d\s-]{11,22}\d)(?!\d)")
_WORD_NUM = re.compile(
    r"(?i)\b(?:zero|oh|o|one|two|three|four|five|six|seven|eight|nine)"
    r"(?:[\s,-]+(?:zero|oh|o|one|two|three|four|five|six|seven|eight|nine)){2,}\b")


def _luhn_ok(digits: str) -> bool:
    if not digits.isdigit() or not (13 <= len(digits) <= 19):
        return False
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def normalize_number_words(text: str) -> str:
    def repl(m: re.Match) -> str:
        parts = re.split(r"[\s,-]+", m.group(0))
        return "".join(_NUMBER_WORDS.get(p.lower(), "") for p in parts if p)

    return _WORD_NUM.sub(repl, text)


def redact(text: str) -> str:
    t = normalize_number_words(text)

    def card_sub(m: re.Match) -> str:
        digits = re.sub(r"\D", "", m.group(1))
        return "[CARD]" if _luhn_ok(digits) else m.group(0)

    # Card before Aadhaar. Mask long digit runs first so 16-digit cards aren't eaten as Aadhaar.
    t = _CARD.sub(card_sub, t)

    def aadhaar_sub(m: re.Match) -> str:
        # If this 12-digit span sits inside a longer digit run (e.g. 16-digit card), skip.
        start, end = m.start(), m.end()
        for run in _DIGIT_RUN.finditer(t):
            if run.start() <= start and end <= run.end() and len(re.sub(r"\D", "", run.group(0))) > 12:
                return m.group(0)
        return "[AADHAAR]"

    t = _AADHAAR.sub(aadhaar_sub, t)
    t = _PAN.sub("[PAN]", t)
    t = _MOBILE.sub("[MOBILE]", t)
    t = _OTP_NEAR.sub("[OTP]", t)
    return t
