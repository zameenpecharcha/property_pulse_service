# ZPC Property Pulse Service

Standalone FastAPI microservice for automated real-estate news aggregation and AI summarization. Existing ZPC services, GraphQL, gRPC, and the homepage UI are unchanged.

## Public APIs

- `GET /api/v1/property-pulse`
- `GET /api/v1/property-pulse/{id}`

Feed filters: `page`, `page_size`, `category`, `city`, `locality`, `featured`, `date_from`, `date_to`, `sort`.

`sort` values: `published_at_desc` (default), `published_at_asc`, `relevance`.

All six categories use the same feed API:

- `government-land`
- `infrastructure`
- `locality-spotlight`
- `market-watch`
- `project-launches`
- `community-buzz`

## Internal pipeline

A scheduler fetches configured sources, normalizes items, skips duplicates, runs AI/heuristic summarization, checks publication eligibility, and writes PostgreSQL. User feed requests only read published rows.

Trusted sources with `auto_publish=true` can publish automatically after validation. Items missing source URL, publisher, or publication date stay unpublished. Promotional builder content is labelled `BUILDER_SUBMITTED`.

## Run locally

```bash
cd property_pulse_service
pip install -r requirements.txt
copy .env.example .env
python -m app.main
```

Service: `http://localhost:8096`  
OpenAPI: `http://localhost:8096/docs`

## Configuration

Sources are seeded in PostgreSQL on startup. There is no source-management API in this release. Add a source later by inserting a `property_pulse.sources` row and, if needed, registering an adapter in `app/adapters/registry.py`.

Required environment variables are listed in `.env.example`. LLM keys are optional; a conservative heuristic processor is used when no key is set.

## Tests

```bash
pytest
```

## Architecture

See `docs/property_pulse_automated_architecture.md`.
