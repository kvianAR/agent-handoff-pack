"""Best-effort secret redaction before storage, presentation, and provider requests."""

import json
import re

SECRET_KEY = re.compile(
    r"(?i)^(?:--)?(?:password|passwd|secret|token|api[-_]?key|client[-_]?secret|authorization)$"
)
PATTERNS = [
    (
        re.compile(
            r"-----BEGIN (?:[A-Z ]*PRIVATE KEY)-----.*?-----END (?:[A-Z ]*PRIVATE KEY)-----",
            re.DOTALL,
        ),
        "[REDACTED PRIVATE KEY]",
    ),
    (
        re.compile(
            r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{16,}|AKIA[A-Z0-9]{16})\b"
        ),
        "[REDACTED]",
    ),
    (re.compile(r"(?i)(\bbearer\s+)[A-Za-z0-9._~+/=-]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)([\w+.-]+://)[^\s/@]+:[^\s/@]+@"), r"\1[REDACTED]@"),
    (
        re.compile(
            r"""(?i)(["']?(?:password|passwd|secret|token|api[-_]?key|client[-_]?secret)["']?\s*[:=]\s*)(["'])(.*?)\2"""
        ),
        r"\1\2[REDACTED]\2",
    ),
    (
        re.compile(
            r"(?i)(\b(?:password|passwd|secret|token|api[-_]?key|client[-_]?secret)\s*[:=]\s*)(?![\"'\[])[^\s,;\"'}]+"
        ),
        r"\1[REDACTED]",
    ),
]


def redact_text(text: str) -> str:
    # Evidence may contain serialized session JSON with escaped quotes inside strings.
    if text.lstrip().startswith(("{", "[")):
        try:
            parsed = json.loads(text)
        except (ValueError, RecursionError):
            parsed = None
        if isinstance(parsed, (dict, list)):
            return json.dumps(redact_data(parsed), ensure_ascii=False)
    for pattern, replacement in PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def redact_argv(argv: list[str]) -> list[str]:
    result = []
    hide_next = False
    for value in argv:
        if hide_next:
            result.append("[REDACTED]")
            hide_next = False
        elif SECRET_KEY.fullmatch(value):
            result.append(value)
            hide_next = True
        else:
            result.append(redact_text(value))
    return result


def redact_data(data):
    if isinstance(data, str):
        return redact_text(data)
    if isinstance(data, list):
        return [redact_data(item) for item in data]
    if isinstance(data, dict):
        result = {}
        for key, value in data.items():
            if SECRET_KEY.fullmatch(key) and isinstance(value, str):
                result[key] = "[REDACTED]"
            elif key == "command" and isinstance(value, list):
                result[key] = redact_argv(value)
            else:
                result[key] = redact_data(value)
        return result
    return data
