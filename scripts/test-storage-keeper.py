"""Exercise the two scratch and cache cleanup schedules in an isolated home."""

import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch


SOURCE = Path(__file__).resolve().parents[1] / "private_dot_local/private_bin/executable_storage-keeper"


class StorageKeeperTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name).resolve()
        env = patch.dict(os.environ, HOME=str(self.home), STORAGE_KEEPER_DRY_RUN="0")
        env.start()
        self.addCleanup(env.stop)
        self.keeper = runpy.run_path(str(SOURCE))

    def test_busy_uv_retries_while_other_tools_stay_on_the_weekly_schedule(self):
        state = Path(self.keeper["STATE"])
        state.mkdir(parents=True)
        weekly = state / "caches-pruned"
        weekly.touch()
        commands = self.home / "bin"
        commands.mkdir()
        for tool in ("uv", "pnpm", "npm", "brew"):
            executable = commands / tool
            executable.write_text(f'#!/bin/sh\necho "{tool}" >> "$HOME/calls"\n'
                                  f'test "{tool}" != uv || test ! -f "$HOME/busy"\n')
            executable.chmod(0o755)
        busy = self.home / "busy"
        busy.touch()
        prune = self.keeper["prune_caches"]
        with patch.dict(os.environ, PATH=str(commands)):
            prune()
            busy.unlink()
            prune()
            prune()
            eight_days_ago = time.time() - 8 * 86400
            for stamp in state.iterdir():
                os.utime(stamp, (eight_days_ago, eight_days_ago))
            prune()
        self.assertEqual((self.home / "calls").read_text().splitlines(),
                         ["uv", "uv", "pnpm", "npm", "brew", "uv"])

    def test_only_installed_dependencies_in_idle_finished_workspaces_are_removed(self):
        scratch = Path(self.keeper["T3_SCRATCH"])
        db = Path(self.keeper["T3_STATE_DB"])
        db.parent.mkdir(parents=True)
        with sqlite3.connect(db) as connection:
            connection.executescript("""
                create table orchestration_v2_projection_threads
                    (thread_id text, payload_json text, archived_at text, deleted_at text);
                create table orchestration_v2_projection_runs (thread_id text, status text);
            """)
            for name in ("done", "open", "busy", "reopened", "shared", "recent", "running", "unknown"):
                project = scratch / name
                deps = project / "node_modules"
                deps.mkdir(parents=True)
                (project / "package.json").write_text("{}")
                (deps / ".package-lock.json").write_text("{}")
                old = "2020-01-01T00:00:00Z"
                settled = {"open": None, "recent": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}.get(name, old)
                data = {"worktreePath": str(project), "settledAt": settled}
                if name == "reopened":
                    data["unsettledAt"] = "2020-01-02T00:00:00Z"
                if name != "unknown":
                    connection.execute("insert into orchestration_v2_projection_threads values (?, ?, null, null)",
                                       (name, json.dumps(data)))
                if name == "shared":
                    connection.execute("insert into orchestration_v2_projection_threads values (?, ?, null, null)",
                                       ("child", json.dumps({"worktreePath": str(project / "subproject")})))
                if name == "running":
                    connection.execute("insert into orchestration_v2_projection_runs values (?, 'running')", (name,))
        done = scratch / "done"
        (done / "uv.lock").touch()
        (done / ".venv").mkdir()
        (done / ".venv/pyvenv.cfg").touch()
        source = done / "example/node_modules/keep.js"
        source.parent.mkdir(parents=True)
        source.write_text("example")
        (source.parent / ".package-lock.json").write_text("{}")
        (source.parent.parent / "package.json").write_text("{}")
        subprocess.run(["git", "init", "-q", str(done)], check=True)
        subprocess.run(["git", "-C", str(done), "add", "-f", "example"], check=True)
        subprocess.run(["git", "-C", str(done), "-c", "user.name=Example", "-c", "user.email=test@example.invalid",
                        "commit", "-qm", "Keep the example"], check=True)
        with (scratch / "busy/package.json").open():
            self.keeper["clean_scratch_dependencies"]()
        self.assertFalse((done / "node_modules").exists())
        self.assertFalse((done / ".venv").exists())
        self.assertTrue((done / "package.json").is_file())
        self.assertEqual(source.read_text(), "example")
        for project in scratch.iterdir():
            if project != done:
                self.assertTrue((project / "node_modules").is_dir(), project.name)


if __name__ == "__main__":
    unittest.main()
