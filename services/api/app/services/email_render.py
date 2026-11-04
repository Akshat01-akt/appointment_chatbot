# ruff: noqa: E501  (the default email wording is prose; long lines are intended)
"""Customisable clinic emails: the allowed variables, the default wording, and a safe renderer.

A clinic edits a subject and a plain-text body with `{{variables}}`, `**bold**` and `- bullets`.
Nothing a clinic types and no value put into a variable is ever treated as HTML: the template is
escaped, and values are inserted after formatting so they cannot add markup, formatting or more
variables. Pure functions only (no database), so they are easy to test.
"""

import html
import re
from dataclasses import dataclass

TEMPLATE_TYPES = ("email_verification", "forgot_password", "appointment_confirmation")

TEMPLATE_LABELS = {
    "email_verification": "Email verification",
    "forgot_password": "Password reset",
    "appointment_confirmation": "Appointment confirmation",
}

_BRAND_VARIABLES = (
    "clinic_name",
    "clinic_phone",
    "clinic_email",
    "support_email",
    "clinic_website",
    "clinic_address",
)

VARIABLES: dict[str, tuple[str, ...]] = {
    "email_verification": ("user_name", "verification_code", "expiry_minutes", *_BRAND_VARIABLES),
    "forgot_password": ("user_name", "otp_code", "expiry_minutes", *_BRAND_VARIABLES),
    "appointment_confirmation": (
        "patient_name",
        "appointment_id",
        "service_name",
        "specialist_name",
        "appointment_date",
        "appointment_time",
        "appointment_type",
        "manage_link",
        *_BRAND_VARIABLES,
    ),
}

# Without its code a verification or reset email locks the person out, so these may not be removed.
REQUIRED: dict[str, tuple[str, ...]] = {
    "email_verification": ("verification_code",),
    "forgot_password": ("otp_code",),
    "appointment_confirmation": (),
}

SUBJECT_MAX = 200
BODY_MAX = 10_000
VALUE_MAX = 300

DEFAULTS: dict[str, tuple[str, str]] = {
    "email_verification": (
        "Verify your email - {{clinic_name}}",
        """Hello {{user_name}},

Welcome to {{clinic_name}}!

Thank you for registering with us. To complete your registration, please verify your email address using the verification code below.

**Your Email Verification Code**

{{verification_code}}

This code is valid for {{expiry_minutes}} minutes.

Once your email is verified, you can access your account and use the available services.

If you did not create this account, please ignore this email.

For assistance, contact us:

Email: {{support_email}}
Phone: {{clinic_phone}}

Thank you for choosing {{clinic_name}}.

Best Regards,
{{clinic_name}} Team
{{clinic_website}}""",
    ),
    "forgot_password": (
        "Reset your password - {{clinic_name}}",
        """Hello {{user_name}},

We received a request to reset the password associated with your {{clinic_name}} account.

Use the verification code below to reset your password:

**{{otp_code}}**

This code will expire in {{expiry_minutes}} minutes.

If you did not request a password reset, you can safely ignore this email. Your account remains secure.

For assistance, contact us at {{support_email}}.

Regards,
{{clinic_name}} Team
{{clinic_phone}}
{{clinic_website}}""",
    ),
    "appointment_confirmation": (
        "Your appointment is confirmed - {{clinic_name}}",
        """Dear {{patient_name}},

Your appointment has been successfully confirmed!

We look forward to welcoming you to {{clinic_name}}.

**Appointment Details**

- Appointment ID: {{appointment_id}}
- Patient Name: {{patient_name}}
- Service: {{service_name}}
- Specialist: {{specialist_name}}
- Appointment Date: {{appointment_date}}
- Appointment Time: {{appointment_time}}
- Appointment Type: {{appointment_type}}
- Clinic Address: {{clinic_address}}

**Important Instructions**

- Please arrive 10-15 minutes before your scheduled appointment.
- Bring any previous medical reports, prescriptions, or relevant documents.
- To see, move or cancel your appointment, use this link: {{manage_link}}

For assistance or appointment-related queries:

Phone: {{clinic_phone}}
Email: {{clinic_email}}

Thank you for choosing {{clinic_name}}.

Best Regards,
{{clinic_name}} Team
{{clinic_address}}
{{clinic_website}}""",
    ),
}

_VARIABLE = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_COLOR = re.compile(r"#[0-9a-fA-F]{6}")
_HTTPS_URL = re.compile(r"https://[^\s\"'<>\\]+")
_WHITESPACE = re.compile(r"[\s\x00-\x1f\x7f-\x9f  ]+")
_OPEN, _CLOSE = "", ""  # private-use markers that stand in for a value while formatting
_DEFAULT_COLOR = "#0b7a6b"


class TemplateError(ValueError):
    def __init__(
        self, message: str, unknown: list[str] | None = None, missing: list[str] | None = None
    ):
        super().__init__(message)
        self.unknown = unknown or []
        self.missing = missing or []


@dataclass(frozen=True)
class Branding:
    clinic_name: str
    logo_url: str | None = None
    sender_name: str | None = None
    support_email: str | None = None
    clinic_phone: str | None = None
    clinic_address: str | None = None
    clinic_website: str | None = None
    primary_color: str | None = None


@dataclass(frozen=True)
class Rendered:
    subject: str
    text: str
    html: str


def _names(*texts: str) -> list[str]:
    return [name for text in texts for name in _VARIABLE.findall(text)]


def validate_template(kind: str, subject: str, body: str) -> None:
    if kind not in VARIABLES:
        raise TemplateError("Unknown email template.")
    if not subject.strip():
        raise TemplateError("Enter a subject.")
    if not body.strip():
        raise TemplateError("Enter the email text.")
    if len(subject) > SUBJECT_MAX or len(body) > BODY_MAX:
        raise TemplateError(
            f"Keep the subject under {SUBJECT_MAX} and the text under {BODY_MAX} characters."
        )
    if _WHITESPACE.sub(" ", subject).strip() != subject.strip():
        raise TemplateError("The subject must be one line.")
    used = _names(subject, body)
    unknown = sorted({n for n in used if n not in VARIABLES[kind]})
    if unknown:
        raise TemplateError(
            "These variables are not available here: " + ", ".join(unknown), unknown=unknown
        )
    missing = [n for n in REQUIRED[kind] if n not in used]
    if missing:
        raise TemplateError("The email must include: " + ", ".join(missing), missing=missing)


def brand_values(branding: Branding) -> dict[str, str]:
    return {
        "clinic_name": branding.clinic_name,
        "clinic_phone": branding.clinic_phone or "",
        "clinic_email": branding.support_email or "",
        "support_email": branding.support_email or "",
        "clinic_website": branding.clinic_website or "",
        "clinic_address": branding.clinic_address or "",
    }


_SAMPLES = {
    "user_name": "Priya Sharma",
    "verification_code": "482913",
    "otp_code": "482913",
    "expiry_minutes": "15",
    "patient_name": "Rohan Gupta",
    "appointment_id": "A7K2-91QD",
    "service_name": "Dental Consultation",
    "specialist_name": "Dr Meera Rao",
    "appointment_date": "Monday, 9 November 2026",
    "appointment_time": "10:30 AM",
    "appointment_type": "In-person",
    "manage_link": "https://example.com/book/your-clinic/appointments",
}


def sample_values(kind: str, branding: Branding) -> dict[str, str]:
    values = {name: _SAMPLES[name] for name in VARIABLES[kind] if name in _SAMPLES}
    values.update(brand_values(branding))
    return values


def _clean(value: str) -> str:
    return _WHITESPACE.sub(" ", str(value)).strip()[:VALUE_MAX]


def _plain_line(line: str, values: dict[str, str]) -> str:
    return _VARIABLE.sub(lambda m: values.get(m[1], ""), _BOLD.sub(r"\1", line))


def _html_line(line: str, values: dict[str, str]) -> str:
    slots: list[str] = []

    def hold(match: re.Match[str]) -> str:
        slots.append(html.escape(values.get(match[1], "")))
        return f"{_OPEN}{len(slots) - 1}{_CLOSE}"

    marked = _VARIABLE.sub(hold, line)
    formatted = _BOLD.sub(r"<strong>\1</strong>", html.escape(marked))
    return re.sub(f"{_OPEN}(\\d+){_CLOSE}", lambda m: slots[int(m[1])], formatted)


def _keep(lines: list[str], values: dict[str, str]) -> list[str]:
    """Drop a line that has variables and nothing filled in (for example 'Phone: ')."""
    kept: list[str] = []
    for line in lines:
        names = _VARIABLE.findall(line)
        if names and not any(values.get(n) for n in names):
            continue
        if not line.strip() and (not kept or not kept[-1].strip()):
            continue  # no leading or doubled blank lines
        kept.append(line.rstrip())
    while kept and not kept[-1].strip():
        kept.pop()
    return kept


def _blocks(lines: list[str], values: dict[str, str]) -> str:
    out: list[str] = []
    paragraph: list[str] = []
    bullets = False

    def close() -> None:
        nonlocal paragraph, bullets
        if paragraph:
            out.append('<p style="margin:0 0 14px">' + "<br>".join(paragraph) + "</p>")
        paragraph = []
        if bullets:
            out.append("</ul>")
            bullets = False

    for line in lines:
        if not line.strip():
            close()
        elif line.lstrip().startswith("- "):
            if paragraph:
                close()
            if not bullets:
                out.append('<ul style="margin:0 0 14px;padding-left:20px">')
                bullets = True
            out.append(f"<li>{_html_line(line.lstrip()[2:], values)}</li>")
        else:
            if bullets:
                close()
            paragraph.append(_html_line(line, values))
    close()
    return "".join(out)


def _wrap(content: str, branding: Branding) -> str:
    color = (
        branding.primary_color
        if branding.primary_color and _COLOR.fullmatch(branding.primary_color)
        else _DEFAULT_COLOR
    )
    name = html.escape(branding.clinic_name)
    if branding.logo_url and _HTTPS_URL.fullmatch(branding.logo_url):
        header = f'<img src="{html.escape(branding.logo_url)}" alt="{name}" height="40" style="display:block;max-height:40px">'
    else:
        header = f'<span style="font-size:18px;font-weight:700;color:#ffffff">{name}</span>'
    return (
        '<!doctype html><html><body style="margin:0;background:#f3f6f7;padding:24px 12px">'
        '<div style="max-width:560px;margin:0 auto;background:#ffffff;border-radius:12px;overflow:hidden;'
        'font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:1.55;color:#0e2230">'
        f'<div style="background:{color};padding:16px 24px">{header}</div>'
        f'<div style="padding:24px">{content}</div></div></body></html>'
    )


def render(
    kind: str, subject: str, body: str, values: dict[str, str], branding: Branding
) -> Rendered:
    cleaned = {name: _clean(value) for name, value in values.items()}
    lines = _keep(body.replace("\r\n", "\n").replace("\r", "\n").split("\n"), cleaned)
    rendered_subject = _clean(_VARIABLE.sub(lambda m: cleaned.get(m[1], ""), subject))
    text = "\n".join(_plain_line(line, cleaned) for line in lines)
    return Rendered(rendered_subject, text, _wrap(_blocks(lines, cleaned), branding))
