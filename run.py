"""
run.py
------
Launches both the Discord bot and the Flask web server in a single process
using threads so you only need one terminal / one process manager entry.

Usage:
    python run.py
"""

import os
import sys
import threading
import logging

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("launcher")


def run_flask():
    from web.app import app
    host = os.getenv("FLASK_HOST", "0.0.0.0")
    port = int(os.getenv("FLASK_PORT", "5000"))
    log.info("Starting Flask on %s:%s", host, port)
    # use_reloader=False is required when running inside a thread
    app.run(host=host, port=port, debug=False, use_reloader=False)


def run_bot():
    import bot.bot as bot_module
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        log.error("DISCORD_TOKEN not set — bot will not start.")
        sys.exit(1)
    log.info("Starting Discord bot…")
    bot_module.bot.run(token)


if __name__ == "__main__":
    # Apply default interval from .env if state file doesn't exist yet
    import shared_state as state
    current = state.get()
    if current["interval_label"] == "1d" and os.getenv("DEFAULT_INTERVAL"):
        default = os.getenv("DEFAULT_INTERVAL", "1d")
        try:
            secs = state.parse_interval(default)
            label = state.seconds_to_label(secs)
            state.update(interval_seconds=secs, interval_label=label)
            log.info("Default interval set to %s", label)
        except ValueError as e:
            log.warning("Invalid DEFAULT_INTERVAL '%s': %s", default, e)

    flask_thread = threading.Thread(target=run_flask, daemon=True, name="flask")
    flask_thread.start()

    # Bot blocks the main thread (its own event loop)
    run_bot()
