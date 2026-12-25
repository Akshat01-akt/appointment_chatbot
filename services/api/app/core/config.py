from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, RedisDsn, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated application configuration. Fails fast at startup on bad values."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "AI Receptionist API"
    environment: Literal["local", "test", "staging", "production"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    database_url: PostgresDsn
    redis_url: RedisDsn

    cors_origins: list[str] = Field(default_factory=list)
    web_base_url: str = "http://localhost:3000"

    session_cookie_name: str = "session"
    session_ttl_days: int = 14
    email_token_ttl_hours: int = 24
    password_reset_ttl_minutes: int = 60
    email_code_ttl_minutes: int = 15  # verification and password-reset codes
    email_code_max_attempts: int = 5
    invitation_ttl_days: int = 7

    auth_rate_limit_per_minute: int = 10
    login_max_failures: int = 5  # per account, across all addresses
    login_lock_seconds: int = 900
    max_json_body_bytes: int = 500_000
    max_upload_body_bytes: int = 5_100_000

    email_backend: Literal["memory", "smtp"] = "smtp"
    email_from: str = "no-reply@ai-receptionist.local"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    # A real provider (Resend: smtp.resend.com, user "resend", the API key as password) needs a
    # login and an encrypted connection: "starttls" on port 587 or "ssl" on port 465.
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_security: Literal["none", "starttls", "ssl"] = "none"
    # Encrypts clinics' own mail passwords at rest: a Fernet key (`python -c "from
    # cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`). Required outside
    # local and test; there a fixed development key is used.
    secrets_encryption_key: SecretStr | None = None

    # AI providers. "mock" needs no credentials: it answers from the knowledge base only.
    llm_provider: Literal["mock", "anthropic", "openai"] = "mock"
    anthropic_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    # Knowledge search. "hash" matches words and needs no key; "openai" matches meaning. After
    # changing it, re-index stored documents: `python -m app.reindex_knowledge`.
    embeddings_provider: Literal["hash", "openai"] = "hash"
    llm_model: str = "claude-opus-5-5"  # Anthropic model
    openai_model: str = "gpt-4.1"
    # Another OpenAI-compatible service (for example one with a free tier). Empty: OpenAI itself.
    openai_base_url: str = ""
    llm_max_tokens: int = Field(default=1024, ge=64, le=8192)
    llm_effort: Literal["low", "medium", "high"] | None = "low"
    llm_refusal_fallback: bool = True  # server-side fallback when a safety classifier declines
    llm_timeout_seconds: float = 45.0
    chat_max_tool_rounds: int = Field(default=6, ge=1, le=12)
    chat_max_message_chars: int = Field(default=1000, ge=50, le=8000)
    chat_rate_limit_per_minute: int = 30
    patient_otp_ttl_minutes: int = 10
    patient_otp_max_attempts: int = 5
    patient_otp_resend_seconds: int = 60
    patient_session_days: int = 30
    patient_booking_per_minute: int = 20
    guest_booking_per_minute: int = 5  # no sign-in, so a tighter limit per address
    callback_per_minute: int = 5
    chat_max_appointments_per_conversation: int = 3  # stops a visitor filling the calendar
    # SMS through TextBee (an Android phone as the gateway). none = no texts are sent.
    sms_backend: Literal["none", "memory", "textbee"] = "none"
    textbee_api_key: SecretStr | None = None
    textbee_device_id: str = ""  # optional; the account's only device is used when empty
    textbee_base_url: str = "https://api.textbee.dev/api/v1"
    # The free plan allows 50 a day and 300 a month; stay under so a retry cannot go over.
    sms_daily_limit: int = Field(default=45, ge=0, le=100_000)
    sms_monthly_limit: int = Field(default=280, ge=0, le=1_000_000)
    # Push notifications through Firebase Cloud Messaging. none = no push is sent.
    push_backend: Literal["none", "memory", "fcm"] = "none"
    firebase_project_id: str = ""
    firebase_credentials_file: str = ""  # path to the service-account JSON (never commit it)
    voice_provider: Literal["mock"] = "mock"
    voice_webhook_secret: str = ""  # empty refuses every call webhook
    # fake = no listening; faster_whisper = English and Hindi on Whisper; indic = Hindi on
    # IndicConformer (its own service) and every other language on Whisper
    voice_stt: Literal["fake", "faster_whisper", "indic"] = "fake"
    # energy = a loudness threshold (fooled by beeps and noise); silero = a neural detector that
    # needs onnxruntime (the `speech` extra). A call falls back to energy if silero cannot load.
    voice_vad: Literal["energy", "silero"] = "energy"
    whisper_model: str = "base"  # tiny, base, small, medium: bigger is slower and more accurate
    whisper_device: Literal["cpu", "cuda", "auto"] = "cpu"
    whisper_compute_type: str = "int8"
    stt_service_url: str = "http://stt:8101"  # the IndicConformer service (own Python and PyTorch)
    stt_timeout_seconds: float = Field(default=20.0, ge=1, le=120)
    voice_tts: Literal["fake", "indic"] = "fake"
    tts_service_url: str = "http://tts:8100"  # the Indic-TTS service (it needs its own Python)
    tts_timeout_seconds: float = Field(default=20.0, ge=1, le=120)
    exotel_stream_key: str = ""  # Exotel presents these as Basic auth on the audio WebSocket
    exotel_stream_token: str = ""
    voice_max_call_seconds: int = Field(default=1800, ge=60, le=7200)
    voice_max_turns: int = Field(default=30, ge=2, le=200)
    voice_max_concurrent_calls: int = Field(default=5, ge=1, le=100)  # per clinic
    voice_max_calls_per_caller_hour: int = Field(default=10, ge=1, le=100)

    @model_validator(mode="after")
    def _textbee_needs_a_key(self) -> "Settings":
        if self.sms_backend == "textbee" and not self.textbee_api_key:
            raise ValueError("textbee_api_key must be set when sms_backend is textbee")
        return self

    @model_validator(mode="after")
    def _fcm_needs_credentials(self) -> "Settings":
        if self.push_backend == "fcm" and not (
            self.firebase_project_id and self.firebase_credentials_file
        ):
            raise ValueError("firebase_project_id and firebase_credentials_file are needed for fcm")
        return self

    @model_validator(mode="after")
    def _login_needs_encryption(self) -> "Settings":
        if (self.smtp_username or self.smtp_password) and self.smtp_security == "none":
            raise ValueError("smtp_security must be starttls or ssl when an SMTP login is set")
        return self

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def allowed_origins(self) -> set[str]:
        return {*self.cors_origins, self.web_base_url.rstrip("/")}


@lru_cache
def get_settings() -> Settings:
    return Settings()
