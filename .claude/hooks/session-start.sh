#!/bin/bash
# Makes the channel's voice profile available to the yt-* skills, which read
# it from ~/.claude/youtube/voice.md. The repo copy (youtube/voice.md) is the
# source of truth; cloud containers start with an empty home directory.
set -euo pipefail

if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

cd "${CLAUDE_PROJECT_DIR:-.}"

src=youtube/voice.md
dest="$HOME/.claude/youtube/voice.md"

if [ -f "$src" ] && ! cmp -s "$src" "$dest"; then
  mkdir -p "$(dirname "$dest")"
  cp "$src" "$dest"
fi
