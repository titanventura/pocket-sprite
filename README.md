# Pocket Sprite

Your own little computer in the cloud, for your files.

Upload a zip once. Then just ask: "make a gallery from these photos",
"merge these PDFs", "resize every image". An agent living on your
personal Fly.io Sprite does the work on your files and hands back
the result. Your files persist between visits.

Built for Fly.io Hack-mas 2026. The agent runs on a Sprite and calls
the model through a Sprites connector, so the API key never lands
on the Sprite.

## Architecture (C4)

Level 1, system context:

```mermaid
flowchart LR
    User([User]) -->|signs in, uploads zip, asks| App[Pocket Sprite web app]
    App -->|creates and talks to| Sprite[User's personal Sprite<br/>agent + files]
    Sprite -->|model calls via connector,<br/>key stays off the Sprite| Model[Model provider]
```

Level 2, containers:

```mermaid
flowchart TB
    subgraph Main["Main app on Fly.io (orchestrator)"]
        Web[Web UI]
        API[API server<br/>auth, routing, rate limits]
        DB[(SQLite<br/>users, sprite mapping, usage)]
    end
    subgraph UserSprite["Each user's Sprite"]
        Agent[Agent service<br/>planner loop + tools]
        Files[(User files)]
    end
    Web --> API --> DB
    API -->|create sprite, send request| Agent
    Agent --> Files
    Agent -->|connector gateway| Model[Model provider]
```

Full plan: [docs/SPEC.md](docs/SPEC.md). Visual versions:
[docs/spec-visual.html](docs/spec-visual.html) and
[docs/connector-visual.html](docs/connector-visual.html).

## Code layout

- `app/` the orchestrator: `server.py` routes, `db.py` storage,
  `sprites.py` Sprites API client, `web.py` the one-page UI,
  `config.py` settings from environment variables.
- `agent/` runs on each Sprite: `planner.py` the agent loop,
  `tools.py` the file tools, `server.py` its HTTP service.
- `tests/` core flow tests.

Plain Python standard library, plus Pillow and pypdf for file work.
No framework, no build step.

## Run it locally (mock sprites)

```bash
pip install -r requirements.txt
python3 -m app.server
# open http://localhost:8000
```

With no `SPRITES_TOKEN` set, each user's Sprite is a local folder
and the same agent code runs against it, so the full flow works on
a laptop.

## Run it for real

- Orchestrator: set `SPRITES_TOKEN` and deploy `app/` on Fly.io.
- Each Sprite: run `python3 -m agent.server` with
  `CONNECTOR_BASE_URL` pointing at the Sprites connector gateway.
  No model key is set on the Sprite; the connector adds it.
- Limits are environment variables: `MAX_SPRITES`,
  `MAX_UPLOAD_MB`, `MAX_RUNS_PER_DAY`.
