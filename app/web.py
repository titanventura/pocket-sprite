"""The one-page web UI. Plain HTML, CSS and JS, no build step.

Design follows the owner's website: creamy background with a subtle
dot grid, chunky bordered cards with hard offset shadows, PostHog
orange and yellow accents, sticker-style section labels and dark
panel accents. Functional first, no marketing layout.
"""

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pocket Sprite</title>
<style>
  :root {
    --cream: #eeefe9;
    --cream-2: #f7f7f0;
    --paper: #fdfdf8;
    --ink: #151515;
    --body: #3f3f3a;
    --muted: #6f6f66;
    --line: #151515;
    --orange: #f54e00;
    --orange-dark: #c93e00;
    --yellow: #f9bd2b;
    --blue-soft: #bcd3ff;
    --green: #2f9e44;
    --green-soft: #d3f0da;
    --red-soft: #fde3e3;
    --red-ink: #8f1d1d;
    --dots: #d8d9cd;
    --dark-bg: #151515;
    --dark-text: #e9e9df;
    --dark-muted: #c9c9bd;
    --sans: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI",
      Roboto, Helvetica, Arial, sans-serif;
    --mono: "IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo,
      Consolas, monospace;
  }
  * { box-sizing: border-box; }
  html { -webkit-text-size-adjust: 100%; }
  body {
    margin: 0;
    background-color: var(--cream);
    background-image: radial-gradient(var(--dots) 1.1px, transparent 1.1px);
    background-size: 22px 22px;
    color: var(--body);
    font-family: var(--sans);
    font-size: 15.5px;
    line-height: 1.6;
    -webkit-font-smoothing: antialiased;
  }
  ::selection { background: var(--yellow); color: var(--ink); }
  a { color: var(--ink); }
  a:hover { color: var(--orange); }
  button, input, textarea { font: inherit; }
  button { cursor: pointer; }
  button:disabled { cursor: not-allowed; opacity: 0.55; }
  :focus-visible { outline: 2px solid var(--orange); outline-offset: 2px; }

  .wrap { max-width: 1100px; margin: 0 auto; padding: 0 24px 48px; }

  /* Header: chunky topbar card, same as the website */
  header.site { padding: 22px 0 0; max-width: 1100px; margin: 0 auto; }
  .header-inner {
    margin: 0 24px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    flex-wrap: wrap;
    background: var(--paper);
    border: 1.5px solid var(--line);
    border-radius: 10px;
    padding: 14px 18px;
    box-shadow: 4px 4px 0 var(--line);
  }
  .brand { display: flex; align-items: center; gap: 12px; }
  .brand-mark {
    width: 34px;
    height: 34px;
    flex: none;
    display: grid;
    place-items: center;
    background: var(--yellow);
    border: 1.5px solid var(--line);
    border-radius: 8px;
    box-shadow: 2px 2px 0 var(--line);
    font-family: var(--mono);
    font-weight: 600;
    font-size: 16px;
    color: var(--ink);
  }
  .wordmark {
    font-family: var(--mono);
    font-weight: 600;
    font-size: 19px;
    letter-spacing: -0.01em;
    color: var(--ink);
    margin: 0;
    line-height: 1.2;
  }
  .tagline { margin: 1px 0 0; color: var(--muted); font-size: 13.5px; }
  .session { display: none; align-items: center; gap: 12px; flex-wrap: wrap; }
  .session.visible { display: flex; }
  .session-meta { text-align: right; line-height: 1.35; }
  .session-user { font-weight: 700; font-size: 14px; color: var(--ink); }
  .session-sprite { color: var(--muted); font-size: 13px; font-family: var(--mono); }

  /* Buttons and fields */
  .btn {
    display: inline-block;
    border: 1.5px solid var(--line);
    background: var(--paper);
    color: var(--ink);
    border-radius: 8px;
    padding: 8px 16px;
    font-size: 14px;
    font-weight: 700;
    text-decoration: none;
    text-align: center;
    box-shadow: 3px 3px 0 var(--line);
    transition: transform 0.12s, box-shadow 0.12s;
  }
  .btn:hover:not(:disabled) {
    transform: translate(-1px, -1px);
    box-shadow: 4px 4px 0 var(--line);
    color: var(--ink);
  }
  .btn:active:not(:disabled) {
    transform: translate(2px, 2px);
    box-shadow: 1px 1px 0 var(--line);
  }
  .btn-primary { background: var(--orange); color: #ffffff; }
  .btn-primary:hover:not(:disabled) { color: #ffffff; }
  .btn-dark { background: var(--ink); color: var(--dark-text); }
  .btn-dark:hover:not(:disabled) { color: var(--dark-text); }
  .btn-yellow { background: var(--yellow); color: var(--ink); }
  .btn-small { padding: 5px 12px; font-size: 13px; box-shadow: 2px 2px 0 var(--line); }
  .btn-small:hover:not(:disabled) { box-shadow: 3px 3px 0 var(--line); }
  .btn-danger { color: var(--red-ink); }
  .btn-danger:hover:not(:disabled) { color: var(--red-ink); }

  .field-hint { font-weight: 400; color: var(--muted); }
  label.field-label {
    display: block;
    font-size: 13.5px;
    font-weight: 700;
    color: var(--ink);
    margin: 0 0 6px;
  }
  input[type="text"], input[type="password"], textarea {
    width: 100%;
    border: 1.5px solid var(--line);
    border-radius: 8px;
    background: var(--paper);
    color: var(--ink);
    padding: 10px 12px;
    font-size: 15px;
  }
  input[type="text"]:focus, input[type="password"]:focus, textarea:focus {
    outline: 2px solid var(--orange);
    outline-offset: 1px;
  }
  textarea { min-height: 104px; resize: vertical; line-height: 1.5; }

  input[type="checkbox"] { accent-color: var(--orange); }

  .error-box {
    display: none;
    background: var(--red-soft);
    border: 1.5px solid var(--line);
    color: var(--red-ink);
    border-radius: 8px;
    padding: 10px 12px;
    font-size: 14px;
    margin: 14px 0 0;
    white-space: pre-wrap;
    word-break: break-word;
  }
  .error-box.visible { display: block; }
  .status-line {
    display: none;
    background: var(--paper);
    border: 1.5px solid var(--line);
    border-radius: 10px;
    box-shadow: 4px 4px 0 var(--line);
    color: var(--body);
    font-size: 14.5px;
    padding: 12px 16px;
    margin: 26px 0 0;
  }
  .status-line.visible { display: block; }
  .status-line strong { color: var(--ink); }

  /* Sticker-style section labels */
  .sec-label {
    display: inline-block;
    font-family: var(--mono);
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--ink);
    background: var(--yellow);
    border: 1.5px solid var(--line);
    border-radius: 6px;
    padding: 3px 11px;
    box-shadow: 3px 3px 0 var(--line);
    transform: rotate(-0.6deg);
    margin-bottom: 16px;
  }
  .sec-label.blue { background: var(--blue-soft); transform: rotate(0.6deg); }
  .sec-label.orange { background: var(--orange); color: #ffffff; }

  /* Cards and panels */
  .card, .panel {
    background: var(--paper);
    border: 1.5px solid var(--line);
    border-radius: 12px;
    box-shadow: 5px 5px 0 var(--line);
  }
  .card { padding: 28px; }
  .card h2, .panel h2 {
    font-size: 24px;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: var(--ink);
    margin: 0 0 6px;
    line-height: 1.2;
  }
  .card .lede { color: var(--muted); margin: 0 0 20px; font-size: 14.5px; }

  /* Auth */
  .auth-shell { max-width: 450px; margin: 40px auto 0; }
  .field { margin-bottom: 16px; }
  .auth-actions { display: flex; gap: 12px; margin-top: 20px; }
  .auth-actions .btn { flex: 1; padding: 11px 14px; }
  .auth-note {
    margin-top: 22px;
    background: var(--cream-2);
    border: 1.5px solid var(--line);
    border-left: 6px solid var(--yellow);
    border-radius: 8px;
    padding: 11px 13px;
    font-size: 13.5px;
    color: var(--body);
  }
  .auth-note strong { color: var(--ink); }

  /* Onboarding wizard */
  #wizardView { display: none; }
  .wizard-shell { max-width: 560px; margin: 40px auto 0; }
  .wizard-sprite {
    display: none;
    font-family: var(--mono);
    font-size: 13.5px;
    color: var(--ink);
    background: var(--cream-2);
    border: 1.5px solid var(--line);
    border-radius: 8px;
    padding: 9px 12px;
    margin: 0 0 18px;
    word-break: break-all;
  }
  .wizard-sprite.visible { display: block; }
  .wizard-sprite .wizard-sprite-label {
    font-family: var(--sans);
    font-weight: 700;
    color: var(--muted);
    margin-right: 8px;
  }
  .wizard-steps { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
  .wizard-step {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    border: 1.5px solid var(--line);
    border-radius: 10px;
    background: var(--cream-2);
    padding: 13px 15px;
  }
  .wizard-step-label { font-weight: 700; color: var(--ink); font-size: 15px; }
  .wizard-step-marker {
    flex: none;
    font-family: var(--mono);
    font-size: 11.5px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    border: 1.5px solid var(--line);
    border-radius: 5px;
    padding: 2px 9px;
    background: var(--paper);
    color: var(--muted);
  }
  .wizard-step.is-done { background: var(--green-soft); }
  .wizard-step.is-done .wizard-step-marker { background: var(--green); color: #ffffff; }
  .wizard-step.is-active {
    background: var(--paper);
    box-shadow: 4px 4px 0 var(--line);
  }
  .wizard-step.is-active .wizard-step-marker { background: var(--orange); color: #ffffff; }
  .wizard-step.is-pending { opacity: 0.65; }
  .wizard-step.is-pending .wizard-step-label { color: var(--muted); }
  .wizard-step.is-failed { background: var(--red-soft); }
  .wizard-step.is-failed .wizard-step-marker { background: var(--red-ink); color: #ffffff; }
  .wizard-note { color: var(--muted); font-size: 13.5px; margin: 16px 0 0; }
  .wizard-actions { display: flex; gap: 12px; margin-top: 22px; flex-wrap: wrap; }
  .wizard-actions .btn { flex: 1; padding: 11px 14px; min-width: 150px; }
  #wizardRetryBtn { display: none; }
  #wizardRetryBtn.visible { display: inline-block; }

  /* App layout */
  #appView { display: none; }
  .panels {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1.08fr);
    gap: 24px;
    margin-top: 24px;
    align-items: start;
  }
  .panel { padding: 24px; }
  .panel-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 14px;
    border-bottom: 1.5px solid var(--line);
    padding-bottom: 14px;
    margin-bottom: 18px;
  }
  .panel-head h2 { font-size: 21px; margin: 0; }
  .panel-head p { margin: 3px 0 0; color: var(--muted); font-size: 13.5px; }
  .panel-section-label {
    font-family: var(--mono);
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--ink);
    margin: 24px 0 10px;
  }

  /* Files */
  .upload-box {
    border: 1.5px solid var(--line);
    background: var(--cream-2);
    border-radius: 10px;
    padding: 16px;
  }
  .drop-zone {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: center;
    gap: 10px;
    padding: 18px 10px;
    border: 1.5px dashed var(--muted);
    border-radius: 8px;
    background: var(--paper);
    font-size: 14px;
  }
  .drop-zone.dragging { border-color: var(--ink); background: var(--yellow); }
  .upload-row { display: flex; justify-content: space-between; gap: 10px; padding: 5px 0; }
  .upload-row span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .upload-row strong { flex: none; }
  #uploadQueue { max-height: 160px; overflow: auto; font-size: 13px; margin-top: 8px; }
  .check-row {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 13px 0 0;
    font-size: 14px;
    color: var(--body);
  }
  .check-row input { width: 16px; height: 16px; margin: 0; flex: none; }
  .progress-wrap { display: none; margin-top: 16px; }
  .progress-wrap.visible { display: block; }
  .progress-track {
    height: 14px;
    border: 1.5px solid var(--line);
    border-radius: 5px;
    background: var(--paper);
    overflow: hidden;
  }
  .progress-fill {
    height: 100%;
    width: 0%;
    background: var(--orange);
    transition: width 0.15s ease;
  }
  .progress-text { font-size: 13px; color: var(--muted); margin-top: 7px; }
  .file-message { font-size: 14px; font-weight: 600; color: var(--green); margin: 14px 0 0; }
  .file-message:empty { display: none; }

  .table-scroll { overflow-x: auto; }
  table.files { width: 100%; border-collapse: collapse; font-size: 14px; }
  table.files th {
    text-align: left;
    font-family: var(--mono);
    font-size: 11.5px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--muted);
    padding: 0 10px 8px 0;
    border-bottom: 1.5px solid var(--line);
    white-space: nowrap;
  }
  table.files td {
    padding: 12px 10px 12px 0;
    border-bottom: 1px solid var(--dots);
    vertical-align: middle;
  }
  table.files tr:last-child td { border-bottom: none; }
  .file-name { font-weight: 700; color: var(--ink); word-break: break-all; }
  .file-modified { color: var(--muted); font-size: 12.5px; margin-top: 1px; }
  .file-size { color: var(--body); font-family: var(--mono); font-size: 13px; white-space: nowrap; }
  .file-actions { white-space: nowrap; text-align: right; padding-right: 0 !important; }
  .file-actions .btn { margin-left: 8px; }
  .empty-state {
    color: var(--muted);
    font-size: 14px;
    border: 1.5px dashed var(--line);
    border-radius: 10px;
    background: var(--cream-2);
    padding: 18px 16px;
    text-align: center;
  }

  /* Agent */
  .examples { display: flex; flex-wrap: wrap; gap: 9px; margin-top: 12px; }
  .example-btn {
    border: 1.5px solid var(--line);
    background: var(--paper);
    color: var(--ink);
    border-radius: 8px;
    padding: 7px 12px;
    font-size: 13.5px;
    font-weight: 600;
    text-align: left;
    box-shadow: 2px 2px 0 var(--line);
    transition: transform 0.12s, box-shadow 0.12s;
  }
  .example-btn:hover:not(:disabled) {
    background: var(--yellow);
    transform: translate(-1px, -1px);
    box-shadow: 3px 3px 0 var(--line);
  }
  .example-btn:active:not(:disabled) {
    transform: translate(1px, 1px);
    box-shadow: 1px 1px 0 var(--line);
  }
  .ask-row {
    display: flex;
    align-items: center;
    gap: 14px;
    margin-top: 16px;
    flex-wrap: wrap;
  }
  .ask-row .btn { padding: 10px 28px; }
  .model-line { color: var(--muted); font-size: 13px; font-family: var(--mono); }
  .log {
    border: 1.5px solid var(--line);
    background: var(--dark-bg);
    color: var(--dark-text);
    border-radius: 10px;
    box-shadow: 4px 4px 0 rgba(21, 21, 21, 0.35);
    padding: 6px 16px;
    min-height: 150px;
    font-size: 14px;
  }
  .log-placeholder { color: var(--dark-muted); padding: 12px 0; margin: 0; }
  .step { padding: 11px 0; border-bottom: 1px solid #33332c; }
  .step:last-child { border-bottom: none; }
  .step-tool {
    font-family: var(--mono);
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--yellow);
    margin-bottom: 3px;
    word-break: break-all;
  }
  .step-result { white-space: pre-wrap; word-break: break-word; color: var(--dark-text); }
  .summary-box { display: none; margin-top: 18px; }
  .summary-box.visible { display: block; }
  .summary-text {
    white-space: pre-wrap;
    word-break: break-word;
    margin: 0;
    background: #fff3cf;
    border: 1.5px solid var(--line);
    border-radius: 10px;
    padding: 13px 15px;
    color: var(--ink);
  }
  .outputs { display: none; margin-top: 18px; }
  .outputs.visible { display: block; }
  .output-list { display: flex; flex-direction: column; gap: 9px; }
  .output-link {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 14px;
    border: 1.5px solid var(--line);
    border-radius: 8px;
    padding: 10px 14px;
    text-decoration: none;
    color: var(--ink);
    background: var(--paper);
    box-shadow: 3px 3px 0 var(--line);
    transition: transform 0.12s, box-shadow 0.12s;
  }
  .output-link:hover {
    color: var(--ink);
    background: var(--yellow);
    transform: translate(-1px, -1px);
    box-shadow: 4px 4px 0 var(--line);
  }
  .output-name { font-weight: 700; word-break: break-all; }
  .output-meta { color: var(--body); font-size: 13px; font-weight: 600; white-space: nowrap; }

  footer.site {
    margin-top: 40px;
    padding-top: 18px;
    border-top: 1.5px solid var(--line);
    color: var(--muted);
    font-size: 13.5px;
    display: flex;
    justify-content: space-between;
    gap: 16px;
    flex-wrap: wrap;
  }
  footer.site a { color: var(--muted); }

  @media (max-width: 880px) {
    .panels { grid-template-columns: minmax(0, 1fr); }
    .panel { padding: 20px; }
  }
  @media (max-width: 560px) {
    .wrap { padding: 0 16px 40px; }
    header.site { padding-top: 16px; }
    .header-inner { margin: 0 16px; padding: 12px 14px; }
    .session { width: 100%; justify-content: space-between; }
    .session-meta { text-align: left; }
    .auth-shell, .wizard-shell { margin-top: 26px; }
    .card { padding: 22px 18px; }
    .auth-actions, .wizard-actions { flex-direction: column; }
    .wizard-actions .btn { min-width: 0; width: 100%; }
    .file-actions .btn { display: block; margin: 0 0 8px auto; }
    .ask-row .btn { width: 100%; }
    .wizard-step { padding: 12px; }
  }
</style>
</head>
<body>

<header class="site">
  <div class="header-inner">
    <div class="brand">
      <div class="brand-mark" aria-hidden="true">P</div>
      <div>
        <h1 class="wordmark">Pocket Sprite</h1>
        <p class="tagline">Your own small computer in the cloud, for your files.</p>
      </div>
    </div>
    <div class="session" id="sessionBox">
      <div class="session-meta">
        <div class="session-user" id="sessionUser"></div>
        <div class="session-sprite" id="sessionSprite"></div>
      </div>
      <button type="button" class="btn btn-small btn-yellow" id="repairBtn">Repair Sprite</button>
      <button type="button" class="btn btn-small" id="signOutBtn">Sign out</button>
    </div>
  </div>
</header>

<main class="wrap">

  <!-- Auth view -->
  <section id="authView" class="auth-shell">
    <div class="card">
      <span class="sec-label">Get started</span>
      <h2>Sign in</h2>
      <p class="lede">Upload files to your Sprite, then ask for what you
        need in plain words. Galleries, merged PDFs, resized images,
        small scripts: it does the work on its own machine.</p>
      <form id="authForm" novalidate>
        <div class="field">
          <label class="field-label" for="username">Username</label>
          <input type="text" id="username" autocomplete="username"
                 autocapitalize="none" spellcheck="false" required>
        </div>
        <div class="field">
          <label class="field-label" for="password">Password</label>
          <input type="password" id="password"
                 autocomplete="current-password" required>
        </div>
        <div class="field">
          <label class="field-label" for="inviteCode">Invite code
            <span class="field-hint">(only for creating an account)</span></label>
          <input type="text" id="inviteCode" autocomplete="off"
                 autocapitalize="none" spellcheck="false">
        </div>
        <div class="auth-actions">
          <button type="submit" class="btn btn-primary" id="signInBtn">Sign in</button>
          <button type="button" class="btn" id="registerBtn">Create account</button>
        </div>
        <div class="error-box" id="authError" role="alert"></div>
      </form>
      <div class="auth-note">
        <strong>Used Pocket Sprite before passwords?</strong>
        Create an account with the same username you used then, and your
        existing Sprite and its files are claimed to your new account.
      </div>
    </div>
  </section>

  <!-- Onboarding wizard view -->
  <section id="wizardView" class="wizard-shell">
    <div class="card">
      <span class="sec-label blue">Setting up</span>
      <h2 id="wizardTitle">Setting up your Sprite</h2>
      <p class="lede" id="wizardLede">We are creating your own small
        computer and installing the agent on it. This takes a minute
        or two, and you can safely refresh this page: setup carries
        on and this screen picks up where it left off.</p>
      <p class="wizard-sprite" id="wizardSprite"></p>
      <ol class="wizard-steps" id="wizardSteps" aria-live="polite"></ol>
      <div class="error-box" id="wizardError" role="alert"></div>
      <p class="wizard-note" id="wizardNote">Keep this tab open if you
        can. If anything fails, you can retry right here, nothing is
        lost.</p>
      <div class="wizard-actions">
        <button type="button" class="btn btn-yellow" id="wizardRetryBtn">Retry setup</button>
        <button type="button" class="btn btn-primary" id="wizardContinueBtn" disabled>Continue to your files</button>
      </div>
    </div>
  </section>

  <!-- App view -->
  <section id="appView">
    <p class="status-line" id="statusLine" aria-live="polite"></p>

    <div class="panels">

      <!-- Files panel -->
      <div class="panel" id="filesPanel">
        <span class="sec-label">Files</span>
        <div class="panel-head">
          <div>
            <h2>Your files</h2>
            <p>Stored on your Sprite, ready for the agent.</p>
          </div>
          <button type="button" class="btn btn-small" id="refreshBtn">Refresh</button>
        </div>

        <div class="upload-box">
          <div class="drop-zone" id="dropZone">
            <input type="file" id="fileInput" multiple hidden>
            <button type="button" class="btn btn-primary" id="uploadBtn">Choose files</button>
            <span>or drop files here to upload</span>
          </div>
          <label class="check-row" for="extractZip">
            <input type="checkbox" id="extractZip" checked>
            <span>Extract zip files after upload</span>
          </label>
          <div class="progress-wrap" id="progressWrap">
            <div class="progress-track">
              <div class="progress-fill" id="progressBar"></div>
            </div>
            <div class="progress-text" id="progressText" role="status"></div>
            <div id="uploadQueue"></div>
          </div>
        </div>
        <p class="file-message" id="fileMessage" aria-live="polite"></p>
        <div class="error-box" id="fileError" role="alert"></div>

        <p class="panel-section-label">On your Sprite</p>
        <div class="empty-state" id="filesEmpty">
          No files yet. Upload something above, a zip of photos or a few
          PDFs is a good start.
        </div>
        <div class="table-scroll" id="filesTableWrap" style="display:none">
          <table class="files">
            <thead>
              <tr>
                <th scope="col">Name</th>
                <th scope="col">Size</th>
                <th scope="col" style="text-align:right">Actions</th>
              </tr>
            </thead>
            <tbody id="fileList"></tbody>
          </table>
        </div>
      </div>

      <!-- Agent panel -->
      <div class="panel" id="agentPanel">
        <span class="sec-label blue">Agent</span>
        <div class="panel-head">
          <div>
            <h2>Ask the agent</h2>
            <p>Ask in plain words. It works on your Sprite and reports back.</p>
          </div>
        </div>

        <label class="field-label" for="prompt">What would you like done?</label>
        <textarea id="prompt"
          placeholder="For example: make a gallery page from the photos, or merge the PDFs into one file."></textarea>

        <div class="examples" id="examples">
          <button type="button" class="example-btn"
            data-prompt="Make a gallery page from the photos">Make a gallery</button>
          <button type="button" class="example-btn"
            data-prompt="Merge all the PDFs into one file">Merge PDFs</button>
          <button type="button" class="example-btn"
            data-prompt="Resize every image to 800px wide">Resize images</button>
          <button type="button" class="example-btn"
            data-prompt="What files do I have? List them with sizes.">List files</button>
          <button type="button" class="example-btn"
            data-prompt="Install cowsay and make a text file with a greeting">Install cowsay and make a text file with a greeting</button>
        </div>

        <div class="ask-row">
          <button type="button" class="btn btn-dark" id="askBtn">Ask</button>
          <button type="button" class="btn" id="cancelBtn" hidden>Cancel</button>
          <span class="model-line" id="modelInfo"></span>
        </div>
        <div class="error-box" id="agentError" role="alert"></div>

        <p class="panel-section-label">Activity</p>
        <div class="log" id="log" aria-live="polite">
          <p class="log-placeholder">Nothing yet. Upload a file or pick an
            example above, and each step the agent takes will show here.</p>
        </div>

        <div class="summary-box" id="summaryBox">
          <p class="panel-section-label">Summary</p>
          <p class="summary-text" id="summary"></p>
        </div>

        <div class="outputs" id="outputsBox">
          <p class="panel-section-label">Outputs</p>
          <div class="output-list" id="outputs"></div>
        </div>
      </div>

    </div>
  </section>

  <footer class="site">
    <span>Pocket Sprite. One small computer per person.</span>
    <span>Your files stay on your Sprite until you delete them.</span>
    <span>Design inspired by <a href="https://posthog.com" target="_blank" rel="noopener">PostHog</a></span>
  </footer>
</main>

<script>
(function () {
  "use strict";

  var STEP_DEFS = [
    { id: "account", label: "Account created" },
    { id: "creating", label: "Creating your Sprite" },
    { id: "installing", label: "Installing the agent" },
    { id: "connecting", label: "Connecting the model" },
    { id: "ready", label: "Ready" }
  ];
  var STATE_MARKERS = {
    done: "Done",
    active: "Working",
    pending: "Waiting",
    failed: "Failed"
  };
  var IN_PROGRESS = { creating: true, installing: true, connecting: true };

  var currentUser = null;
  var currentSprite = null;
  var currentSpriteStatus = null;
  var authBusy = false;
  var setupBusy = false;
  var fileBusy = false;
  var askBusy = false;
  var onboardingBusy = false;
  var wizardReady = false;
  var wizardFailed = false;
  var pollTimer = null;

  function el(id) { return document.getElementById(id); }

  var authView = el("authView");
  var wizardView = el("wizardView");
  var appView = el("appView");
  var sessionBox = el("sessionBox");
  var sessionUser = el("sessionUser");
  var sessionSprite = el("sessionSprite");
  var statusLine = el("statusLine");
  var authError = el("authError");
  var wizardError = el("wizardError");
  var fileError = el("fileError");
  var agentError = el("agentError");
  var fileMessage = el("fileMessage");
  var logBox = el("log");
  var summaryBox = el("summaryBox");
  var summaryEl = el("summary");
  var outputsBox = el("outputsBox");
  var outputsEl = el("outputs");
  var modelInfo = el("modelInfo");

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function humanSize(bytes) {
    var n = Number(bytes);
    if (!isFinite(n) || n < 0) { return ""; }
    if (n < 1024) { return n + " B"; }
    var units = ["KB", "MB", "GB", "TB"];
    var value = n;
    var unit = "B";
    for (var i = 0; i < units.length && value >= 1024; i++) {
      value = value / 1024;
      unit = units[i];
    }
    var text = value >= 100 ? String(Math.round(value)) : value.toFixed(1);
    if (text.slice(-2) === ".0") { text = text.slice(0, -2); }
    return text + " " + unit;
  }

  function formatModified(value) {
    if (value == null || value === "") { return ""; }
    var date = new Date(value);
    if (isNaN(date.getTime())) { return String(value); }
    return date.toLocaleString(undefined, {
      year: "numeric", month: "short", day: "numeric",
      hour: "numeric", minute: "2-digit"
    });
  }

  function showError(box, message) {
    box.textContent = message || "";
    box.className = "error-box" + (message ? " visible" : "");
  }

  function setStatus(html) {
    statusLine.innerHTML = html || "";
    statusLine.className = "status-line" + (html ? " visible" : "");
  }

  function repairHint(err) {
    var message = (err && err.message) || "Something went wrong.";
    if (message.indexOf("Repair Sprite") === -1) {
      message += " Try the Repair Sprite button at the top of the page.";
    }
    return message;
  }

  function updateButtons() {
    el("signInBtn").disabled = authBusy;
    el("registerBtn").disabled = authBusy;
    el("signOutBtn").disabled = authBusy || setupBusy || fileBusy || askBusy;
    el("repairBtn").disabled = authBusy || setupBusy || fileBusy || askBusy
      || onboardingBusy;
    el("wizardRetryBtn").disabled = onboardingBusy;
    el("wizardContinueBtn").disabled = !wizardReady || onboardingBusy;
    var filesDisabled = setupBusy || fileBusy;
    el("uploadBtn").disabled = filesDisabled;
    el("refreshBtn").disabled = filesDisabled;
    el("fileInput").disabled = filesDisabled;
    el("extractZip").disabled = filesDisabled;
    var deleteBtns = document.querySelectorAll(".delete-btn");
    for (var i = 0; i < deleteBtns.length; i++) {
      deleteBtns[i].disabled = filesDisabled;
    }
    el("askBtn").disabled = setupBusy || askBusy;
    el("cancelBtn").hidden = !askBusy;
    el("prompt").disabled = askBusy;
    var examples = document.querySelectorAll(".example-btn");
    for (var j = 0; j < examples.length; j++) {
      examples[j].disabled = setupBusy || askBusy;
    }
  }

  function api(path, options) {
    options = options || {};
    var init = {
      method: options.method || "GET",
      credentials: "same-origin",
      headers: {}
    };
    if (options.body !== undefined) {
      init.headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(options.body);
    }
    return fetch(path, init).then(function (response) {
      return response.text().then(function (text) {
        var data = {};
        if (text) {
          try { data = JSON.parse(text); } catch (e) { data = {}; }
        }
        if (!response.ok) {
          var err = new Error(data.error || ("Request failed (" + response.status + ")"));
          err.status = response.status;
          throw err;
        }
        return data;
      });
    });
  }

  function downloadUrl(path) {
    return "/api/files/download?path=" + encodeURIComponent(path);
  }

  function renderSession() {
    if (!currentUser) {
      sessionBox.className = "session";
      return;
    }
    sessionBox.className = "session visible";
    sessionUser.textContent = currentUser.username || "";
    sessionSprite.textContent = currentSprite
      ? "Sprite: " + currentSprite
      : "Sprite not set up yet";
  }

  function setCurrentUser(user) {
    currentUser = user || {};
    currentSprite = currentUser.sprite || null;
    currentSpriteStatus = currentUser.sprite_status || null;
    renderSession();
  }

  /* Onboarding wizard */

  function fallbackSteps(status) {
    var order = STEP_DEFS.map(function (step) { return step.id; });
    var current = order.indexOf(status);
    if (status === "ready") { current = order.length; }
    if (current < 0) { current = 1; }
    return STEP_DEFS.map(function (step, index) {
      var state = "pending";
      if (status === "ready" || index < current) { state = "done"; }
      else if (index === current) {
        state = status === "failed" ? "failed" : "active";
      }
      return { id: step.id, label: step.label, state: state };
    });
  }

  function renderWizard(data) {
    data = data || {};
    var status = data.status || currentSpriteStatus || "not_started";
    currentSpriteStatus = status;
    if (data.sprite) {
      currentSprite = data.sprite;
      if (currentUser) { currentUser.sprite = data.sprite; }
    }
    if (currentUser) { currentUser.sprite_status = status; }
    renderSession();

    var spriteBox = el("wizardSprite");
    if (currentSprite) {
      spriteBox.innerHTML = "<span class=\\"wizard-sprite-label\\">Your Sprite</span>"
        + escapeHtml(currentSprite);
      spriteBox.className = "wizard-sprite visible";
    } else {
      spriteBox.textContent = "";
      spriteBox.className = "wizard-sprite";
    }

    var steps = Array.isArray(data.steps) && data.steps.length
      ? data.steps
      : fallbackSteps(status);
    var html = "";
    steps.forEach(function (step) {
      var state = STATE_MARKERS[step.state] ? step.state : "pending";
      html += "<li class=\\"wizard-step is-" + state + "\\">"
        + "<span class=\\"wizard-step-label\\">"
        + escapeHtml(step.label || step.id || "") + "</span>"
        + "<span class=\\"wizard-step-marker\\">"
        + STATE_MARKERS[state] + "</span></li>";
    });
    el("wizardSteps").innerHTML = html;

    wizardReady = status === "ready";
    wizardFailed = status === "failed";
    el("wizardTitle").textContent = wizardReady
      ? "Your Sprite is ready"
      : (wizardFailed ? "Setup hit a problem" : "Setting up your Sprite");
    el("wizardLede").textContent = wizardReady
      ? "Everything is installed and connected. Continue to your files whenever you are ready."
      : (wizardFailed
          ? "Something went wrong during setup. The step that failed is marked below. Retry and setup will pick up again."
          : "We are creating your own small computer and installing the agent on it. This takes a minute or two, and you can safely refresh this page: setup carries on and this screen picks up where it left off.");
    el("wizardNote").textContent = wizardReady
      ? "Your Sprite keeps running between visits, and your files stay on it."
      : "Keep this tab open if you can. If anything fails, you can retry right here, nothing is lost.";
    showError(wizardError, wizardFailed
      ? (data.error || "Setup failed. Please retry.")
      : "");
    el("wizardRetryBtn").className = "btn btn-yellow"
      + (wizardFailed ? " visible" : "");
    updateButtons();
    return status;
  }

  function stopPolling() {
    if (pollTimer !== null) {
      clearTimeout(pollTimer);
      pollTimer = null;
    }
  }

  function schedulePoll() {
    stopPolling();
    pollTimer = setTimeout(pollOnboarding, 2000);
  }

  function pollOnboarding() {
    pollTimer = null;
    api("/api/onboarding/status")
      .then(function (data) {
        var status = renderWizard(data);
        if (status === "not_started") {
          startOnboarding();
        } else if (status !== "ready" && status !== "failed") {
          schedulePoll();
        }
      })
      .catch(function (err) {
        if (err.status === 401) {
          showAuth();
          return;
        }
        showError(wizardError, "Could not check setup progress: "
          + err.message + " Retrying automatically.");
        schedulePoll();
      });
  }

  function startOnboarding() {
    stopPolling();
    onboardingBusy = true;
    wizardReady = false;
    wizardFailed = false;
    showError(wizardError, "");
    el("wizardRetryBtn").className = "btn btn-yellow";
    renderWizard({
      status: IN_PROGRESS[currentSpriteStatus]
        ? currentSpriteStatus : "creating",
      sprite: currentSprite
    });
    updateButtons();
    return api("/api/onboarding/start", { method: "POST", body: {} })
      .then(function (data) {
        onboardingBusy = false;
        var status = renderWizard(data);
        if (status !== "ready" && status !== "failed") {
          schedulePoll();
        }
      })
      .catch(function (err) {
        onboardingBusy = false;
        if (err.status === 401) {
          showAuth();
          return;
        }
        wizardFailed = true;
        el("wizardTitle").textContent = "Setup hit a problem";
        showError(wizardError, "Could not start setup: " + err.message);
        el("wizardRetryBtn").className = "btn btn-yellow visible";
        updateButtons();
      });
  }

  function showWizard(user, mode) {
    if (user) { setCurrentUser(user); }
    authView.style.display = "none";
    appView.style.display = "none";
    wizardView.style.display = "block";
    renderSession();
    wizardReady = false;
    wizardFailed = false;
    renderWizard({
      status: currentSpriteStatus || "not_started",
      sprite: currentSprite
    });
    if (mode === "poll") {
      stopPolling();
      pollOnboarding();
    } else {
      startOnboarding();
    }
  }

  function routeUser(user) {
    setCurrentUser(user);
    if (currentSprite && currentSpriteStatus === "ready") {
      showApp(currentUser);
    } else if (IN_PROGRESS[currentSpriteStatus]) {
      showWizard(currentUser, "poll");
    } else {
      showWizard(currentUser, "start");
    }
  }

  /* Files and agent */

  function renderFiles(files) {
    files = Array.isArray(files) ? files : [];
    var empty = el("filesEmpty");
    var wrap = el("filesTableWrap");
    var tbody = el("fileList");
    if (!files.length) {
      empty.style.display = "block";
      wrap.style.display = "none";
      tbody.innerHTML = "";
      return;
    }
    empty.style.display = "none";
    wrap.style.display = "block";
    var html = "";
    files.forEach(function (file) {
      var path = file.path || "";
      var modified = formatModified(file.modified);
      html += "<tr>"
        + "<td><div class=\\"file-name\\">" + escapeHtml(path) + "</div>"
        + (modified
            ? "<div class=\\"file-modified\\">" + escapeHtml(modified) + "</div>"
            : "")
        + "</td>"
        + "<td class=\\"file-size\\">" + escapeHtml(humanSize(file.size)) + "</td>"
        + "<td class=\\"file-actions\\">"
        + "<a class=\\"btn btn-small btn-yellow\\" href=\\""
        + escapeHtml(downloadUrl(path)) + "\\">Download</a>"
        + "<button type=\\"button\\" class=\\"btn btn-small btn-danger delete-btn\\""
        + " data-path=\\"" + escapeHtml(path) + "\\">Delete</button>"
        + "</td></tr>";
    });
    tbody.innerHTML = html;
    var buttons = tbody.querySelectorAll(".delete-btn");
    for (var i = 0; i < buttons.length; i++) {
      buttons[i].addEventListener("click", function () {
        deleteFile(this.getAttribute("data-path"));
      });
    }
    updateButtons();
  }

  function loadFiles() {
    return api("/api/files").then(function (data) {
      if (data.sprite) { currentSprite = data.sprite; }
      renderSession();
      renderFiles(data.files);
      return data;
    });
  }

  function ensureSprite() {
    if (currentSprite && currentSpriteStatus === "ready") {
      return Promise.resolve(currentSprite);
    }
    setupBusy = true;
    updateButtons();
    setStatus("<strong>Setting up your Sprite, this can take a minute.</strong>"
      + " Hang tight, this only happens the first time.");
    return api("/api/sprite/ensure", { method: "POST", body: {} })
      .then(function (data) {
        if (data.sprite) { currentSprite = data.sprite; }
        currentSpriteStatus = "ready";
        if (currentUser) {
          currentUser.sprite = currentSprite;
          currentUser.sprite_status = "ready";
        }
        renderSession();
        setStatus("Your Sprite is ready"
          + (currentSprite ? ": <strong>" + escapeHtml(currentSprite) + "</strong>" : "")
          + ". Upload a file or ask the agent for something.");
        return currentSprite;
      })
      .catch(function (err) {
        throw new Error(repairHint(err));
      })
      .finally(function () {
        setupBusy = false;
        updateButtons();
      });
  }

  function showAuth() {
    stopPolling();
    currentUser = null;
    currentSprite = null;
    currentSpriteStatus = null;
    wizardReady = false;
    wizardFailed = false;
    authView.style.display = "block";
    wizardView.style.display = "none";
    appView.style.display = "none";
    renderSession();
    updateButtons();
  }

  function showApp(user) {
    stopPolling();
    if (user) { setCurrentUser(user); }
    authView.style.display = "none";
    wizardView.style.display = "none";
    appView.style.display = "block";
    renderSession();
    showError(fileError, "");
    showError(agentError, "");
    fileMessage.textContent = "";
    el("progressWrap").classList.remove("visible");
    el("uploadQueue").replaceChildren();
    setStatus("Loading your files...");
    var start = currentSprite
      ? loadFiles()
      : ensureSprite().then(loadFiles);
    start.then(function () {
      if (currentSprite) {
        setStatus("Your Sprite is ready: <strong>"
          + escapeHtml(currentSprite) + "</strong>.");
      }
    }).catch(function (err) {
      setStatus("");
      showError(fileError, repairHint(err));
    });
  }

  function authRequest(path) {
    var username = el("username").value.trim();
    var password = el("password").value;
    if (!username || !password) {
      showError(authError, "Enter a username and a password.");
      return;
    }
    authBusy = true;
    updateButtons();
    showError(authError, "");
    var body = { username: username, password: password };
    var isRegister = path === "/api/register";
    if (isRegister) {
      body.invite_code = el("inviteCode").value.trim();
    }
    api(path, { method: "POST", body: body })
      .then(function (data) {
        el("password").value = "";
        var user = data.user || data;
        if (isRegister) {
          showWizard(user, "start");
        } else {
          routeUser(user);
        }
      })
      .catch(function (err) {
        showError(authError, err.message);
      })
      .finally(function () {
        authBusy = false;
        updateButtons();
      });
  }

  el("authForm").addEventListener("submit", function (event) {
    event.preventDefault();
    authRequest("/api/login");
  });
  el("registerBtn").addEventListener("click", function () {
    authRequest("/api/register");
  });

  el("wizardRetryBtn").addEventListener("click", function () {
    startOnboarding();
  });
  el("wizardContinueBtn").addEventListener("click", function () {
    if (!wizardReady) { return; }
    showApp(currentUser);
  });
  el("repairBtn").addEventListener("click", function () {
    showWizard(currentUser, "start");
  });

  el("signOutBtn").addEventListener("click", function () {
    stopPolling();
    authBusy = true;
    updateButtons();
    api("/api/logout", { method: "POST", body: {} })
      .catch(function () { return null; })
      .then(function () {
        renderFiles([]);
        logBox.innerHTML = "<p class=\\"log-placeholder\\">Nothing yet. "
          + "Upload a file or pick an example above, and each step the "
          + "agent takes will show here.</p>";
        summaryBox.className = "summary-box";
        outputsBox.className = "outputs";
        modelInfo.textContent = "";
        el("prompt").value = "";
        showAuth();
      })
      .finally(function () {
        authBusy = false;
        updateButtons();
      });
  });

  el("refreshBtn").addEventListener("click", function () {
    fileBusy = true;
    updateButtons();
    showError(fileError, "");
    loadFiles()
      .then(function () { fileMessage.textContent = "File list refreshed."; })
      .catch(function (err) { showError(fileError, repairHint(err)); })
      .finally(function () {
        fileBusy = false;
        updateButtons();
      });
  });

  function uploadOne(file, extract, onProgress) {
    return new Promise(function (resolve, reject) {
      var url = "/api/files/upload?list=0&name=" + encodeURIComponent(file.name)
        + (extract ? "&extract=1" : "");
      var xhr = new XMLHttpRequest();
      xhr.open("POST", url, true);
      xhr.withCredentials = true;
      xhr.setRequestHeader("Content-Type", "application/octet-stream");
      xhr.upload.addEventListener("progress", function (event) {
        if (event.lengthComputable) { onProgress(event.loaded); }
      });
      xhr.addEventListener("load", function () {
        var data = {};
        try { data = JSON.parse(xhr.responseText || "{}"); } catch (e) { data = {}; }
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(data);
        } else {
          reject(new Error(data.error
            || ("Upload failed (" + xhr.status + ") for " + file.name)));
        }
      });
      xhr.addEventListener("error", function () {
        reject(new Error("Upload failed for " + file.name
          + ". Check your connection and try again."));
      });
      xhr.addEventListener("abort", function () {
        reject(new Error("Upload cancelled for " + file.name));
      });
      xhr.send(file);
    });
  }

  var drop = el("dropZone");
  var picker = el("fileInput");
  el("uploadBtn").addEventListener("click", function () { picker.click(); });
  picker.addEventListener("change", function () {
    startUpload(Array.from(picker.files));
    picker.value = "";
  });
  drop.addEventListener("dragover", function (event) {
    event.preventDefault();
    if (!picker.disabled) { drop.classList.add("dragging"); }
  });
  drop.addEventListener("dragleave", function (event) {
    if (!drop.contains(event.relatedTarget)) { drop.classList.remove("dragging"); }
  });
  drop.addEventListener("drop", function (event) {
    event.preventDefault();
    drop.classList.remove("dragging");
    startUpload(Array.from(event.dataTransfer.files));
  });

  async function startUpload(files) {
    if (!files.length || picker.disabled) { return; }
    fileBusy = true;
    updateButtons();
    showError(fileError, "");
    fileMessage.textContent = "";
    var extract = el("extractZip").checked;
    var queue = el("uploadQueue");
    var summary = el("progressText");
    queue.replaceChildren();
    var statuses = files.map(function (file) {
      var row = document.createElement("div");
      row.className = "upload-row";
      var label = document.createElement("span");
      label.textContent = file.name;
      label.title = file.name;
      var status = document.createElement("strong");
      status.textContent = "Queued";
      row.append(label, status);
      queue.append(row);
      return status;
    });
    var next = 0;
    var saved = 0;
    var errors = [];
    var extracted = [];
    function progress() {
      summary.textContent = saved + " of " + files.length + " saved to your Sprite";
      el("progressBar").style.width = (100 * saved / files.length) + "%";
    }
    async function worker() {
      while (next < files.length) {
        var index = next++;
        var file = files[index];
        var status = statuses[index];
        var unzip = extract && file.name.toLowerCase().endsWith(".zip");
        status.textContent = "Sending…";
        try {
          var data = await uploadOne(file, unzip, function (loaded) {
            status.textContent = loaded >= file.size
              ? (unzip ? "Saving and extracting…" : "Saving…")
              : "Sending " + Math.floor(100 * loaded / file.size) + "%";
          });
          status.textContent = "Saved";
          if (unzip) { extracted.push(data.result); }
          saved++;
          progress();
        } catch (err) {
          status.textContent = "Failed";
          errors.push(file.name + " — " + err.message);
        }
      }
    }

    el("progressWrap").classList.add("visible");
    summary.textContent = "Preparing your Sprite…";
    el("progressBar").style.width = "0%";
    try {
      await ensureSprite();
      progress();
      // Preserve overwrite order when two inputs might target the same path.
      var names = files.map(function (f) { return f.name.trim(); });
      var sequential = new Set(names).size !== files.length ||
        (extract && names.some(function (name) { return name.toLowerCase().endsWith(".zip"); }));
      var count = sequential ? 1 : Math.min(3, files.length);
      await Promise.all(Array.from({length: count}, worker));
      summary.textContent = "Refreshing files…";
      await loadFiles();
      if (!errors.length) {
        fileMessage.textContent = extracted.join(" ") || (saved === 1
          ? "Uploaded " + files[0].name + "." : "Uploaded " + saved + " files.");
      }
    } catch (err) {
      errors.push(repairHint(err));
    } finally {
      progress();
      if (errors.length) { showError(fileError, errors.join(" ")); }
      else { el("progressWrap").classList.remove("visible"); }
      fileBusy = false;
      updateButtons();
    }
  }

  function deleteFile(path) {
    if (!path || fileBusy || setupBusy) { return; }
    if (!window.confirm("Delete " + path + " from your Sprite?")) { return; }
    fileBusy = true;
    updateButtons();
    showError(fileError, "");
    api("/api/files/delete", { method: "POST", body: { path: path } })
      .then(function (data) {
        if (Array.isArray(data.files)) {
          renderFiles(data.files);
        } else {
          return loadFiles();
        }
        fileMessage.textContent = "Deleted " + path + ".";
      })
      .catch(function (err) { showError(fileError, err.message); })
      .finally(function () {
        fileBusy = false;
        updateButtons();
      });
  }

  function renderSteps(steps) {
    if (!Array.isArray(steps) || !steps.length) {
      logBox.innerHTML = "<p class=\\"log-placeholder\\">The agent "
        + "finished without reporting any steps.</p>";
      return;
    }
    var html = "";
    steps.forEach(function (step) {
      html += "<div class=\\"step\\">"
        + "<div class=\\"step-tool\\">" + escapeHtml(step.tool || "step") + "</div>"
        + "<div class=\\"step-result\\">" + escapeHtml(step.result || "") + "</div>"
        + "</div>";
    });
    logBox.innerHTML = html;
  }

  function renderOutputs(outputs) {
    if (!Array.isArray(outputs) || !outputs.length) {
      outputsBox.className = "outputs";
      outputsEl.innerHTML = "";
      return;
    }
    var html = "";
    outputs.forEach(function (output) {
      var path = output.path || "";
      var size = humanSize(output.size);
      html += "<a class=\\"output-link\\" href=\\""
        + escapeHtml(downloadUrl(path)) + "\\">"
        + "<span class=\\"output-name\\">" + escapeHtml(path) + "</span>"
        + "<span class=\\"output-meta\\">"
        + (size ? escapeHtml(size) + " - " : "")
        + "Download</span></a>";
    });
    outputsEl.innerHTML = html;
    outputsBox.className = "outputs visible";
  }

  function ask(prompt) {
    prompt = String(prompt || "").trim();
    if (!prompt) {
      showError(agentError, "Type a request first, or pick an example.");
      el("prompt").focus();
      return;
    }
    askBusy = true;
    updateButtons();
    showError(agentError, "");
    summaryBox.className = "summary-box";
    outputsBox.className = "outputs";
    modelInfo.textContent = "";
    logBox.innerHTML = "<p class=\\"log-placeholder\\">Working on it. "
      + "The agent is running on your Sprite, this can take a little "
      + "while.</p>";

    ensureSprite().then(function () {
      return api("/api/ask", { method: "POST", body: { prompt: prompt } });
    }).then(function (data) {
      renderSteps(data.steps);
      if (data.summary) {
        summaryEl.textContent = data.summary;
        summaryBox.className = "summary-box visible";
      }
      renderOutputs(data.outputs);
      if (data.model) {
        modelInfo.textContent = "Model: " + data.model
          + (data.model_calls ? " (" + data.model_calls + " model calls)" : "");
      }
      if (Array.isArray(data.outputs) && data.outputs.length) {
        loadFiles().catch(function () { return null; });
      }
    }).catch(function (err) {
      logBox.innerHTML = "<p class=\\"log-placeholder\\">That run did "
        + "not finish. The error is shown above the activity log.</p>";
      showError(agentError, repairHint(err));
    }).finally(function () {
      clearInterval(askTimer);
      askBusy = false;
      updateButtons();
    });
  }

  el("askBtn").addEventListener("click", function () {
    ask(el("prompt").value);
  });
  el("cancelBtn").addEventListener("click", function () {
    el("cancelBtn").disabled = true;
    api("/api/ask/cancel", { method: "POST", body: {} })
      .catch(function () { return null; })
      .finally(function () { el("cancelBtn").disabled = false; });
  });
  el("prompt").addEventListener("keydown", function (event) {
    if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
      ask(el("prompt").value);
    }
  });
  var exampleButtons = document.querySelectorAll(".example-btn");
  for (var i = 0; i < exampleButtons.length; i++) {
    exampleButtons[i].addEventListener("click", function () {
      var prompt = this.getAttribute("data-prompt") || "";
      el("prompt").value = prompt;
      ask(prompt);
    });
  }

  updateButtons();
  api("/api/me")
    .then(function (data) {
      if (data && data.user) {
        routeUser(data.user);
      } else {
        showAuth();
      }
    })
    .catch(function () {
      showAuth();
    });
})();
</script>
</body>
</html>
"""
