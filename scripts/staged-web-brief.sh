#!/usr/bin/env bash
# Public-web brief and independent storyteller handoff; no rendering.
set -euo pipefail
if [ "$#" -lt 2 ] || [ "$#" -gt 3 ] || { [ "$#" = 3 ] && [ "$3" != --text ]; }; then
    printf 'Usage: bash %s REQUEST OUTPUT [--text]\n' "$0" >&2
    exit 2
fi
here=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
lab=${BRIEFGEN_TANDEM_ROOT:-"$HOME/ai/autonomous-daily/researched-video/quality-30"}
story=${BRIEFGEN_STORY_REPO:-"$lab/story-brief-web"}
python=${BRIEFGEN_PYTHON:-"$HOME/ai/storyboard-rehearsal/writer/venv/bin/python"}
input=$(realpath -- "$1")
out=$(realpath -m -- "$2")
options=()
if [ "$#" = 3 ]; then options+=(--text); fi
cd "$here"
export PYTHONPATH="$here" PYTHONDONTWRITEBYTECODE=1 RESEARCHED_INTAKE_SKILL=v5
"$python" -B -m briefgen prepare "$input" --out "$out" --web --tandem-root "$lab" "${options[@]}"
if ! "$python" -B -c 'import json, sys; sys.exit(json.load(open(sys.argv[1]))["status"] != "accepted")' \
    "$out/terminal.json"; then
    exit 0
fi
"$python" -B "$story/storygen.py" brief-intake "$out/bundle.json" --model mistral-small --out "$out/intake"
