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
export PYTHONPATH="$here" PYTHONDONTWRITEBYTECODE=1 RESEARCHED_INTAKE_SKILL=v9
exec "$python" -B "$here/scripts/staged_web_job.py" "$input" "$out" "$lab" "$story" "${options[@]}"
