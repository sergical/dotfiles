#!/usr/bin/env bash
# List every Rex block: session name, session ID, window, block, exit code,
# folder. A block with an exit code has stopped. A session with no blocks
# prints `empty`. Read-only.
set -euo pipefail
rex ls --json | jq -r '.sessions[] | "\(.session_id) \(.label)"' |
  while read -r s label; do
    blocks=$(rex block ls -s "$s" --json </dev/null | jq -r '.blocks[] | "\(.block_id) \(.window_id)"')
    if [ -z "$blocks" ]; then
      echo "$label $s empty"
      continue
    fi
    while read -r b w; do
      echo "$label $s $w $b $(rex block call -s "$s" -b "$b" process </dev/null |
        jq -c '{exit: .last_exit.exit_code, cwd: .foreground.cwd}')"
    done <<<"$blocks"
  done
