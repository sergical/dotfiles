#!/usr/bin/env python3
"""Run the load gate against a fake process list."""

import json
import os
import re
import shlex
import subprocess
import tempfile
import time
from pathlib import Path

HOOK = Path(__file__).parent.parent / "dot_agents/hooks/executable_machine-load-gate.py"
CARGO = "/t/bin/cargo --config build.target-dir=/w/target test --workspace"
IDLE_CARGO = f"10 1 01:00 /b/mbx test --workspace\n11 10 01:00 {CARGO}\n"
COMPILING_CARGO = IDLE_CARGO + "".join(
    f"{pid} 11 00:05 /c/mbx-rustc rustc --crate-name a\n{pid + 1} {pid} 00:05 /t/bin/rustc --crate-name a\n"
    for pid in (12, 14, 16)
)


def answer(command, processes, slots, offload="/nowhere", wait="0"):
    """What the hook prints. With `offload=None`, MACHINE_LOAD_GATE_OFFLOAD stays as the caller set it."""
    with tempfile.TemporaryDirectory() as tmp:
        ps = Path(tmp, "ps")
        ps.write_text(f"#!/bin/sh\ncat <<'PS'\n{processes}PS\n")
        ps.chmod(0o755)
        env = {
            **os.environ,
            "PATH": f"{tmp}:{os.environ['PATH']}",
            "XDG_CACHE_HOME": tmp,
            "MACHINE_LOAD_GATE_SLOTS": str(slots),
            "MACHINE_LOAD_GATE_WAIT": wait,
            **({"MACHINE_LOAD_GATE_OFFLOAD": str(offload)} if offload else {}),
        }
        result = subprocess.run(
            ["python3", "-I", str(HOOK)], input=json.dumps({"tool_input": {"command": command}}),
            env=env, capture_output=True, text=True, check=True, timeout=8,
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
for heavy in (". ./env.sh; blood build app.main | tail -1", '"$PWD/.toolchain/blood/bin/blood" test core/change', "/bin/sh checks/flow.sh out/app", "KEEP=1 checks/flow.sh", "mbx clippy", "pnpm test; git status"):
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
with tempfile.TemporaryDirectory() as folder:
    # This `offload` accepts only the folder `ours`.
    ours = Path(folder, "our repo")
    ours.mkdir()
    offload = Path(folder, "offload")
    offload.write_text('#!/bin/sh\ncase $PWD in */"our repo") exit 0 ;; esac\nexit 1\n')
    offload.chmod(0o755)
    os.environ["OURS"], os.environ["PARENT"] = str(ours), folder
    # The hook names the test part. The rest of the command stays as it is.
    movable = (
        (f"cd '{ours}' && cargo test", "cargo test"), ('(cd "$OURS" && cargo test)', "cargo test"), ('cd "$PARENT"/"our repo" && cargo test', "cargo test"),
        (f"cd '{ours}' && mbx clippy --workspace && cargo nextest run", "mbx clippy --workspace|cargo nextest run"), (f"cd '{ours}' && pnpm --filter app run test:e2e", "pnpm --filter app run test:e2e"),
        (f"cd '{ours}' && E2E_PORT=1 pnpm --filter app exec playwright test --project=webkit | tail", "E2E_PORT=1 pnpm --filter app exec playwright test --project=webkit"),
        (["bash", "-lc", f"cd '{ours}' && cargo test 2>&1 | tail -5"], "cargo test"),
        (f"""cd '{ours}'; D=/tmp/out; cargo test --workspace one_test > "$D/map.log" 2>&1; rc=$?; grep -E "a|b" "$D/map.log" | tail -6; exit $rc""", "cargo test --workspace one_test"),
        (f"cd '{ours}' && cargo fmt --all && time cargo test -- 'a; b' && git push", "cargo test -- 'a; b'"),
        (f"cd '{ours}' && cargo nextest run -E 'test(name)' &> test.log; grep FAILED test.log", "cargo nextest run -E 'test(name)'"),
    )
    for command, tests in movable:
        reply = answer(command, "", 9, offload, wait="600")
        assert "deny" in reply, f"must go to the build server, also when this machine is free: {command}"
        asked = re.findall(r"^  replace: (.*)\n  with:    (.*)$", json.loads(reply)["hookSpecificOutput"]["permissionDecisionReason"], re.M)
        assert [shlex.split(wrapped) for _, wrapped in asked] == [["offload", test] for test in tests.split("|")], f"must send only `{tests}` to the build server: {command}"
        for test, wrapped in asked if isinstance(command, str) else ():
            command = command.replace(test, wrapped)
        assert isinstance(command, list) or "deny" not in answer(command, IDLE_CARGO, 1, offload), f"the command that the hook asked for must run: {command}"
    stays = (
        f"cd '{ours}' && pnpm test", f"cd '{ours}' && pnpm test; cargo build", f"cd '{ours}' && cargo build", "cd / && cargo test",
        f"cd '{ours}' && export SNAPSHOTS=new && cargo test", f"cd '{ours}' && for t in a b; do cargo test $t; done", f"""bash -lc 'cd "{ours}" && cargo test'""",
        f"cd '{ours}' && git commit -m 'Fix it; cargo test passes'", f"cd '{ours}' && UPDATE_GOLDENS=1 \\\n  cargo test",
        f"""cd '{ours}' && name=Settings; pnpm exec playwright test -g "opens '$name'\"""",
    )
    for command in stays:
        assert "deny" not in answer(command, "", 9, offload), f"must run here when a turn is free: {command}"
    # `offload` runs a job here with this setting. It must wait for a turn like any other job.
    os.environ["MACHINE_LOAD_GATE_OFFLOAD"] = "/dev/null"
    assert "deny" not in answer(f"cd '{ours}' && cargo test", "", 9, None), "a job that offload runs here must get a free turn"
    assert "deny" in answer(f"cd '{ours}' && cargo test", IDLE_CARGO, 1, None), "a job that offload runs here must wait when this machine is full"
    del os.environ["MACHINE_LOAD_GATE_OFFLOAD"]
assert not refused("offload 'cargo check && cargo test'", IDLE_CARGO, 1), "a job on the build server needs no turn here"
assert refused("offload 'cargo check' && cargo test", IDLE_CARGO, 1), "a local job after it does"
with tempfile.TemporaryDirectory() as folder:
    for name, hook in (("checked", "pnpm run check:fast"), ("plain", "echo pushed")):
        repo = Path(folder, name)
        subprocess.run(["git", "init", "-q", repo], check=True)
        subprocess.run(["git", "-C", repo, "config", "core.hooksPath", ".githooks"], check=True)
        Path(repo, ".githooks").mkdir()
        Path(repo, ".githooks/pre-push").write_text(f"#!/bin/sh\n{hook}\n")
        Path(repo, ".githooks/pre-push").chmod(0o755)
    for push in (f"cd {folder}/checked && git push -u origin HEAD", f"git -C '{folder}/checked' push"):
        reply = answer(push, IDLE_CARGO, 1, offload="/usr/bin/true")
        assert "deny" in reply, f"a push that runs heavy checks must wait: {push}"
        assert "build server" not in reply, f"a push must not go to the build server: {push}"
        assert not refused(push, IDLE_CARGO, 2), f"it must run when a turn is free: {push}"
    for light in (f"cd {folder}/plain && git push", f"cd {folder}/checked && git commit -m 'git push'"):
        assert not refused(light, IDLE_CARGO, 1), f"must not wait: {light}"
print("Load gate checks pass.")
