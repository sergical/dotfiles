#!/usr/bin/env python3
# Chezmoi owns the settings listed here. The rest of the file belongs to this
# machine, and so do its skill choices, so keep them as they are.
import json
import sys

live_text = sys.stdin.read()
live = json.loads(live_text or "{}")


def put(settings):
    settings |= {key: value for key, value in live.items() if key not in settings}
    # An unchanged file stays byte for byte, so chezmoi sees no edit.
    if settings == live:
        sys.stdout.write(live_text)
    else:
        print(json.dumps(settings, indent=2, ensure_ascii=False))
