import pytest

from app.services.email_render import (
    DEFAULTS,
    REQUIRED,
    TEMPLATE_TYPES,
    VARIABLES,
    Branding,
    TemplateError,
    render,
    sample_values,
    validate_template,
)

BRAND = Branding(clinic_name="Bright Smile", primary_color="#0b7a6b")


def values(**extra: str) -> dict[str, str]:
    base = {name: "x" for name in set().union(*VARIABLES.values())}
    base.update(extra)
    return base


def test_every_default_template_is_valid_and_renders_with_sample_data() -> None:
    for kind in TEMPLATE_TYPES:
        subject, body = DEFAULTS[kind]
        validate_template(kind, subject, body)
        out = render(kind, subject, body, sample_values(kind, BRAND), BRAND)
        assert out.subject
        assert "{{" not in out.subject + out.text + out.html


def test_a_code_is_placed_in_the_text_and_html() -> None:
    subject, body = DEFAULTS["email_verification"]
    out = render("email_verification", subject, body, values(verification_code="482913"), BRAND)
    assert "482913" in out.text
    assert "482913" in out.html


def test_unknown_variable_is_rejected_and_named() -> None:
    with pytest.raises(TemplateError) as err:
        validate_template(
            "email_verification", "Hi", "Code {{verification_code}} {{password_hash}}"
        )
    assert err.value.unknown == ["password_hash"]


def test_a_variable_from_another_template_is_unknown_here() -> None:
    # the OTP belongs to the reset email only
    with pytest.raises(TemplateError) as err:
        validate_template("appointment_confirmation", "Hi", "Your code {{otp_code}}")
    assert err.value.unknown == ["otp_code"]


def test_the_code_variable_is_required_for_code_emails() -> None:
    assert REQUIRED["email_verification"] == ("verification_code",)
    assert REQUIRED["forgot_password"] == ("otp_code",)
    with pytest.raises(TemplateError) as err:
        validate_template("forgot_password", "Reset", "Hello {{user_name}}, no code here")
    assert err.value.missing == ["otp_code"]


def test_required_variable_may_be_in_the_subject_instead_of_the_body() -> None:
    validate_template("forgot_password", "Your code {{otp_code}}", "Hello")


def test_variables_accept_spaces_inside_the_braces() -> None:
    validate_template("email_verification", "Hi", "Code {{ verification_code }}")
    out = render(
        "email_verification",
        "Hi",
        "Code {{ verification_code }}",
        values(verification_code="111222"),
        BRAND,
    )
    assert "111222" in out.text


def test_empty_subject_or_body_is_rejected() -> None:
    with pytest.raises(TemplateError):
        validate_template("appointment_confirmation", "  ", "Body")
    with pytest.raises(TemplateError):
        validate_template("appointment_confirmation", "Subject", "  ")


def test_oversized_subject_or_body_is_rejected() -> None:
    with pytest.raises(TemplateError):
        validate_template("appointment_confirmation", "s" * 201, "Body")
    with pytest.raises(TemplateError):
        validate_template("appointment_confirmation", "Subject", "b" * 10_001)


def test_values_are_escaped_in_html_but_not_in_text() -> None:
    out = render(
        "appointment_confirmation",
        "Hi {{patient_name}}",
        "Dear {{patient_name}}",
        values(patient_name="<script>alert(1)</script>"),
        BRAND,
    )
    assert "<script>" not in out.html
    assert "&lt;script&gt;" in out.html
    assert "<script>alert(1)</script>" in out.text  # plain text is not HTML


def test_html_typed_into_the_template_is_shown_as_text_not_run() -> None:
    out = render(
        "appointment_confirmation",
        "Hi",
        "<img src=x onerror=alert(1)> and <b>bold</b>",
        values(),
        BRAND,
    )
    assert "<img" not in out.html
    assert "<b>" not in out.html
    assert "&lt;img" in out.html


def test_a_value_cannot_add_formatting_or_variables() -> None:
    out = render(
        "appointment_confirmation",
        "Hi",
        "Dear {{patient_name}} {{service_name}}",
        values(patient_name="**loud** {{service_name}}", service_name="Cleaning"),
        BRAND,
    )
    assert "<strong>loud</strong>" not in out.html
    assert "**loud** {{service_name}}" in out.text
    assert out.text.count("Cleaning") == 1


def test_a_value_cannot_break_the_subject_line() -> None:
    out = render(
        "appointment_confirmation",
        "Hello {{patient_name}}",
        "Body",
        values(patient_name="Eve\r\nBcc: victim@example.com"),
        BRAND,
    )
    assert "\n" not in out.subject
    assert "\r" not in out.subject


def test_bold_and_bullets_become_html() -> None:
    out = render(
        "appointment_confirmation",
        "Hi",
        "**Appointment Details**\n\n- Service: {{service_name}}\n- Doctor: {{specialist_name}}",
        values(service_name="Cleaning", specialist_name="Dr Rao"),
        BRAND,
    )
    assert "<strong>Appointment Details</strong>" in out.html
    assert out.html.count("<li>") == 2
    assert "<ul" in out.html
    assert "**" not in out.text  # the markers are not shown in plain text
    assert "- Service: Cleaning" in out.text


def test_a_line_whose_only_values_are_empty_is_dropped() -> None:
    out = render(
        "appointment_confirmation",
        "Hi",
        "Thanks.\n\nPhone: {{clinic_phone}}\nEmail: {{clinic_email}}\nWebsite: {{clinic_website}}",
        values(clinic_phone="", clinic_email="a@b.com", clinic_website=""),
        BRAND,
    )
    assert "Phone" not in out.text
    assert "Website" not in out.text
    assert "Email: a@b.com" in out.text


def test_a_line_with_some_values_empty_is_kept() -> None:
    out = render(
        "appointment_confirmation",
        "Hi",
        "Dr {{specialist_name}} at {{clinic_name}}",
        values(specialist_name="", clinic_name="Bright Smile"),
        BRAND,
    )
    assert "at Bright Smile" in out.text


def test_the_branded_wrapper_uses_a_valid_colour_and_ignores_a_bad_one() -> None:
    good = render("appointment_confirmation", "Hi", "Body", values(), BRAND)
    assert "#0b7a6b" in good.html
    bad = render(
        "appointment_confirmation",
        "Hi",
        "Body",
        values(),
        Branding(clinic_name="X", primary_color="red;}</style><script>"),
    )
    assert "<script>" not in bad.html
    assert "red;" not in bad.html


def test_logo_is_used_only_for_https_urls() -> None:
    https = Branding(clinic_name="X", logo_url="https://example.com/logo.png")
    assert (
        "https://example.com/logo.png"
        in render("appointment_confirmation", "Hi", "B", values(), https).html
    )
    for url in ("javascript:alert(1)", "http://example.com/x.png", 'https://e.com/"onerror="x'):
        out = render(
            "appointment_confirmation", "Hi", "B", values(), Branding(clinic_name="X", logo_url=url)
        )
        assert "<img" not in out.html, url
