#!/usr/bin/env python3
"""Run the load gate against a fake process list."""

import json
import os
import subprocess
import tempfile
from pathlib import Path

HOOK = Path(__file__).parent.parent / "dot_agents/hooks/executable_machine-load-gate.py"
CARGO = "/t/bin/cargo --config build.target-dir=/w/target test --workspace"
IDLE_CARGO = f"10 1 01:00 /b/mbx test --workspace\n11 10 01:00 {CARGO}\n"
COMPILING_CARGO = IDLE_CARGO + "".join(
    f"{pid} 11 00:05 /c/mbx-rustc rustc --crate-name a\n{pid + 1} {pid} 00:05 /t/bin/rustc --crate-name a\n"
    for pid in (12, 14, 16)
)


def refused(command, processes, slots):
    with tempfile.TemporaryDirectory() as tmp:
        ps = Path(tmp, "ps")
        ps.write_text(f"#!/bin/sh\ncat <<'PS'\n{processes}PS\n")
        ps.chmod(0o755)
        env = {
            **os.environ,
            "PATH": f"{tmp}:{os.environ['PATH']}",
            "XDG_CACHE_HOME": tmp,
            "MACHINE_LOAD_GATE_SLOTS": str(slots),
            "MACHINE_LOAD_GATE_WAIT": "0",
        }
        result = subprocess.run(
            ["python3", "-I", str(HOOK)], input=json.dumps({"tool_input": {"command": command}}),
            env=env, capture_output=True, text=True, check=True,
        )
    return "deny" in result.stdout


assert refused("cargo test", IDLE_CARGO, 1), "a cargo test behind mbx must hold a turn"
assert not refused("cargo test", COMPILING_CARGO, 2), "one cargo build must hold one turn"
script = "<<'EOF'\ncargo test\nEOF\n"
assert not refused(f"cat > build.sh {script}", IDLE_CARGO, 1), "writing a script is not a heavy job"
assert refused(f"bash{script}", IDLE_CARGO, 1), "a script piped to a shell is a heavy job"
for heavy in ("$(cargo test)", "$(pnpm build)", "`cargo test`"):
    for tag in ("'EOF'", '"EOF"', "\\EOF"):
        report = f"cat > report.md <<{tag}\nResult: {heavy}\nEOF\n"
        assert not refused(report, IDLE_CARGO, 1), f"a quoted heredoc is only text: {report}"
    for start in ("<<EOF", "<<-EOF"):
        report = f"cat > report.md {start}\nResult: {heavy}\nEOF\n"
        assert refused(report, IDLE_CARGO, 1), f"an unquoted heredoc runs its commands: {report}"
plain = "cat > notes.md <<EOF\ncargo test\nToday: $(date)\nRun \\`cargo test\\` or \\$(pnpm build)\nEOF\n"
assert not refused(plain, IDLE_CARGO, 1), "plain and escaped text in an unquoted heredoc is not a command"
print("Load gate checks pass.")
