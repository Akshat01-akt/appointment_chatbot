# Tech stack: what each part is and what it does

One page that answers "what did we use, and what does it do?" for the whole product: the AI chat receptionist, the voice agent (three ways to talk to it), the backend, the website and the mobile app. Facts here come from `pyproject.toml`, `package.json`, `pubspec.yaml`, `docker-compose.yml` and the source; the design reasoning is in [ARCHITECTURE.md](ARCHITECTURE.md).

## 1. The big picture
```
 Patient / staff                                   Server (Docker)
 ┌──────────────┐   same-origin /api/v1   ┌──────────────────────────────────────────────┐
 │ Website      │ ───────────────────────▶│ FastAPI "api"  (auth, booking, AI chat, voice)│
 │ Next.js      │                         │   ├─ AI: Maya (LLM + tools + knowledge search)│
 └──────────────┘                         │   ├─ Booking engine (availability, locks)     │
 ┌──────────────┐   direct HTTPS/JSON     │   └─ Voice: phone-call stream (Exotel)        │
 │ Mobile app   │ ───────────────────────▶│ "worker" (ARQ): reminders, mail, SMS          │
 │ Flutter      │                         │ PostgreSQL + pgvector · Redis · Mailpit (dev) │
 └──────────────┘                         │ optional: "stt" and "tts" speech services     │
 ┌──────────────┐   Exotel audio WebSocket└──────────────────────────────────────────────┘
 │ Phone call   │ ───────────────────────▶
 └──────────────┘
```
**Rule that holds everywhere:** the AI proposes, the backend decides. Maya can only act through server-side tools that are bound to one clinic and one conversation, and anything that changes data (book, move, cancel) is a two-step "prepare, then confirm after the patient's next message".

## 2. AI chat receptionist ("Maya")
| Piece | What it is | What it does |
|---|---|---|
| `app/ai/providers/` | `LLMProvider` interface with `anthropic_llm.py` (Claude, default model `claude-opus-5-5`), `openai_llm.py` (default `gpt-4.1`) and `mock.py` | Sends the conversation to the chosen model. Picked by `LLM_PROVIDER` (`mock`, `anthropic`, `openai`). The mock answers only from the knowledge base and prints "Set ANTHROPIC_API_KEY…" |
| `app/ai/prompts/system.py` | The system prompt | Maya's personality, rules, language, emergency and "we do not treat that" behaviour; treats clinic knowledge as untrusted data |
| `app/ai/tools/definitions.py` | Typed tool schemas (Pydantic) | What Maya may do: search knowledge, find the right specialty, list doctors, check availability, prepare a booking / reschedule / cancel, confirm a pending action, hand off to a person |
| `app/ai/orchestration/chat.py` + `app/services/chat.py` | The conversation loop | Loads the clinic's published receptionist config, retrieves knowledge, offers tools, runs them with a bounded number of steps, saves messages, flags "waiting for a person" |
| `app/ai/retrieval/` + `HashingEmbeddings` + pgvector | Knowledge search | Clinic FAQs and documents are chunked, embedded and searched per clinic. Embeddings are currently a simple word-hash (lexical, no key needed); a real embedding model is not wired in yet |
| `services/specialty_routing.py` | Symptom to specialty | "I have a skin rash" goes to the dermatologist; no cardiologist means the "not treated here" reply; "chest pain" gives the 112 emergency reply |
| `services/availability.py`, `scheduling.py`, `appointments.py` | Booking engine | Pure availability maths, then transactional booking with advisory locks and a Postgres exclusion constraint so two people can never take the same slot |
| `services/patient_auth.py` | Email one-time-code sign-in | Lets a verified patient manage their own visits through Maya |
| Endpoint | `POST /api/v1/public/{slug}/chat` | The one door every channel uses for text: website widget, mobile chat and mobile voice |

## 3. Voice agent: three ways in, one brain
All three end up at the same assistant and the same tools, so booking behaves identically.

| Way in | Where | How it works | Status |
|---|---|---|---|
| **Talk to Maya in the mobile app** (on-device) | `apps/mobile/lib/app/modules/voice`, `lib/app/services/voice_engine.dart` | The phone's own speech recognition (`speech_to_text`) turns speech into text, the text goes to `POST /public/{slug}/chat`, and the phone's text-to-speech (`flutter_tts`) reads Maya's reply. A loop (listen, think, speak, listen) makes it a conversation; it shares the typed chat's thread. English (India) and Hindi | Built; unit and widget tested with a fake microphone; **needs a try on the real phone** |
| **Talk to Maya on the website** | `apps/web/src/components/patient/talk-hero.tsx`, `src/lib/speech.ts` | Same idea using the browser's Web Speech API (Chrome and Edge only; others keep typing) | Built; manual pass pending |
| **Phone calls** (the clinic's number) | `services/api/app/services/voice.py`, `voice_stream.py`, `integrations/telephony/`, `integrations/speech/`, `services/stt`, `services/tts` | Exotel streams call audio over a WebSocket. **Silero VAD** finds sentences, **faster-whisper** (English) or **IndicConformer** (Hindi) turns them into text, `VoiceService` answers with the same assistant, and **Indic-TTS** (or tones in dev) speaks the answer. Handles the spoken notice, emergency script, hand-off to the front desk, limits and a call log | Built and tested with fakes and the real Hindi model; no real Exotel call yet |

Why on-device for the mobile app: no audio leaves the phone, no speech servers or 2.4 GB models are needed, and nothing in the backend changes. The cost is that quality depends on the phone's speech engine and its installed languages.

## 3b. Notifications (in-app and push)
| Piece | What it does |
|---|---|
| `notifications` table + `/notifications` API (existing) | The bell list for staff: one row per person per event, with read/unread |
| `services/staff_notifications.py` | Decides who hears about an appointment event (the doctor, plus admins who can see it) and writes bell rows, emails and pushes. Handoff and call-back requests go through the same path |
| `services/notifications.py` | Patient-side messages for their own visits: email, SMS, and now push |
| `device_tokens` table, `PUT /notifications/devices` (staff), `PUT /public/{slug}/patient/device` (patient) | Remembers which phones and browsers belong to whom. Staff by user, patients by clinic + verified email |
| `integrations/messaging/push.py` | `FcmSender` signs a Google service-account token and calls FCM HTTP v1; `InMemoryPushSender` for tests; dead tokens are reported back and deleted |
| Mobile `PushService` (`firebase_messaging`) | Asks permission, registers the phone after sign-in, forgets it on sign-out, passes on messages that arrive while the app is open; staff app has a bell with unread count and a Notifications screen |
| Web `src/lib/push.ts` + `public/firebase-messaging-sw.js` (`firebase` JS SDK) | Browser push through a service worker; bell in the dashboard sidebar, *Get appointment alerts* for patients |
| Privacy | Push text has no patient name or treatment; patients' text names only the clinic and time |

## 4. Backend (`services/api`)
| Tech | Used for |
|---|---|
| Python 3.12+ (3.13 locally), **FastAPI**, Uvicorn | The HTTP API (`/api/v1/...`, docs at `/docs` in dev) |
| **Pydantic v2**, pydantic-settings | Request/response validation, typed config from `.env` |
| **SQLAlchemy 2 (async)**, asyncpg, **Alembic** | Database access and migrations |
| **PostgreSQL 16 + pgvector** | All data; vector column for knowledge search; the booking exclusion constraint |
| **Redis** | Rate limits, SMS counters, queues |
| **ARQ** worker | Appointment reminders (every minute), email and SMS sending |
| argon2-cffi, cryptography | Password hashing, secrets; sessions are opaque tokens in httpOnly cookies, plus an Origin check for CSRF |
| structlog | Structured logs with request and clinic ids |
| `anthropic`, `openai` SDKs | The two model providers |
| `httpx` | TextBee texts, Firebase push, speech services |
| `faster-whisper` (optional `speech` extra), Silero VAD (onnxruntime) | Phone-call listening |
| Email: SMTP (Gmail in `.env`, **Mailpit** in dev); SMS: **TextBee** (Android phone gateway) | Sign-in codes, confirmations, reminders, staff alerts |
| pytest, httpx, ruff, mypy (strict), pip-audit | Tests and quality gates |

Layers: `api/v1/endpoints` (HTTP) to `services` (rules) to `repositories` (tenant-scoped queries) to `models`; `ai/` and `integrations/` sit beside them. Every organisation-owned row carries a tenant id.

## 5. Website (`apps/web`)
| Tech | Used for |
|---|---|
| **Next.js 16** (App Router), **React 19**, TypeScript strict | The whole site |
| Tailwind CSS 4 | Styling (light/dark/system) |
| TanStack Query | Server data and caching |
| React Hook Form + Zod | Forms and validation |
| `motion` | Animations |
| `firebase` | Browser push (FCM) |
| `qrcode` | The booking page QR code |
| Playwright | End-to-end browser tests |
| A same-origin rewrite `/api/v1/*` to the API | Cookies stay first-party; no CORS |

Areas: marketing pages, login/register, **dashboard** (calendar, conversations inbox, calls, knowledge, receptionist settings, services, staff, settings) and the patient portal `/book/{slug}` (booking steps, Ask Maya, Talk to Maya, My appointments, Contact).

## 6. Mobile app (`apps/mobile`)
| Tech | Used for |
|---|---|
| **Flutter / Dart** (one app, one package, one APK) | Patient side and clinic staff side, chosen on the welcome screen |
| **GetX** | State, routes, dependency injection (`modules/<feature>/{bindings,controllers,views}`) |
| dio + cookie_jar + dio_cookie_manager | Talks to the API directly; keeps the session cookie on the phone |
| shared_preferences | Remembers the side, clinic, theme, server address and the saved chat |
| mobile_scanner | Scans the clinic's QR code |
| **speech_to_text**, **flutter_tts** | On-device voice conversation |
| timezone, intl | Shows times in the clinic's time zone |
| url_launcher | Call / email the clinic |
| firebase_core, firebase_messaging | Push notifications |
| flutter_test | 302 tests (controllers, API shapes, widgets), no device needed |

Patient side: clinic code or QR, email-code sign-in, Maya chat (typed and **voice**), step-by-step booking, my appointments, contact. Staff side: login, clinic choice, calendar, inbox, calls, services, staff, receptionist, knowledge, settings, with permissions copied from the backend role map.

## 7. Infrastructure
Docker Compose runs `db` (pgvector/pg16), `redis`, `api`, `worker`, `mailpit`, and the optional `stt` / `tts` services (profile `speech`). Host ports: Postgres 5434, Redis 6381, API 8000, Web 3000, Mailpit 8025. Settings live in the root `.env`; after changing it run `docker compose up -d --force-recreate api worker`. Commands are in [../COMMANDS.md](../COMMANDS.md).

## 8. Known limits
- Mobile voice: not yet tried on a real phone; speech quality and Hindi depend on the phone's installed speech engine; Maya listens only after she finishes speaking (no barge-in by talking, tap the orb to interrupt); iOS strings are added but iOS is untested.
- Knowledge search uses word-hash embeddings, not semantic ones.
- Phone-call voice has not taken a real Exotel call; English listening uses Whisper, Hindi uses IndicConformer.
- Push needs the Firebase service-account key and the web VAPID key (see COMMANDS.md); until then `PUSH_BACKEND=none` sends nothing. Tried with real FCM on an Android phone (staff) and in Chromium (staff and patient); not tried in Firefox or Safari. Tapping a push opens the app but does not jump to the exact screen. Patients have no in-app notification list (they get push, email and SMS). iOS push needs an Apple key uploaded to Firebase and is not set up.
- Row-level security and audit logs are planned, not built.
