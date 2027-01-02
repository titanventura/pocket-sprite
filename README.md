# Pocket Sprite

Your own little computer in the cloud, for your files.

[Watch the video](https://pocket-sprite.fly.dev/demo) · [View the presentation](https://pocket-sprite.fly.dev/presentation) ·
[Try the collage demo](https://pocket-sprite.fly.dev/presentation#demo)

Create an account with a username, password and invite code. The
signup wizard then creates your Sprite step by step (creating,
installing the agent, connecting the model, ready) before you
upload any files
(zips can auto-extract), then just ask: "make a gallery from these
photos", "merge these PDFs", "install a tool and convert this".
An agent living on your personal Fly.io Sprite does the work. It
has a full shell on its own isolated machine, so it can run scripts
and install packages. Files it creates come back as downloads.
Your account, session, Sprite and files persist between visits.
When `PUBLIC_INVITE=1`, slide four displays the current `INVITE_CODE`
to anyone. Legacy account claims are disabled in this mode. To end
public registration, disable the flag and rotate the published code
before allowing legacy account claims again.

Built for Fly.io Hack-mas 2026. The agent runs on a Sprite and calls
the model through a Sprites connector, so the API key never lands
on the Sprite. It uses free models only: Gemini Flash-Lite primary when its
connector is configured, free OpenRouter models as fallback,
so the demo costs nothing in model credits. Each request has an
8 step budget, a 3 minute timeout and a cancel button, and tool
outputs are capped, to stay inside the free model quota. Accounts, hashed
passwords (scrypt), persistent sessions and the user to Sprite
mapping live in SQLite on the Fly volume; the db layer is small
enough to move to Postgres later if the app ever runs more than
one machine.

## Architecture (C4)

Level 1, system context:

```mermaid
flowchart LR
    User([User]) -->|registers, uploads files, asks| App[Pocket Sprite web app]
    App -->|creates and talks to| Sprite[User's personal Sprite<br/>agent + files]
    Sprite -->|model calls via connector,<br/>key stays off the Sprite| Model[Model provider]
```

Level 2, containers:

```mermaid
flowchart TB
    subgraph Main["Main app on Fly.io (orchestrator)"]
        Web[Web UI]
        API[API server<br/>auth, files, routing, rate limits]
        DB[(SQLite<br/>users, sessions, sprite mapping, usage)]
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

## Production deployment

Every push to main runs `python tests/test_core.py` on Python 3.12.
After tests pass, GitHub Actions deploys the current main commit to
`pocket-sprite` and checks the homepage. Deployments run one at a time.
To retry, select **Test and deploy to Fly** under Actions and run it on main.
A superseded commit fails the main check before deployment.

The GitHub production environment permits only main. Rotate its app-scoped
Fly token before the one-year expiry using an authenticated local shell.

```bash
token=$(flyctl tokens create deploy -a pocket-sprite -x 8760h -n "GitHub Actions production") &&
  printf '%s' "$token" | gh secret set FLY_API_TOKEN --env production
unset token
```
