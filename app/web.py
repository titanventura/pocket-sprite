"""The one-page web UI. Plain HTML, CSS and JS, no build step."""

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pocket Sprite</title>
<style>
  :root {
    --bg: #faf7f2;
    --surface: #ffffff;
    --surface-soft: #fcfaf7;
    --ink: #1c1917;
    --muted: #6b6259;
    --faint: #8a8178;
    --border: #e5ddd2;
    --border-strong: #d6cbbc;
    --accent: #b3401e;
    --accent-dark: #93320f;
    --accent-soft: #fdf1ec;
    --error-bg: #fdf2f2;
    --error-border: #efc9c9;
    --error-ink: #8f1d1d;
    --ok-ink: #2f5d3a;
    --radius: 8px;
  }
  * { box-sizing: border-box; }
  html { -webkit-text-size-adjust: 100%; }
  body {
    margin: 0;
    background: var(--bg);
    color: var(--ink);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
      Helvetica, Arial, sans-serif;
    font-size: 15px;
    line-height: 1.55;
  }
  a { color: var(--accent-dark); }
  a:hover { color: var(--accent); }
  button, input, textarea { font: inherit; }
  button { cursor: pointer; }
  button:disabled { cursor: not-allowed; opacity: 0.55; }
  :focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }

  .wrap { max-width: 1160px; margin: 0 auto; padding: 0 24px 48px; }

  /* Header */
  header.site {
    border-bottom: 1px solid var(--border);
    background: var(--bg);
  }
  .header-inner {
    max-width: 1160px;
    margin: 0 auto;
    padding: 22px 24px 18px;
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 20px;
    flex-wrap: wrap;
  }
  .brand { display: flex; align-items: flex-start; gap: 12px; }
  .brand-mark {
    width: 12px;
    height: 12px;
    margin-top: 10px;
    background: var(--accent);
    flex: none;
  }
  .wordmark {
    font-family: Georgia, "Times New Roman", serif;
    font-size: 30px;
    line-height: 1.1;
    font-weight: 700;
    letter-spacing: -0.5px;
    margin: 0;
  }
  .tagline { margin: 3px 0 0; color: var(--muted); font-size: 14px; }
  .session {
    display: none;
    align-items: center;
    gap: 14px;
    flex-wrap: wrap;
    padding-bottom: 2px;
  }
  .session.visible { display: flex; }
  .session-meta { text-align: right; line-height: 1.35; }
  .session-user { font-weight: 600; font-size: 14px; }
  .session-sprite { color: var(--muted); font-size: 13px; }

  /* Buttons and fields */
  .btn {
    display: inline-block;
    border: 1px solid var(--border-strong);
    background: var(--surface);
    color: var(--ink);
    border-radius: 6px;
    padding: 8px 16px;
    font-size: 14px;
    font-weight: 600;
    text-decoration: none;
    text-align: center;
  }
  .btn:hover:not(:disabled) { border-color: var(--faint); }
  .btn-primary {
    background: var(--ink);
    border-color: var(--ink);
    color: #ffffff;
  }
  .btn-primary:hover:not(:disabled) {
    background: #000000;
    border-color: #000000;
  }
  .btn-accent {
    background: var(--accent);
    border-color: var(--accent);
    color: #ffffff;
  }
  .btn-accent:hover:not(:disabled) {
    background: var(--accent-dark);
    border-color: var(--accent-dark);
  }
  .btn-small { padding: 5px 11px; font-size: 13px; }
  .btn-quiet {
    border-color: transparent;
    background: transparent;
    color: var(--muted);
    font-weight: 600;
  }
  .btn-quiet:hover:not(:disabled) {
    border-color: var(--border-strong);
    color: var(--ink);
  }
  .btn-danger { color: var(--error-ink); }
  .btn-danger:hover:not(:disabled) { border-color: var(--error-border); }

  .field-hint { font-weight: 400; color: #6b6257; }
  label.field-label {
    display: block;
    font-size: 13px;
    font-weight: 600;
    margin: 0 0 6px;
  }
  input[type="text"], input[type="password"], textarea {
    width: 100%;
    border: 1px solid var(--border-strong);
    border-radius: 6px;
    background: var(--surface);
    color: var(--ink);
    padding: 10px 12px;
    font-size: 15px;
  }
  input[type="text"]:focus, input[type="password"]:focus, textarea:focus {
    border-color: var(--accent);
    outline: none;
    box-shadow: 0 0 0 2px var(--accent-soft);
  }
  textarea { min-height: 104px; resize: vertical; line-height: 1.5; }
  input[type="file"] { width: 100%; font-size: 14px; color: var(--muted); }
  input[type="checkbox"] { accent-color: var(--accent); }

  .error-box {
    display: none;
    background: var(--error-bg);
    border: 1px solid var(--error-border);
    color: var(--error-ink);
    border-radius: 6px;
    padding: 10px 12px;
    font-size: 14px;
    margin: 14px 0 0;
    white-space: pre-wrap;
    word-break: break-word;
  }
  .error-box.visible { display: block; }
  .status-line {
    color: var(--muted);
    font-size: 14px;
    min-height: 22px;
    margin: 18px 0 0;
  }
  .status-line strong { color: var(--ink); font-weight: 600; }

  /* Auth */
  .auth-shell { max-width: 430px; margin: 44px auto 0; }
  .card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 26px;
  }
  .card h2 {
    font-family: Georgia, "Times New Roman", serif;
    font-size: 22px;
    margin: 0 0 6px;
    letter-spacing: -0.3px;
  }
  .card .lede { color: var(--muted); margin: 0 0 20px; font-size: 14px; }
  .field { margin-bottom: 16px; }
  .auth-actions { display: flex; gap: 10px; margin-top: 20px; }
  .auth-actions .btn { flex: 1; padding: 11px 14px; }
  .auth-note {
    margin-top: 20px;
    background: var(--surface-soft);
    border: 1px solid var(--border);
    border-left: 3px solid var(--accent);
    border-radius: 4px;
    padding: 11px 13px;
    font-size: 13.5px;
    color: var(--muted);
  }
  .auth-note strong { color: var(--ink); }

  /* App layout */
  #appView { display: none; }
  .panels {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1.08fr);
    gap: 22px;
    margin-top: 16px;
    align-items: start;
  }
  .panel {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 24px;
  }
  .panel-head {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 14px;
    border-bottom: 1px solid var(--border);
    padding-bottom: 13px;
    margin-bottom: 18px;
  }
  .panel-head h2 {
    font-family: Georgia, "Times New Roman", serif;
    font-size: 20px;
    margin: 0;
    letter-spacing: -0.3px;
  }
  .panel-head p { margin: 2px 0 0; color: var(--muted); font-size: 13.5px; }
  .panel-section-label {
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--faint);
    margin: 22px 0 10px;
  }
  .panel-section-label:first-of-type { margin-top: 0; }

  /* Files */
  .upload-box {
    border: 1px solid var(--border);
    background: var(--surface-soft);
    border-radius: 6px;
    padding: 16px;
  }
  .check-row {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 13px 0 15px;
    font-size: 14px;
  }
  .check-row input { width: 16px; height: 16px; margin: 0; flex: none; }
  .progress-wrap { display: none; margin-top: 16px; }
  .progress-wrap.visible { display: block; }
  .progress-track {
    height: 8px;
    border: 1px solid var(--border-strong);
    border-radius: 4px;
    background: var(--surface);
    overflow: hidden;
  }
  .progress-fill {
    height: 100%;
    width: 0%;
    background: var(--accent);
    transition: width 0.15s ease;
  }
  .progress-text { font-size: 13px; color: var(--muted); margin-top: 7px; }
  .file-message { font-size: 14px; color: var(--ok-ink); margin: 14px 0 0; }
  .file-message:empty { display: none; }

  .table-scroll { overflow-x: auto; }
  table.files { width: 100%; border-collapse: collapse; font-size: 14px; }
  table.files th {
    text-align: left;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--faint);
    padding: 0 10px 8px 0;
    border-bottom: 1px solid var(--border);
    white-space: nowrap;
  }
  table.files td {
    padding: 11px 10px 11px 0;
    border-bottom: 1px solid var(--border);
    vertical-align: top;
  }
  table.files tr:last-child td { border-bottom: none; }
  .file-name { font-weight: 600; word-break: break-all; }
  .file-modified { color: var(--faint); font-size: 12.5px; margin-top: 1px; }
  .file-size { color: var(--muted); white-space: nowrap; }
  .file-actions { white-space: nowrap; text-align: right; padding-right: 0 !important; }
  .file-actions .btn { margin-left: 6px; }
  .empty-state {
    color: var(--muted);
    font-size: 14px;
    border: 1px dashed var(--border-strong);
    border-radius: 6px;
    padding: 18px 16px;
    text-align: center;
  }

  /* Agent */
  .examples { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
  .example-btn {
    border: 1px solid var(--border-strong);
    background: var(--surface);
    color: var(--ink);
    border-radius: 6px;
    padding: 7px 12px;
    font-size: 13.5px;
    text-align: left;
  }
  .example-btn:hover:not(:disabled) {
    border-color: var(--accent);
    color: var(--accent-dark);
    background: var(--accent-soft);
  }
  .ask-row {
    display: flex;
    align-items: center;
    gap: 14px;
    margin-top: 16px;
    flex-wrap: wrap;
  }
  .ask-row .btn { padding: 10px 26px; }
  .model-line { color: var(--faint); font-size: 13px; }
  .log {
    border: 1px solid var(--border);
    background: var(--surface-soft);
    border-radius: 6px;
    padding: 6px 16px;
    min-height: 150px;
    font-size: 14px;
  }
  .log-placeholder { color: var(--muted); padding: 12px 0; margin: 0; }
  .step { padding: 11px 0; border-bottom: 1px solid var(--border); }
  .step:last-child { border-bottom: none; }
  .step-tool {
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--accent-dark);
    margin-bottom: 3px;
    word-break: break-all;
  }
  .step-result { white-space: pre-wrap; word-break: break-word; color: #38322c; }
  .summary-box { display: none; margin-top: 18px; }
  .summary-box.visible { display: block; }
  .summary-text { white-space: pre-wrap; word-break: break-word; margin: 0; }
  .outputs { display: none; margin-top: 18px; }
  .outputs.visible { display: block; }
  .output-list { display: flex; flex-direction: column; gap: 8px; }
  .output-link {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 14px;
    border: 1px solid var(--border-strong);
    border-radius: 6px;
    padding: 10px 14px;
    text-decoration: none;
    color: var(--ink);
    background: var(--surface);
  }
  .output-link:hover { border-color: var(--accent); }
  .output-name { font-weight: 600; word-break: break-all; }
  .output-meta { color: var(--muted); font-size: 13px; white-space: nowrap; }

  footer.site {
    margin-top: 34px;
    padding-top: 16px;
    border-top: 1px solid var(--border);
    color: var(--faint);
    font-size: 13px;
    display: flex;
    justify-content: space-between;
    gap: 16px;
    flex-wrap: wrap;
  }

  @media (max-width: 880px) {
    .panels { grid-template-columns: minmax(0, 1fr); }
    .panel { padding: 20px; }
  }
  @media (max-width: 560px) {
    .wrap { padding: 0 16px 40px; }
    .header-inner { padding: 18px 16px 14px; align-items: flex-start; }
    .wordmark { font-size: 26px; }
    .session { width: 100%; justify-content: space-between; }
    .session-meta { text-align: left; }
    .auth-shell { margin-top: 26px; }
    .card { padding: 22px 18px; }
    .auth-actions { flex-direction: column; }
    .file-actions .btn { display: block; margin: 0 0 6px auto; }
    .ask-row .btn { width: 100%; }
  }
</style>
</head>
<body>

<header class="site">
  <div class="header-inner">
    <div class="brand">
      <div class="brand-mark" aria-hidden="true"></div>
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
      <button type="button" class="btn btn-small" id="signOutBtn">Sign out</button>
    </div>
  </div>
</header>

<main class="wrap">

  <!-- Auth view -->
  <section id="authView" class="auth-shell">
    <div class="card">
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

  <!-- App view -->
  <section id="appView">
    <p class="status-line" id="statusLine" aria-live="polite"></p>

    <div class="panels">

      <!-- Files panel -->
      <div class="panel" id="filesPanel">
        <div class="panel-head">
          <div>
            <h2>Files</h2>
            <p>Stored on your Sprite, ready for the agent.</p>
          </div>
          <button type="button" class="btn btn-small" id="refreshBtn">Refresh</button>
        </div>

        <div class="upload-box">
          <label class="field-label" for="fileInput">Upload files</label>
          <input type="file" id="fileInput" multiple>
          <label class="check-row" for="extractZip">
            <input type="checkbox" id="extractZip" checked>
            <span>Extract zip files after upload</span>
          </label>
          <button type="button" class="btn btn-accent" id="uploadBtn">Upload</button>
          <div class="progress-wrap" id="progressWrap">
            <div class="progress-track">
              <div class="progress-fill" id="progressBar"></div>
            </div>
            <div class="progress-text" id="progressText"></div>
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
        <div class="panel-head">
          <div>
            <h2>Agent</h2>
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
          <button type="button" class="btn btn-primary" id="askBtn">Ask</button>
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
  </footer>
</main>

<script>
(function () {
  "use strict";

  var currentUser = null;
  var currentSprite = null;
  var authBusy = false;
  var setupBusy = false;
  var fileBusy = false;
  var askBusy = false;

  function el(id) { return document.getElementById(id); }

  var authView = el("authView");
  var appView = el("appView");
  var sessionBox = el("sessionBox");
  var sessionUser = el("sessionUser");
  var sessionSprite = el("sessionSprite");
  var statusLine = el("statusLine");
  var authError = el("authError");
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
  }

  function updateButtons() {
    el("signInBtn").disabled = authBusy;
    el("registerBtn").disabled = authBusy;
    el("signOutBtn").disabled = authBusy || setupBusy || fileBusy || askBusy;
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
        + "<a class=\\"btn btn-small\\" href=\\"" + escapeHtml(downloadUrl(path))
        + "\\">Download</a>"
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
    if (currentSprite) { return Promise.resolve(currentSprite); }
    setupBusy = true;
    updateButtons();
    setStatus("<strong>Setting up your Sprite, this can take a minute.</strong>"
      + " Hang tight, this only happens the first time.");
    return api("/api/sprite/ensure", { method: "POST", body: {} })
      .then(function (data) {
        if (data.sprite) { currentSprite = data.sprite; }
        renderSession();
        setStatus("Your Sprite is ready"
          + (currentSprite ? ": <strong>" + escapeHtml(currentSprite) + "</strong>" : "")
          + ". Upload a file or ask the agent for something.");
        return currentSprite;
      })
      .finally(function () {
        setupBusy = false;
        updateButtons();
      });
  }

  function showAuth() {
    currentUser = null;
    currentSprite = null;
    authView.style.display = "block";
    appView.style.display = "none";
    renderSession();
    updateButtons();
  }

  function showApp(user) {
    currentUser = user || {};
    currentSprite = currentUser.sprite || null;
    authView.style.display = "none";
    appView.style.display = "block";
    renderSession();
    showError(fileError, "");
    showError(agentError, "");
    fileMessage.textContent = "";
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
      showError(fileError, err.message);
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
    if (path === "/api/register") {
      body.invite_code = el("inviteCode").value.trim();
    }
    api(path, { method: "POST", body: body })
      .then(function (data) {
        el("password").value = "";
        showApp(data.user || data);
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

  el("signOutBtn").addEventListener("click", function () {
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
      .catch(function (err) { showError(fileError, err.message); })
      .finally(function () {
        fileBusy = false;
        updateButtons();
      });
  });

  function uploadOne(file, extract, onProgress) {
    return new Promise(function (resolve, reject) {
      var url = "/api/files/upload?name=" + encodeURIComponent(file.name)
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

  el("uploadBtn").addEventListener("click", function () {
    var input = el("fileInput");
    var files = Array.prototype.slice.call(input.files || []);
    if (!files.length) {
      showError(fileError, "Choose at least one file first.");
      return;
    }
    var extract = el("extractZip").checked;
    var total = files.reduce(function (sum, f) { return sum + f.size; }, 0);
    var doneBytes = 0;
    var results = [];

    fileBusy = true;
    updateButtons();
    showError(fileError, "");
    fileMessage.textContent = "";
    var wrap = el("progressWrap");
    var bar = el("progressBar");
    var text = el("progressText");
    wrap.className = "progress-wrap visible";
    bar.style.width = "0%";
    text.textContent = "Preparing upload...";

    var ready = currentSprite ? Promise.resolve() : ensureSprite();
    ready.then(function () {
      var chain = Promise.resolve();
      files.forEach(function (file, index) {
        chain = chain.then(function () {
          text.textContent = "Uploading " + file.name
            + " (" + (index + 1) + " of " + files.length + ")";
          return uploadOne(file, extract, function (loaded) {
            var pct = total > 0
              ? Math.round(((doneBytes + loaded) / total) * 100)
              : 100;
            bar.style.width = pct + "%";
            text.textContent = "Uploading " + file.name
              + " (" + (index + 1) + " of " + files.length + "), "
              + pct + "%";
          }).then(function (data) {
            doneBytes += file.size;
            bar.style.width = (total > 0
              ? Math.round((doneBytes / total) * 100) : 100) + "%";
            if (data.sprite) {
              currentSprite = data.sprite;
              renderSession();
            }
            if (Array.isArray(data.files)) { renderFiles(data.files); }
            if (data.result) { results.push(String(data.result)); }
          });
        });
      });
      return chain;
    }).then(function () {
      text.textContent = "Upload complete.";
      fileMessage.textContent = results.length
        ? results.join(" ")
        : (files.length === 1
            ? "Uploaded " + files[0].name + "."
            : "Uploaded " + files.length + " files.");
      input.value = "";
      return loadFiles().catch(function () { return null; });
    }).catch(function (err) {
      showError(fileError, err.message);
      text.textContent = "Upload stopped.";
    }).finally(function () {
      fileBusy = false;
      updateButtons();
      setTimeout(function () {
        wrap.className = "progress-wrap";
        bar.style.width = "0%";
      }, 1600);
    });
  });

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
        + (size ? escapeHtml(size) + " &middot; " : "")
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

    var ready = currentSprite ? Promise.resolve() : ensureSprite();
    ready.then(function () {
      return api("/api/ask", { method: "POST", body: { prompt: prompt } });
    }).then(function (data) {
      renderSteps(data.steps);
      if (data.summary) {
        summaryEl.textContent = data.summary;
        summaryBox.className = "summary-box visible";
      }
      renderOutputs(data.outputs);
      if (data.model) {
        modelInfo.textContent = "Model: " + data.model;
      }
      if (Array.isArray(data.outputs) && data.outputs.length) {
        loadFiles().catch(function () { return null; });
      }
    }).catch(function (err) {
      logBox.innerHTML = "<p class=\\"log-placeholder\\">That run did "
        + "not finish. The error is shown above the activity log.</p>";
      showError(agentError, err.message);
    }).finally(function () {
      askBusy = false;
      updateButtons();
    });
  }

  el("askBtn").addEventListener("click", function () {
    ask(el("prompt").value);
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
        showApp(data.user);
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
