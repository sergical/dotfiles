#!/usr/bin/env python3
"""PreToolUse hook: let only a few heavy jobs run on this machine at once.

Many agents share one machine. Each one starts test runs, builds and type
checks without knowing about the others, and together they use every core
and push the machine into swap.

Reads the hook JSON on stdin (Claude Code, Codex or Cursor). A shell command that
starts a heavy job waits here until fewer than SLOTS heavy jobs are running.
When macOS reports that memory is short, about half of SLOTS count, and one
when it is critically short. One job can always run.
If it still has no turn after MAX_WAIT seconds, the hook refuses the command
and tells the agent what is running. Any other command passes at once.
A Rust test, check or lint, a browser test and a package script named `check`
or `check:fast` run on a build server first, in
a repo that `offload` accepts: the hook refuses the command at once and says
to put that part of it in `offload '...'`. The rest of the command, such as a
redirect to a log file or a `grep`, stays as it is and runs here. `offload`
runs the test on this machine when the build server cannot take it, and then
asks this hook for a turn.
A `git push` counts as heavy when the repo's pre-push hook runs a heavy command.

The hook never blocks on its own errors: if it fails, the command runs.
"""

import json
import os
import re
import shlex
import subprocess
import sys
import time

CORES = os.cpu_count() or 4
# ~/.zshenv caps each job at about a third of the cores, so this many jobs fit.
SLOTS = int(os.environ.get("MACHINE_LOAD_GATE_SLOTS") or max(2, CORES // 4))
MAX_WAIT = int(os.environ.get("MACHINE_LOAD_GATE_WAIT") or 240)
OFFLOAD = os.path.expanduser(os.environ.get("MACHINE_LOAD_GATE_OFFLOAD") or "~/.local/bin/offload")
POLL = 4
# A job older than this that uses no CPU is a watcher or is stuck. It must not
# hold a turn forever. A full check can work for hours, so one that still uses
# this much of a core, with all the processes it started, keeps its turn. It
# loses the turn after it was seen idle for IDLE_FOR seconds, not at one quiet moment.
MAX_JOB_AGE = 30 * 60
WORKING_CPU = 1.0
IDLE_FOR = int(os.environ.get("MACHINE_LOAD_GATE_IDLE") or 60)
# A job that just got a turn does not show in `ps` yet. Count it for this long.
RESERVATION_AGE = 12
STATE = os.path.join(
    os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"),
    "machine-load-gate",
)

# Where a command can start: the start of the line, after a shell operator,
# or after a wrapper such as `npx`. Variable assignments may come first.
START = (
    r"(?:^|[;&|({]|\b(?:then|do|time|exec|env|nice|npx|bunx|pnpx|xargs|corepack|caffeinate(?:\s+-\w+)*|timeout\s+\S+)(?=\s)|\b(?:ba|z)?sh\s+-l?c\s+[\'\"]?)\s*"
    r"(?:[A-Za-z_][A-Za-z0-9_]*=\S*\s+)*"
)
RUNNER = r"(?:pnpm|npm|yarn|bun|vp)(?:\s+(?:run|exec|-s|--silent|-r|-w|(?:--filter|--dir|-F|-C)[\s=]\S+))*\s+"
HEAVY_COMMAND = re.compile(
    START
    + r"(?:"
    + r"(?:" + RUNNER + r")?(?:\S*/)?(?:vitest|jest|tsc|tsgo|turbo|nx|xcodebuild)(?=[\s\'\");&|]|$)"
    + r"|(?:" + RUNNER + r")?playwright\s+test\b"
    + r"|(?:" + RUNNER + r")?(?:next|vite)\s+build\b"
    + r"|go\s+(?:build|test|vet|install)\b"
    + r"|(?:cargo|mbx)\s+(?:\+\S+\s+)?(?:build|test|check|clippy|run|nextest|tauri|install)\b"
    + r"|(?:\S*/)?blood[\'\"]?\s+(?:build|test|check|bench|lint)\b"
    + r"|(?:(?:\S*/)?(?:ba|z)?sh\s+)?(?:\S*/)?checks/flow\.sh\b"
    + r"|swift\s+(?:build|test)\b"
    + r"|" + RUNNER + r"(?:tests?|check|typecheck|type-check|build|verify|validate|ci|e2e)(?::[\w:-]+)?(?=[\s\'\");&|]|$)"
    + r")",
    re.MULTILINE,
)

# What `offload` can run on a build server. `cargo build` is not here: the
# program it writes is wanted on this machine.
MOVABLE_COMMAND = re.compile(
    START
    + r"(?:"
    + r"(?:cargo|mbx)\s+(?:\+\S+\s+)?(?:test|check|clippy|nextest)\b"
    + r"|(?:" + RUNNER + r")?playwright\s+test\b"
    + r"|" + RUNNER + r"(?:test:)?e2e(?=[\s\'\");&|]|$)"
    # A repo's whole check, which runs the Rust lint and tests among others.
    + r"|" + RUNNER + r"check(?::fast)?(?=[\s\'\");&|]|$)"
    + r")",
    re.MULTILINE,
)
# Only the test part of a step goes in `offload '...'`: the words up to the
# first redirect, pipe or closing bracket. A word such as `time` stays in front.
STEP = re.compile(r"&&|\|\||;|\n|(?<![>&])&(?![>&])")
QUOTED = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"")
OPENING = re.compile(r"^[\s({]*(?:(?:then|do|else|time|exec|caffeinate(?:\s+-\w+)*)\s+)*")
TEST_END = re.compile(r"\s*(?:\d*[<>]|&>)|[|)]")
# After these the test may read a setting that the build server does not get.
SETS_ENVIRONMENT = re.compile(r"(?:export|source|\.|set\s+-a|declare\s+-x|typeset\s+-x)(?:\s|$)")
SHELL_IN_QUOTES = re.compile(r"\b(?:ba|z)?sh\s+-l?c\s+['\"]")

# The quoted command of `offload` runs on the build server, not here.
OFFLOADED = re.compile(r"(?<![\w-])offload\s+(?:'[^']*'|\"[^\"]*\")")
WORD = r"((?:'[^']*'|\"[^\"]*\"|\\.|[^\s;&|'\"\\])+)"
CHANGE_FOLDER = re.compile(r"(?:^|[\s'\"(;&])cd\s+" + WORD)
PUSH = re.compile(START + r"git\s+(?:-C\s+" + WORD + r"\s+|-c\s+\S+\s+|--?[\w-]+(?:=\S+)?\s+)*push\b", re.MULTILINE)

# The one process that stands for each running job, as `ps` shows it.
JOBS = (
    ("tests", re.compile(r"/vitest/vitest\.mjs|^node \(vitest\)|(?:^|/)go\s+test\b|(?:^|/)bun(?:\.exe)?\s+test\b|/jest/bin/jest|/playwright(?:-core)?/cli\.js\s+test\b|/@playwright/test/cli\.js\s+test\b")),
    ("type check", re.compile(r"(?:^|/)(?:tsc|tsgo)(?:\s|$)|/typescript/(?:bin|lib)/tsc\b")),
    ("build", re.compile(r"/next/dist/bin/next\s+build|/vite/bin/vite\.js\s+build|(?:^|/)go\s+(?:build|vet|install)\b|(?:^|/)(?:xcodebuild|swift-build)(?:\s|$)")),
    ("blood build or test", re.compile(r"^(?:\S*/)?blood\s+(?:build|test|check|bench|lint)\b")),
    ("full flow check", re.compile(r"^(?:\S*/)?(?:ba|z)?sh\s+(?:\S*/)?checks/flow\.sh\b")),
)
# The shell that an agent command runs in repeats the command text. Skip it.
SHELL = re.compile(r"^\S*(?:zsh|bash|sh)\s+-")
# `cargo run` and `cargo tauri dev` stay alive while the app runs, so they count
# only while they compile. The mbx shim puts options before the subcommand, and
# starts each rustc through its own wrapper process.
CARGO = re.compile(r"(?:^|/)cargo(?:-\w+)?\s")
CARGO_JOB = re.compile(r"(?:^|/)cargo(?:-\w+)?\s+(?:--config\s+\S+\s+|[+-]\S+\s+)*(?:build|test|check|clippy|nextest|install)\b")
RUSTC = re.compile(r"(?:^|/)rustc(?:\s|$)")
WATCHER = re.compile(r"\s(?:--watch|-w|watch)(?:\s|$)")
# Text written to a file with `<<EOF` is not a command. Text piped to a shell is.
# So is a `$(...)` or backtick command in the text, unless the tag is quoted.
HEREDOC = re.compile(
    r"^(?P<line>[^\n]*?<<-?\s*(?P<q>['\"\\]?)(?P<tag>\w+)[^\n]*\n)(?P<body>.*?)^\s*(?P=tag)[ \t]*$",
    re.MULTILINE | re.DOTALL,
)
RUNS_HEREDOC = re.compile(r"(?:^|[\s;&|(/])(?:ba|z|s)?sh(?=[\s<]|$)")


def command_of(payload):
    command = (payload.get("tool_input") or {}).get("command") or payload.get("command")
    if isinstance(command, list):
        # Codex sends ["bash", "-lc", "<script>"]. Check each part by itself.
        command = "\n".join(str(part) for part in command)
    return command if isinstance(command, str) else ""


def substitutions(text):
    """Return each command the shell runs to fill in `text`, one per line."""
    commands = []
    start = depth = 0
    closer = None
    for token in re.finditer(r"\\.|\$\(|[()`]", text, re.DOTALL):
        mark = token.group()
        if closer is None:
            if mark in ("$(", "`"):
                closer = ")" if mark == "$(" else "`"
                start, depth = token.end(), 1
        elif mark == closer:
            depth -= 1
            if depth == 0:
                commands.append(text[start:token.start()])
                closer = None
        elif closer == ")" and mark in ("$(", "("):
            depth += 1
    if closer:
        commands.append(text[start:])
    return "".join(command + "\n" for command in commands)


def without_file_text(command):
    def keep_commands(heredoc):
        if RUNS_HEREDOC.search(heredoc["line"]):
            return heredoc.group(0)
        if heredoc["q"]:
            return heredoc["line"]
        return heredoc["line"] + substitutions(heredoc["body"])

    return HEREDOC.sub(keep_commands, command)


def seconds(etime):
    """`ps` prints elapsed time as [[dd-]hh:]mm:ss."""
    days, _, clock = etime.rpartition("-")
    parts = [int(part) for part in clock.split(":")]
    while len(parts) < 3:
        parts.insert(0, 0)
    return int(days or 0) * 86400 + parts[0] * 3600 + parts[1] * 60 + parts[2]


def running_jobs():
    """Return one (kind, age in seconds, command) for each heavy job."""
    output = subprocess.run(
        ["ps", "-Ao", "pid=,ppid=,%cpu=,etime=,command="],
        capture_output=True, text=True, timeout=20,
    ).stdout
    rows = [fields for fields in (line.split(None, 4) for line in output.splitlines()) if len(fields) == 5]
    cpu = {}
    children = {}
    for pid, parent, percent, _, _ in rows:
        cpu[pid] = float(percent.replace(",", "."))
        if pid != parent:
            children.setdefault(parent, []).append(pid)

    idle = set()

    def gave_up(job, age):
        """An old job that was idle for a while. Its own process often idles while the ones it started work."""
        total, tree = 0.0, [job]
        while tree:
            pid = tree.pop()
            total += cpu[pid]
            tree += children.get(pid, [])
        if age <= MAX_JOB_AGE or total >= WORKING_CPU:
            return False
        idle.add(f"{job}.idle")
        seen = os.path.join(STATE, f"{job}.idle")
        if not os.path.exists(seen):
            open(seen, "w").close()
        return time.time() - os.path.getmtime(seen) >= IDLE_FOR

    jobs = []
    parents = {}
    cargo = {}
    rustc = {}
    for pid, parent, _, etime, command in rows:
        parents[pid] = parent
        age = seconds(etime)
        if RUSTC.search(command):
            if not gave_up(pid, age):
                rustc[pid] = age
            continue
        if WATCHER.search(command) or SHELL.search(command):
            continue
        if CARGO.search(command):
            cargo[pid] = (age, command) if CARGO_JOB.search(command) and not gave_up(pid, age) else None
            continue
        for kind, pattern in JOBS:
            if pattern.search(command):
                if not gave_up(pid, age):
                    jobs.append((kind, age, command))
                break
    for name in os.listdir(STATE):
        if name.endswith(".idle") and name not in idle:
            os.unlink(os.path.join(STATE, name))
    # One cargo command runs many rustc processes, and `cargo clippy` runs a
    # `cargo check`. Count the command once.
    builds = {}
    for pid, job in cargo.items():
        owner = parents[pid]
        while owner in parents and not cargo.get(owner):
            owner = parents[owner]
        if job and not cargo.get(owner):
            builds[pid] = job
    for pid, age in rustc.items():
        owner = pid
        while owner in parents and owner not in cargo:
            owner = parents[owner]
        if not cargo.get(owner):
            build = owner if owner in cargo else parents[pid]
            builds[build] = max((age, "cargo"), builds.get(build, (0, "cargo")))
    jobs += [("rust build or test", age, command) for age, command in builds.values()]
    return jobs


def reservations(now):
    count = 0
    for name in os.listdir(STATE):
        path = os.path.join(STATE, name)
        if not name.endswith(".turn"):
            continue
        try:
            if now - os.path.getmtime(path) < RESERVATION_AGE:
                count += 1
            else:
                os.unlink(path)
        except OSError:
            pass
    return count


def slots_now():
    """How many heavy jobs may run with the memory this machine has now."""
    try:
        # macOS: 1 is enough memory, 2 is short, 4 is critically short. Used swap
        # is no sign: it stays used after the memory is free again.
        level = int(subprocess.run(
            ["sysctl", "-n", "kern.memorystatus_vm_pressure_level"], capture_output=True, text=True, timeout=5,
        ).stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return SLOTS
    # Never zero: when something else fills the memory, one job still runs.
    return 1 if level >= 4 else (SLOTS + 1) // 2 if level >= 2 else SLOTS


def take_turn():
    """Take a turn if one is free. Return the turns there are and the jobs in the way."""
    import fcntl

    with open(os.path.join(STATE, "lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        jobs = running_jobs()
        slots = slots_now()
        if len(jobs) + reservations(time.time()) < slots:
            open(os.path.join(STATE, f"{os.getpid()}.turn"), "w").close()
            return None
        return slots, jobs


def describe(jobs):
    home = os.path.expanduser("~")
    lines = []
    for kind, age, command in sorted(jobs, key=lambda job: -job[1]):
        where = re.search(r"/(?:worktrees/[^/\s]+|src|scratch)/[^/\s]+", command)
        place = where.group(0).lstrip("/") if where else command.replace(home, "~")[:70]
        lines.append(f"  - {kind}, running {age // 60} min {age % 60} s: {place}")
    return "\n".join(lines)


def enter(folder, word):
    """The folder after `cd <word>`, with the word as the shell reads it."""
    return os.path.join(folder or "", os.path.expandvars(os.path.expanduser("".join(shlex.split(word)))))


def push_runs_checks(command, folder):
    push = PUSH.search(command)
    if not push:
        return False
    change = CHANGE_FOLDER.search(command[:push.end()])
    if change:
        folder = enter(folder, change.group(1))
    if push.group(1):
        folder = enter(folder, push.group(1))
    hook = subprocess.run(
        ["git", "rev-parse", "--git-path", "hooks/pre-push"], cwd=folder or None, capture_output=True, text=True, timeout=10,
    ).stdout.strip()
    hook = os.path.join(folder or "", hook)
    if not os.access(hook, os.X_OK) or not os.path.isfile(hook):
        return False
    with open(hook, errors="replace") as text:
        return bool(HEAVY_COMMAND.search(text.read()))


def movable_tests(command, folder):
    """The test parts of the command that `offload` can run, if it accepts the repo."""
    # A line that ends with `\` goes on, and its first part may hold a setting.
    if SHELL_IN_QUOTES.search(command) or "\\\n" in command or not os.access(OFFLOAD, os.X_OK):
        return []
    # A `;` in quotes does not end a step, so hide quoted text while splitting.
    plain = QUOTED.sub(lambda quoted: "x" * len(quoted.group()), command)
    tests = []
    at = 0
    for step in [*STEP.finditer(plain), None]:
        stop = step.start() if step else len(plain)
        at += OPENING.match(plain[at:stop]).end()
        if SETS_ENVIRONMENT.match(plain, at, stop):
            return []
        cut = TEST_END.search(plain, at, stop)
        test = command[at:cut.start() if cut else stop].strip()
        # The build server does not know this shell's variables, so `$t` stays here.
        # In single quotes, as in `-E 'test(name)'`, these are plain characters.
        if MOVABLE_COMMAND.match(test) and not re.search(r"[$`(){}\\]", QUOTED.sub(lambda quoted: quoted.group() if quoted.group()[0] == '"' else "", test)) and test not in tests:
            tests.append(test)
        at = step.end() if step else stop
    if not tests:
        return []
    change = CHANGE_FOLDER.search(command[:command.index(tests[0])])
    if change:
        folder = enter(folder, change.group(1))
    try:
        return tests if subprocess.run([OFFLOAD, "--check"], cwd=folder or None, capture_output=True, timeout=10).returncode == 0 else []
    except OSError:
        return []


def quote(test):
    """The test as one word for the shell, in the form that is easiest to read."""
    return f'"{test}"' if "'" in test and not re.search(r'["$`\\!]', test) else shlex.quote(test)


def refuse(cursor, reason):
    if cursor:
        print(json.dumps({"permission": "deny", "agent_message": reason, "user_message": reason.split(". ")[0] + "."}))
        return
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))


def main():
    payload = json.load(sys.stdin)
    command = OFFLOADED.sub("offload", without_file_text(command_of(payload)))
    if not HEAVY_COMMAND.search(command) and not push_runs_checks(command, payload.get("cwd")):
        return
    cursor = payload.get("hook_event_name") == "beforeShellExecution"
    tests = movable_tests(command, payload.get("cwd"))
    if tests:
        refuse(cursor, (
            "This command did not run. In this repo, Rust tests, checks and lints, "
            "browser tests and the check script go through offload, which runs them on a build "
            "server, because other agents share this machine. Run the same command "
            "again with only this change:\n"
            + "".join(f"  replace: {test}\n  with:    offload {quote(test)}\n" for test in tests)
            + "Leave the rest as it is: a cd, a redirect to a file, a pipe to grep "
            "or tail and the other steps stay outside the quotes and run here. "
            "offload copies the checkout as it is at that moment, shows the test's "
            "output here and returns its exit code. A test that needs this machine, "
            "or that the build server cannot take, runs here: offload says so and "
            "does it by itself. Files that the test writes on the build server stay "
            "there. Do not rewrite the command in another way to get past this check."
        ))
        return
    os.makedirs(STATE, exist_ok=True)
    deadline = time.time() + MAX_WAIT
    while True:
        full = take_turn()
        if full is None:
            return
        slots, jobs = full
        if time.time() >= deadline:
            refuse(cursor, (
                f"This command did not run. It starts a heavy job, and this machine "
                f"lets {slots} heavy jobs (tests, builds, type checks) run at once, "
                f"because other agents share it. "
                f"{'' if slots == SLOTS else f'It is short of memory, so that is fewer than the usual {SLOTS}. '}It waited {MAX_WAIT} seconds for a "
                f"turn. The load is {os.getloadavg()[0]:.0f} on {CORES} cores. Running now:\n"
                f"{describe(jobs)}\n"
                "Run the same command again to wait for the next turn. To need less "
                "time when your turn comes, run only the test files for what you "
                "changed. Do not rewrite the command to get past this check. If a "
                "job in the list is yours and is stuck, stop it."
            ))
            return
        time.sleep(min(POLL, max(0, deadline - time.time())))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
