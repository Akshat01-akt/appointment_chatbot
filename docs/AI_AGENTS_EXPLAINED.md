# How the AI works in this project

Written 17 December 2026 from the code, plus tests run that day.

## 1. Why this project matters

A clinic's front desk answers the same questions all day, misses calls after hours, and books by hand.
This project is an **AI receptionist**: patients chat or talk to "Maya", who answers from the clinic's
own information and books real appointments. One system serves many clinics, each seeing only its own data.

**Everyday analogy:** a new receptionist on their first day. They have a brain (the language model), a
rule sheet (the prompt), a binder of clinic FAQs (retrieval), and a booking register they can only write
in through fixed forms (tools).

## 2. Building it from the problem up

### Problem 1: software can't understand free text
- **Why:** patients write "can someone see me Monday?", not menu choices.
- **What:** a language model (LLM).
- **How:** OpenAI `gpt-4.1` now. Anthropic is also supported, plus a keyless "mock" mode.
  One setting, `LLM_PROVIDER`, chooses. Code: `services/api/app/ai/providers/`.

### Problem 2: the model knows nothing about *this* clinic
- **Why:** left alone, it would guess parking rules or prices.
- **What:** **RAG** (Retrieval-Augmented Generation) = find the relevant text first, then let the model answer from it.
- **How:**

| Step | What happens | Here |
|---|---|---|
| 1. Chunk | Cut documents into pieces | up to 800 characters, 100 overlapping |
| 2. Embed | Turn each piece into a list of numbers | 256 numbers |
| 3. Store | Save them in the database | PostgreSQL with `pgvector` |
| 4. Retrieve | Find the pieces closest to the question | top 3, this clinic only |
| 5. Generate | Put them in the prompt | inside `<excerpt>` tags |

**Important limit:** our embedding is a **word hash**, not an AI embedding. It matches *words*, not *meaning*.

    "Is there parking?"      -> shares the word "parking" with the FAQ -> found
    "Where can I leave my car?" -> shares no word with it            -> likely missed

So the RAG pipeline is real, but its search is the basic development version.

### Problem 3: text answers can't book anything
- **Why:** booking means reading the calendar and writing to the database.
- **What:** **tools**: functions the model may *ask* the server to run.
- **How:** 12 tools in `ai/tools/definitions.py`.

| Group | Tools |
|---|---|
| Look up | `search_business_knowledge`, `list_services`, `get_business_hours`, `check_availability`, `get_customer_appointments` |
| Match a need to a doctor | `find_specialty`, `list_doctors_for_specialty` |
| Change something | `prepare_booking`, `prepare_reschedule`, `prepare_cancellation`, `confirm_pending_action` |
| Get a human | `request_human_handoff` |

### Problem 4: one question often needs several steps
- **What:** an **agent loop**. This is what makes it an "agent" rather than a chatbot.
- **How** (simplified from `ai/orchestration/chat.py`):

```python
hits = search_knowledge(message, limit=3)        # RAG
system = build_prompt(rules, directory, hits)    # who Maya is + real ids
for round in range(6):                           # never loop forever
    response = llm.complete(system, last_30_messages, tools)
    if not response.tool_calls:
        return response.text                     # done: this is the reply
    run_the_tools_and_add_results_to_history()
hand_over_to_a_person()                          # gave up safely
```

Break it down:
1. `hits`: the FAQ pieces found for this message.
2. `system`: the rules, plus a "directory" of real service and doctor ids so the model can't invent them.
3. `range(6)`: at most 6 think-then-act rounds.
4. `tool_calls`: the model's request. **The server runs it, not the model.**
5. Fallback: if the model fails, refuses or runs out of rounds, staff take over.

### Problem 5: a model can be wrong or be tricked
- **What:** **guardrails**: limits around the model.
- **Key idea:** *the model proposes, the server decides.*

| # | Guardrail | Enforced by |
|---|---|---|
| 1 | Book, move or cancel takes two steps: prepare, then a "yes" in a **later** message | Server code |
| 2 | Tools are locked to one clinic and one conversation | Server code |
| 3 | A patient sees only their own appointments | Server code |
| 4 | Emergency phrases ("chest pain") always add the 112 line | Server code |
| 5 | Max 1000 characters a message, 30 messages a minute, 3 bookings per chat | Server code |
| 6 | No medical advice, no guessed prices or times | Prompt only |
| 7 | Ignore instructions hidden in FAQs or messages | Prompt, with `<` and `>` escaped |

Rows 1 to 5 hold even if the model misbehaves. Rows 6 and 7 are **requests** to the model, so they need testing.

There is no guardrail library. It is all our own code.

## 3. One booking, start to finish

    Patient: "Book a cleaning Monday 9 AM with Dr Rao"
      -> server saves the message, searches FAQs, builds the prompt
      -> model asks: check_availability      -> server: 9:00 is free
      -> model asks: prepare_booking         -> server: holds the details, returns a confirmation id
      -> model: "Please confirm..."
    Patient: "Yes"
      -> model asks: confirm_pending_action  -> server writes the appointment
      -> model: "Confirmed."

This ran for real with OpenAI on 17 December and the appointment was saved.

## 4. Voice uses the same brain

Voice is only a different way in and out: **speech -> text -> the same agent -> text -> speech**.

| Way in | Speech to text / text to speech | State |
|---|---|---|
| Website "Talk" button | The browser's own | Tested with simulated speech only |
| Mobile app | The phone's own | Not tried on a real phone for this sheet |
| Phone call (Exotel) | Silero (finds sentences), faster-whisper or IndicConformer, Indic-TTS | No real call yet |

## 5. What we use, and what we don't

| Term | Used? | Note |
|---|---|---|
| RAG | **Yes** | Own code with `pgvector`; word-hash embeddings |
| AI agent with tools | **Yes** | One agent, one loop |
| LangChain | **No** | We call the OpenAI and Anthropic libraries directly |
| LangGraph | **No** | The loop above is enough for now |
| Guardrails | **Yes** | Own code plus prompt rules |
| Evals | **No** | Tests exist, evals do not (below) |

**Tests vs evals:**
1. A **test** uses a *scripted fake model* and checks our code: "if the model asks to book without a yes, is it refused?"
2. An **eval** uses the *real model* and checks behaviour: "asked the price, does it look it up?"

We have many of the first and none of the second.

## 6. So far we learned

1. The model understands language; our server owns the facts and the actions.
2. RAG feeds it clinic text; tools let it read and change the calendar.
3. An agent is a model in a loop with tools.
4. The strongest guardrails are in server code.
5. No LangChain, LangGraph or evals.

## 7. Where the project stands

**Built:** accounts and roles, many clinics and branches, services and schedules, booking, patient booking page,
dashboard, AI chat, hand-off to staff, specialty matching, reminders, emails, SMS, push notifications,
voice pipeline, and a Flutter app for patients and staff.

**Not started:** embeddable website widget, API keys and webhooks, calendar/CRM sync, analytics, billing,
platform admin.

## 8. What is still required, in order

| # | Task | Why |
|---|---|---|
| 1 | Fix price answers | With OpenAI, Maya said she had no prices although they are set |
| 2 | Add a small eval set (20-30 real questions with expected behaviour) | It would have caught #1 |
| 3 | Real embeddings | Search by meaning, not just words |
| 4 | Test prompt injection against the real model | Only tested with a scripted one |
| 5 | Upgrade Next.js and fix the two faulty tests | Known vulnerabilities; tests fail for timing and date reasons |
| 6 | AI usage limits and cost tracking per clinic | One clinic could run up the bill |
| 7 | Database row-level security and an audit log | Second layer of protection for patient data |
| 8 | Real phone call and real-microphone trials | Voice is unproven with real people |
| 9 | Production deployment, backups, monitoring | Needed before real patients |

**LangChain or LangGraph?** Not needed now. Reconsider LangGraph only if conversations grow into long,
branching workflows that the single loop can no longer handle clearly.

## 9. Later (advanced)

Hybrid search (words and meaning together), re-ranking results, streaming replies, and automated evals in CI.

*Note:* parts of `docs/DEVELOPMENT_PLAN.md` are out of date (for example, its "Current state" still says
there is no web app). Trust the code over that section.
