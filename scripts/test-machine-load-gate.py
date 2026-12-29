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


def answer(command, processes, slots, offload="/nowhere"):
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
            "MACHINE_LOAD_GATE_OFFLOAD": offload,
        }
        result = subprocess.run(
            ["python3", "-I", str(HOOK)], input=json.dumps({"tool_input": {"command": command}}),
            env=env, capture_output=True, text=True, check=True,
        )
    return result.stdout


def refused(command, processes, slots):
    return "deny" in answer(command, processes, slots)


assert refused("cargo test", IDLE_CARGO, 1), "a cargo test behind mbx must hold a turn"
assert not refused("cargo test", COMPILING_CARGO, 2), "one cargo build must hold one turn"
clippy = "10 1 01:00 /t/bin/cargo-clippy clippy --workspace\n11 10 01:00 /t/bin/cargo check --workspace\n"
assert refused("cargo test", clippy, 1) and not refused("cargo test", clippy, 2), "one clippy must hold one turn"
BLOOD = "20 1 00:30 blood build app.main -o out/app\n"
FLOW = "30 1 05:00 /bin/zsh -c sh checks/flow.sh out/app\n31 30 05:00 sh checks/flow.sh out/app\n"
for name, processes in (("blood build", BLOOD), ("flow check", FLOW)):
    assert refused("cargo test", processes, 1), f"a running {name} must hold a turn"
    assert not refused("cargo test", processes, 2), f"a running {name} must hold only one turn"
for heavy in (". ./env.sh; blood build app.main | tail -1", '"$PWD/.toolchain/blood/bin/blood" test core/change', "/bin/sh checks/flow.sh out/app", "KEEP=1 checks/flow.sh", "mbx clippy"):
    assert refused(heavy, BLOOD, 1), f"must wait for a turn: {heavy}"
for light in ("blood --version", "sh -n checks/flow.sh", "git commit -m 'blood build is faster'"):
    assert not refused(light, BLOOD, 1), f"must not wait: {light}"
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
for accepts, command, expected in (
    ("true", "cargo test -p core", True),
    ("true", "pnpm test", False),
    ("false", "cargo test -p core", False),
):
    offered = "build server" in answer(command, IDLE_CARGO, 1, f"/usr/bin/{accepts}")
    assert offered == expected, f"offload that says {accepts}, for {command}: offered is {offered}"
assert not refused("offload 'cargo test -p core'", IDLE_CARGO, 1), "a job on the build server needs no turn here"
print("Load gate checks pass.")
