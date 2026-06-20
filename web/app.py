"""
web/app.py
----------
Flask web server.

Routes
------
GET  /          – instant redirect to the current Discord invite
GET  /status    – JSON API: returns current state (for the dashboard)
GET  /dashboard – human-readable status dashboard
"""

import os
import sys

from flask import Flask, redirect, jsonify, render_template_string, abort

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shared_state as state
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change_me")

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    """Instant redirect to the current Discord invite."""
    current = state.get()
    url = current.get("invite_url")
    if not url:
        return render_template_string(NO_INVITE_HTML), 503
    return redirect(url, code=302)


@app.route("/status")
def status():
    """JSON API — used by the dashboard to poll for updates."""
    return jsonify(state.get())


@app.route("/dashboard")
def dashboard():
    """Human-readable status page."""
    current = state.get()
    return render_template_string(DASHBOARD_HTML, s=current)


# ---------------------------------------------------------------------------
# Templates
# ---------------------------------------------------------------------------

NO_INVITE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>No Invite Yet</title>
  <style>
    :root {
      --bg: #0d0f12;
      --surface: #161a20;
      --border: #2a2f3a;
      --text: #e0e4ef;
      --muted: #6b7280;
      --accent: #5865f2;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      background: var(--bg);
      color: var(--text);
      font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 48px 56px;
      text-align: center;
      max-width: 480px;
    }
    .icon { font-size: 56px; margin-bottom: 20px; }
    h1 { font-size: 22px; font-weight: 600; margin-bottom: 10px; }
    p { color: var(--muted); font-size: 15px; line-height: 1.6; }
    .badge {
      display: inline-block;
      margin-top: 24px;
      padding: 8px 20px;
      border: 1px solid var(--border);
      border-radius: 999px;
      font-size: 13px;
      color: var(--muted);
    }
    /* auto-refresh every 5 s */
  </style>
  <meta http-equiv="refresh" content="5">
</head>
<body>
  <div class="card">
    <div class="icon">🔗</div>
    <h1>No Invite Available Yet</h1>
    <p>The bot hasn't created an invite yet. Run <code>!start</code> in Discord to begin.</p>
    <span class="badge">Checking again in 5 s…</span>
  </div>
</body>
</html>"""


DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>InviteBot Dashboard</title>
  <style>
    :root {
      --bg: #0d0f12;
      --surface: #161a20;
      --surface2: #1c2029;
      --border: #2a2f3a;
      --text: #e0e4ef;
      --muted: #6b7280;
      --accent: #5865f2;
      --green: #3ba55c;
      --red: #ed4245;
      --mono: 'JetBrains Mono', 'Fira Code', 'Courier New', monospace;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      background: var(--bg);
      color: var(--text);
      font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
      min-height: 100vh;
      padding: 40px 20px;
    }
    header {
      max-width: 720px;
      margin: 0 auto 40px;
      display: flex;
      align-items: center;
      gap: 14px;
    }
    header .logo { font-size: 36px; }
    header h1 { font-size: 24px; font-weight: 700; letter-spacing: -0.5px; }
    header p { color: var(--muted); font-size: 14px; margin-top: 3px; }
    .grid {
      max-width: 720px;
      margin: 0 auto;
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
    }
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 24px;
    }
    .card.wide { grid-column: 1 / -1; }
    .card label {
      display: block;
      font-size: 11px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--muted);
      margin-bottom: 10px;
    }
    .status-dot {
      display: inline-block;
      width: 10px; height: 10px;
      border-radius: 50%;
      margin-right: 8px;
      vertical-align: middle;
    }
    .dot-green { background: var(--green); box-shadow: 0 0 6px var(--green); }
    .dot-red   { background: var(--red);   box-shadow: 0 0 6px var(--red); }
    .val {
      font-size: 20px;
      font-weight: 600;
    }
    .val-sm {
      font-size: 14px;
      font-family: var(--mono);
      word-break: break-all;
      color: var(--accent);
    }
    .val-sm a { color: inherit; text-decoration: none; }
    .val-sm a:hover { text-decoration: underline; }
    .chip {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: var(--surface2);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 5px 14px;
      font-size: 13px;
      margin-top: 8px;
    }
    .redirect-btn {
      display: inline-block;
      margin-top: 16px;
      padding: 10px 24px;
      background: var(--accent);
      color: #fff;
      border-radius: 8px;
      font-weight: 600;
      font-size: 14px;
      text-decoration: none;
      transition: opacity .15s;
    }
    .redirect-btn:hover { opacity: .85; }
    footer {
      max-width: 720px;
      margin: 32px auto 0;
      text-align: center;
      font-size: 12px;
      color: var(--muted);
    }
    #last-poll { transition: color .3s; }
  </style>
</head>
<body>
  <header>
    <span class="logo">🔗</span>
    <div>
      <h1>InviteBot Dashboard</h1>
      <p>Live status · auto-refreshes every 10 s</p>
    </div>
  </header>

  <div class="grid" id="grid">

    <div class="card">
      <label>Scheduler</label>
      <div class="val" id="sched-status">
        {% if s.running %}
          <span class="status-dot dot-green"></span>Running
        {% else %}
          <span class="status-dot dot-red"></span>Stopped
        {% endif %}
      </div>
    </div>

    <div class="card">
      <label>Refresh Interval</label>
      <div class="val" id="interval">{{ s.interval_label }}</div>
    </div>

    <div class="card wide">
      <label>Current Invite</label>
      {% if s.invite_url %}
        <div class="val-sm" id="invite-url">
          <a href="{{ s.invite_url }}" target="_blank" rel="noopener">{{ s.invite_url }}</a>
        </div>
        <a class="redirect-btn" href="/">Join Server</a>
      {% else %}
        <div style="color:var(--muted); font-size:14px;">
          No invite yet — run <code>!start</code> in Discord.
        </div>
      {% endif %}
    </div>

    {% if s.last_created %}
    <div class="card">
      <label>Last Created</label>
      <div class="val-sm" id="last-created">{{ s.last_created[:19].replace('T',' ') }} UTC</div>
    </div>
    {% endif %}

    {% if s.next_refresh %}
    <div class="card">
      <label>Next Refresh</label>
      <div class="val-sm" id="next-refresh">{{ s.next_refresh[:19].replace('T',' ') }} UTC</div>
    </div>
    {% endif %}

  </div>

  <footer>
    Last polled: <span id="last-poll">now</span>
  </footer>

  <script>
    async function poll() {
      try {
        const r = await fetch('/status');
        const d = await r.json();

        const schedEl = document.getElementById('sched-status');
        if (schedEl) {
          schedEl.innerHTML = d.running
            ? '<span class="status-dot dot-green"></span>Running'
            : '<span class="status-dot dot-red"></span>Stopped';
        }

        const intEl = document.getElementById('interval');
        if (intEl) intEl.textContent = d.interval_label;

        const urlEl = document.getElementById('invite-url');
        if (urlEl && d.invite_url) {
          urlEl.innerHTML = `<a href="${d.invite_url}" target="_blank" rel="noopener">${d.invite_url}</a>`;
        }

        const lcEl = document.getElementById('last-created');
        if (lcEl && d.last_created) {
          lcEl.textContent = d.last_created.slice(0,19).replace('T',' ') + ' UTC';
        }

        const nrEl = document.getElementById('next-refresh');
        if (nrEl && d.next_refresh) {
          nrEl.textContent = d.next_refresh.slice(0,19).replace('T',' ') + ' UTC';
        }

        const lp = document.getElementById('last-poll');
        if (lp) {
          lp.textContent = new Date().toLocaleTimeString();
          lp.style.color = '#3ba55c';
          setTimeout(() => lp.style.color = '', 800);
        }
      } catch(e) {
        console.error('Poll failed', e);
      }
    }

    setInterval(poll, 10_000);
  </script>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "0.0.0.0")
    port = int(os.getenv("FLASK_PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    app.run(host=host, port=port, debug=debug)
