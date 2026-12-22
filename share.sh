#!/bin/sh
# Gives the running portal a temporary public https address. Stop it with Ctrl+C.
# Needs cloudflared (macOS: brew install cloudflared) and ./start.sh in another terminal.
exec cloudflared tunnel --url "http://localhost:${PORT:-8000}"
