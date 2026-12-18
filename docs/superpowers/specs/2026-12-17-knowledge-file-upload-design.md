# Design: PDF and Word upload for Maya's knowledge

Status: **waiting for approval**

## Intent
A clinic admin uploads files about how the clinic works. Maya answers patients from them, in chat and voice.
This is retrieval (RAG), not model training.

## Goals
- Upload `.pdf` and `.docx` as well as `.txt` and `.md`.
- Find the right passage even when the patient uses different words from the file.

## Non-goals
OCR for scanned PDFs, a private staff-only assistant, upload from the mobile app, keeping the original file.

## Approaches
1. **Extract text on upload, keep the current search.** Smallest change, but word matching misses answers in long files.
2. **Extract text and switch to OpenAI embeddings (chosen if approved).** Matches by meaning. Costs a little and sends text to OpenAI.
3. **OpenAI's hosted file search.** Less code, but clinic documents would be stored at OpenAI and isolation between clinics would depend on their setup.

## Design
| Part | Change |
|---|---|
| Reading files | `decode_upload` also handles PDF (`pypdf`) and Word (`python-docx`). Only the extracted text is stored. |
| Limits | File up to 5 MB, extracted text up to 200,000 characters, PDF up to 100 pages. Over a limit: refused with a clear message, never cut off silently. |
| Safety | Refuse encrypted PDFs and files with no readable text. Cap the decompressed size of PDF pages and Word files, so a small crafted file cannot exhaust memory. |
| Search | New OpenAI embedding provider (`text-embedding-3-small`, 256 numbers, so no database migration). Used when `EMBEDDINGS_PROVIDER=openai`; the word hash stays the default for tests and keyless setups. |
| Existing documents | A one-off script re-indexes them; vectors from the two methods cannot be mixed. |
| Match threshold | The current minimum score (0.15) is re-measured with real questions, because OpenAI scores are on a different scale. |
| Dashboard | The File tab accepts the new types, states the limit, and warns that Maya may quote any uploaded file to patients. |

## Checks
- Tests: PDF and Word upload, scanned/encrypted/oversized/corrupt files, one clinic cannot see another's files.
- A live question against an uploaded PDF, worded differently from the file.
- `COMMANDS.md`, `.env.example` and `docs/TESTING.md` updated.

## Left to the builder
Error wording and test fixtures.
