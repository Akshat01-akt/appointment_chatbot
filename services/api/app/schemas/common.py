import unicodedata
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AfterValidator


def validate_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("must be a valid IANA timezone, e.g. Asia/Kolkata") from exc
    return value


def single_line(value: str) -> str:
    """Names and titles: no control or line-separator characters (blocks header injection)."""
    if any(unicodedata.category(c) in ("Cc", "Zl", "Zp") for c in value):
        raise ValueError("must be a single line without control characters")
    return value.strip()


def text_block(value: str) -> str:
    """Free text: line breaks and tabs are fine, other control characters are not."""
    if any(unicodedata.category(c) == "Cc" and c not in "\n\r\t" for c in value):
        raise ValueError("must not contain control characters")
    return value


SingleLine = Annotated[str, AfterValidator(single_line)]
TextBlock = Annotated[str, AfterValidator(text_block)]
