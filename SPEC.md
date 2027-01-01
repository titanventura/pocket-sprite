# Pocket Sprite: plan and spec

Fly.io Hack-mas 2026 entry. Submission deadline: midnight PST on 1 January 2027, which is 1:30 PM IST on 2 January 2027.

## The idea in one line

Every user gets their own persistent little computer on Fly.io (a Sprite). They upload a zip of their files once, then just ask in plain language: "make a gallery from these photos", "merge these PDFs", "put a warm filter on this image". An agent living on their Sprite does the work on their files, and the result comes back in the browser.

## Why this fits Hack-mas

- The agent runs on a Sprite, as the rules require.
- It uses at least one Sprites connector, so the model API key stays off the Sprite.
- It is personal by construction: one user, one Sprite, their files persist between visits.
- The demo is visual and instant: upload, ask, watch it work, download the result.

## One important design decision

We first considered keeping the agent brain in our main app and only using the Sprite for file operations. The Hack-mas rules say the agent must run on a Sprite and use a connector, so we adjust slightly:

- Our main app handles login, uploads, rate limits, and routing. It is the front door.
- A small agent service runs inside each user's Sprite. It receives the request, thinks, runs tools on that Sprite's filesystem, and streams back progress.
- The agent calls the model through a Sprites connector (for example an OpenAI-compatible inference connector). The key never lands on the Sprite.

This keeps the zero-friction experience (users bring no tokens) and still follows the rules. Bring-your-own-token stays a roadmap item.

## How it feels for the user

1. Open the site, sign in.
2. Upload a zip of files. First upload creates your personal Sprite.
3. Type a request in plain language, or tap a suggestion chip.
4. Watch a live activity feed: "Unzipping 42 files", "Reading photo list", "Building gallery page", "Done".
5. Preview the result in the browser and download it.
6. Come back tomorrow: your files and past results are still there, because your Sprite persists.

Example requests we will make sure work well:

- "Make a gallery page from the photos"
- "Merge all the PDFs into one"
- "Resize every image to 800px wide"
- "Apply a black and white filter to the portrait photos"
- "Rename the files by date and zip them back"
- "Summarise what is in this folder"

## Architecture, following the C4 model

C4 means we zoom in step by step: first the whole system in its world, then the big boxes inside it, then the parts inside the important boxes. Code-level diagrams are skipped; they do not help here.

### Level 1: System context (the big picture)

```mermaid
flowchart LR
    User([User]) -->|signs in, uploads zip, asks requests| App[Pocket Sprite web app]
    App -->|creates and talks to| Sprite[User's personal Sprite<br/>agent + files]
    Sprite -->|model calls via connector,<br/>key stays off the Sprite| Model[Model provider<br/>through Sprites connector]
    App -->|auth| Auth[Identity provider<br/>Google or GitHub sign-in]
```

In plain words: the user only ever talks to our web app. The web app owns one Sprite per user. The agent on that Sprite thinks by calling a model through a connector.

### Level 2: Containers (the big boxes)

```mermaid
flowchart TB
    subgraph Main["Main app, hosted on Fly.io"]
        Web[Web UI<br/>upload, chat, activity feed, preview]
        API[API server<br/>auth, routing, rate limits]
        DB[(Database<br/>users, sprite mapping, usage)]
    end
    subgraph UserSprite["Each user's Sprite (persistent)"]
        Agent[Agent service<br/>plans and runs tools]
        Files[(User files<br/>uploads and results)]
        Tools[File tools<br/>unzip, images, PDFs, shell]
    end
    Web --> API
    API --> DB
    API -->|create sprite, send request,<br/>stream progress| Agent
    Agent --> Tools
    Tools --> Files
    Agent -->|connector gateway| Model[Model provider]
```

The four boxes that matter:

1. **Web UI**: one page. Upload box, request box, suggestion chips, live activity feed, result preview with download.
2. **API server**: the traffic controller. Checks who you are, enforces rate limits, creates your Sprite on first upload, forwards requests to it, streams progress back.
3. **Database**: small. Who the user is, which Sprite is theirs, how much they have used.
4. **User Sprite**: their personal computer. Holds their files forever (until deleted), runs the agent service and the file tools.

### Level 3: Components (inside the two important boxes)

Inside the API server:

- **Auth**: sign-in and session check on every request.
- **Rate limiter**: caps described below, checked before any expensive work.
- **Sprite manager**: creates a Sprite for a new user, remembers the mapping, wakes it when needed.
- **Request router**: sends the user's request to their Sprite's agent and streams the activity feed back to the browser.

Inside the agent service on the Sprite:

- **Planner loop**: sends the request plus file listing to the model, gets back tool calls, runs them, repeats until done or step limit hit.
- **Toolset**: a fixed, safe set of tools (below). No arbitrary internet access from tools.
- **Progress reporter**: emits short human-readable steps for the activity feed.
- **Result packager**: puts outputs in a results folder and returns preview links or download paths.

## The agent's tools

Keep the toolset small and file-focused. That is the product.

- `list_files`: show what is in the workspace.
- `unzip` / `zip`: unpack uploads, pack results.
- `run_python`: run a short Python script in the workspace for anything custom (image filters, renaming, reports). This is the escape hatch that makes "anything smart with files" possible.
- `merge_pdfs`, `split_pdf`: common document jobs without code.
- `resize_images`, `convert_images`: batch image jobs.
- `make_gallery`: generate a simple HTML gallery from images.
- `read_text`: read a text or markdown file so the agent can summarise it.

Preinstall on each Sprite: Python with Pillow and pypdf, plus common CLI tools. Checkpoint the Sprite after setup so a bad run can roll back.

## Rate limits and abuse protection

This is a public demo, so limits are part of the product, not an afterthought.

- One Sprite per user. No exceptions in the demo.
- Global cap on total Sprites (for example 50). When full, new users see a friendly "demo is full, try the sample workspace" message.
- Upload size cap (for example 50 MB zip) and file count cap.
- Per user: limited agent runs per day (for example 20) and a step limit per run (for example 15 tool calls).
- One run at a time per user; extra requests queue or get a "still working" reply.
- Timeouts on every tool call, and the agent runs only inside the user's own Sprite, so the worst case is a user messing up their own files. Checkpoints allow rollback.

## Data and privacy notes

- Files live only on the user's Sprite. The main app stores no file contents.
- The model sees file names, listings, and text the agent reads. It does not get bulk file uploads.
- The model API key lives in the Sprites connector, never on the Sprite and never in our repo.
- Users can delete their Sprite and files from the UI. Deletion is real deletion.

## Build plan (about 25 hours to deadline, with sleep)

Phase 1, skeleton (first block):
- Repo, main app with sign-in, upload, database mapping.
- Create a Sprite through the Sprites API from the API server.
- Agent service on the Sprite that echoes progress and lists files.
- End-to-end: upload zip, see file list come back.

Phase 2, the agent (second block):
- Model calls through a Sprites connector.
- Toolset: list, unzip, zip, run_python, merge_pdfs, resize/convert images, make_gallery, read_text.
- Activity feed streaming to the browser.
- Result preview and download.

Phase 3, demo polish (final block):
- Suggestion chips with the example requests.
- A sample zip so judges can try without their own files.
- Rate limits on, global Sprite cap on.
- Landing copy, demo video or screenshots, submission text.
- Post on social tagging Fly.io, then submit code link, demo link, and description before the deadline.

Cut list if time runs short, in order: gallery styling, PDF split, sample workspace, social post polish. Never cut: auth, rate limits, the connector, one working end-to-end request.

## What we need from Aswath

- Fly.io account access, or approval to create and use one, plus a Sprites token for the API server. Card may be needed for the Free plan usage; confirm before adding.
- A model provider key to put in the Sprites connector (whichever provider we pick together).
- Sign-in choice: Google, GitHub, or both.
- Approval on the name "Pocket Sprite" or a better one.

## Open questions

- Which connector gives the smoothest model access from a Sprite? Verify during Phase 1 with a real call.
- How does the API server best reach the agent service on a Sprite: public Sprite URL, proxy, or exec API? Pick the simplest that streams progress.
- Sprite creation time: if it is slow, show a friendly "setting up your computer" state and pre-warm one demo Sprite.

## Update, 1 January 2027 evening: redesign

- Persistent accounts: username and password (scrypt hashed),
  30 day HttpOnly cookie sessions, stored with the user to Sprite
  mapping and status in SQLite on the Fly volume. Legacy name-only
  users claim their account by registering with the same username.
- File manager: upload, list, download and delete any file type
  (25 MB cap), zip auto-extract optional, upload progress in UI.
- Free OpenRouter models only, with a fallback list, because the
  demo account has no credits. Daily run limit lowered to 10.
- The agent has a general shell tool: scripts, installs, anything
  on its isolated Sprite. New or changed files after a run are
  returned as downloads in the response.
