# The Growing System: companion code

Cadence, the appointment-booking app from *The Growing System:
Design Patterns, SOLID, and System Design in Modern Python*
by Piyush Doorwar.

Each chapter's state of the code has a git tag. Check one out
to see Cadence exactly as the chapter leaves it:

```bash
git checkout ch07
```

| Tag | Chapter | What changed in the code |
|---|---|---|
| ch01 | The Growing System | The weekend version: one endpoint does it all |
| ch02 | The cost of coupling | Logic moves into `BookingService` |
| ch03 | Single responsibility and staying open to change | Protocols for each seam; service policies as data |
| ch04 | The rest of SOLID | Gateway contract, Razorpay adapter, refund seam |
| ch05 | Dependency injection | Composition root (`deps.py`), lifetimes, typed settings |
| ch06 | Creational patterns | Region gateway factory, region services, builder, clock, prototype |
| ch07 | Structural patterns | Logging decorator, caching proxy |
| ch08 | Behavioral patterns, part one | Pricing rules as strategies, domain events |
| ch09 | Behavioral patterns, part two | Notification template, validation chain, lifecycle table |
| ch10 | The data layer | SQLAlchemy 2 repositories, unit of work, Alembic |
| ch11 | Layered and clean architecture | `domain` / `application` / `infra` / `api`, import-linter contracts |
| ch12 | CQRS | Dispatcher with behaviours, commands and a revenue read model |
| ch13 | Modeling the domain | `Money`, `TimeSlot`, the `Booking` aggregate, reserve-then-charge, no-overlap constraint |
| ch14 | Testing the design | Hand fakes, autospec mocks, end-to-end HTTP tests |
| ch15 | System design fundamentals | (no code changes) |
| ch16 | Async work, messaging, and staying up | Outbox and relay worker, retries, circuit breaker |
| ch17 | Microservices, observability, and security | Liveness and readiness checks |
| ch18 | Putting it together | README and CI |

## Running it

Python 3.12 or later, and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run ruff check .
uv run mypy
uv run lint-imports          # from ch11
uv run pytest
```

Most tests use SQLite in memory and need nothing else. The race
tests in `tests/integration` need PostgreSQL 16 or later:

```bash
export CADENCE_TEST_DATABASE_URL=postgresql+asyncpg://postgres@localhost:5432/cadence
uv run pytest
```

To run the app itself:

```bash
export CADENCE_DATABASE_URL=postgresql+asyncpg://postgres@localhost:5432/cadence
export CADENCE_STRIPE_KEY=sk_test_...
uv run alembic upgrade head
uv run uvicorn cadence.main:app --reload
uv run python -m cadence.worker   # the outbox relay, from ch16
```

## Licence

MIT. See `LICENSE`.
