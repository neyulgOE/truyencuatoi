#!/usr/bin/env bash
# ==============================================================================
# Xaulem Reader - Desktop App Launcher
# Automatically starts the backend server if not running & opens App Window
# ==============================================================================

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
cd "$DIR" || exit 1

URL="http://localhost:8000"

# 1. Check if backend server is already running
if ! curl -s --max-time 1 "$URL/api/health" | grep -q "ok"; then
    echo "Starting TruyenCuaToi backend server..."
    nohup python3 run.py > "$DIR/server.log" 2>&1 &
    
    # Wait for server to become ready (max 10 seconds)
    for i in {1..20}; do
        sleep 0.5
        if curl -s --max-time 1 "$URL/api/health" | grep -q "ok"; then
            echo "TruyenCuaToi server is up and running!"
            break
        fi
    done
fi

# 2. Open as a standalone App Window (Chrome App Mode) or default browser
APP_DATA_DIR="$HOME/.config/truyencuatoi-app"

if command -v google-chrome >/dev/null 2>&1; then
    google-chrome --app="$URL" --user-data-dir="$APP_DATA_DIR" --class=truyencuatoi-reader >/dev/null 2>&1 &
elif command -v chromium-browser >/dev/null 2>&1; then
    chromium-browser --app="$URL" --user-data-dir="$APP_DATA_DIR" --class=truyencuatoi-reader >/dev/null 2>&1 &
elif command -v chromium >/dev/null 2>&1; then
    chromium --app="$URL" --user-data-dir="$APP_DATA_DIR" --class=truyencuatoi-reader >/dev/null 2>&1 &
elif command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$URL" >/dev/null 2>&1 &
else
    python3 -m webbrowser "$URL" >/dev/null 2>&1 &
fi

exit 0
