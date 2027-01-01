"""The one-page web UI. Plain HTML and JS, no build step."""

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pocket Sprite</title>
<style>
body{font-family:system-ui,sans-serif;background:#0f1220;color:#eef0ff;
max-width:640px;margin:0 auto;padding:20px}
input,button{font-size:16px;padding:10px;border-radius:10px;border:1px solid #2c3260}
input{background:#1a1e35;color:#eef0ff;width:100%;box-sizing:border-box;margin:6px 0}
button{background:#ffd166;color:#191c33;font-weight:700;border:0;cursor:pointer}
.chip{background:#262c52;color:#eef0ff;font-weight:400;margin:3px;padding:7px 12px}
#log{background:#1a1e35;border-radius:12px;padding:14px;min-height:120px;white-space:pre-wrap}
</style></head><body>
<h1>🧦 Pocket Sprite</h1>
<p>Your own little computer in the cloud, for your files.</p>

<div id="loginBox">
  <input id="name" placeholder="Your name">
  <button onclick="login()">Sign in</button>
</div>

<div id="appBox" style="display:none">
  <p id="spriteInfo"></p>
  <input type="file" id="zip" accept=".zip">
  <button onclick="upload()">Upload zip</button>
  <div style="margin:12px 0">
    <button class="chip" onclick="ask('Make a gallery from the photos')">Make a gallery</button>
    <button class="chip" onclick="ask('Merge all the PDFs into one')">Merge PDFs</button>
    <button class="chip" onclick="ask('Resize every image to 800px wide')">Resize images</button>
    <button class="chip" onclick="ask('What files do I have?')">List my files</button>
  </div>
  <input id="prompt" placeholder="Ask anything about your files...">
  <button onclick="ask(document.getElementById('prompt').value)">Ask</button>
</div>

<h3>Activity</h3>
<div id="log">Sign in to begin.</div>

<script>
let token = localStorage.getItem('token');
const log = t => document.getElementById('log').textContent = t;
async function call(path, body) {
  const r = await fetch(path, {method:'POST',
    headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
    body: JSON.stringify(body)});
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || r.status);
  return data;
}
async function login() {
  const d = await call('/login', {name: document.getElementById('name').value});
  token = d.token; localStorage.setItem('token', token);
  document.getElementById('loginBox').style.display = 'none';
  document.getElementById('appBox').style.display = 'block';
  log(d.sprite ? 'Welcome back. Your Sprite: ' + d.sprite
               : 'Welcome. Upload a zip and we will create your Sprite.');
}
async function upload() {
  const file = document.getElementById('zip').files[0];
  if (!file) return log('Pick a zip first.');
  log('Uploading and setting up your Sprite...');
  const buf = new Uint8Array(await file.arrayBuffer());
  let bin = ''; buf.forEach(b => bin += String.fromCharCode(b));
  const d = await call('/upload', {zip_base64: btoa(bin)});
  document.getElementById('spriteInfo').textContent = 'Your Sprite: ' + d.sprite;
  log(d.result + '\\nNow ask for something.');
}
async function ask(prompt) {
  if (!prompt) return;
  log('Working on it...');
  try {
    const d = await call('/ask', {prompt});
    log(d.steps.map(s => '• ' + s.tool + ': ' + s.result).join('\\n')
        + '\\n\\n' + d.summary);
  } catch (e) { log('Error: ' + e.message); }
}
</script></body></html>
"""
