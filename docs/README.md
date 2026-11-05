# Project Documentation

Living documentation for the multi-tenant AI Receptionist SaaS. Update these files in the same change as the code they describe.

| File | Purpose |
|---|---|
| [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md) | Phased roadmap and progress tracker. **Start here.** |
| [PRD.md](PRD.md) | Product vision, roles, requirements, MVP acceptance |
| [ARCHITECTURE.md](ARCHITECTURE.md) | System design, layers, AI workflow, repo structure |
| [TECH_STACK.md](TECH_STACK.md) | **What every technology is and does**: chat receptionist, voice agent, backend, web, mobile |
| [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) | Entities, constraints, tenancy and time rules |
| [API_SPECIFICATION.md](API_SPECIFICATION.md) | REST conventions and endpoint catalogue |
| [SECURITY.md](SECURITY.md) | Threat model, controls, privacy |
| [TESTING.md](TESTING.md) | Test strategy and required coverage |
| [DEPLOYMENT.md](DEPLOYMENT.md) | Environments, Docker, CI/CD, backups, rollback |

## Conventions
- Status markers: `[ ]` not started · `[~]` in progress · `[x]` done and verified (tests actually run).
- Never mark an item done without evidence (test output, migration applied, etc.).
- Record known limitations in the relevant doc, not only in chat.
