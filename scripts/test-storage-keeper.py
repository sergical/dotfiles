"""Exercise Storage Keeper in an isolated home."""

import json
import os
from pathlib import Path
import plistlib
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

    def test_removed_workspaces_lose_old_build_products_but_keep_sources_and_logs(self):
        root = self.home / "Library/Developer/Xcode/DerivedData"
        worktrees = Path(self.keeper["T3_WORKTREES"])
        old = time.time() - 2 * 86400
        for name in ("removed", "active", "recent", "building", "other"):
            project = (self.home / "src" if name == "other" else worktrees) / "example" / name
            if name == "active":
                project.mkdir(parents=True)  # Project file may be temporarily absent during generation.
            folder = root / name
            folder.mkdir(parents=True)
            (folder / "info.plist").write_bytes(plistlib.dumps({"WorkspacePath": str(project / "App.xcodeproj")}))
            for path in ("Build/app", "Index.noindex/db", "SourcePackages/artifacts/lib", "Logs/log",
                         "SourcePackages/checkouts/source", "SourcePackages/repositories/git"):
                file = folder / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text("data")
            if name != "recent":
                for path in [folder, *folder.rglob("*")]:
                    os.utime(path, (old, old))
        clean = self.keeper["clean_xcode_caches"]
        with (root / "building/Build/app").open():
            with patch.dict(clean.__globals__, DRY_RUN=True):
                clean()
            self.assertTrue((root / "removed/Build/app").exists())
            clean()
        for folder in root.iterdir():
            for path in ("Build/app", "Index.noindex/db", "SourcePackages/artifacts/lib"):
                self.assertEqual((folder / path).exists(), folder.name != "removed", folder / path)
            for path in ("Logs/log", "SourcePackages/checkouts/source", "SourcePackages/repositories/git"):
                self.assertEqual((folder / path).read_text(), "data")

    def test_only_old_duplicates_in_the_shutdown_test_app_are_removed(self):
        devices = self.home / "Library/Developer/CoreSimulator/Devices"
        bundle = "com.sergical.readily"
        old = time.time() - 3 * 86400
        copies = {}
        for name, state, identifier in (("Readily tests", 1, bundle), ("Readily tests", 3, bundle),
                                        ("iPhone", 1, bundle), ("Readily tests", 1, "example.other")):
            device = devices / str(len(copies))
            app = device / "data/Containers/Data/Application/example"
            app.mkdir(parents=True)
            (device / "device.plist").write_bytes(plistlib.dumps({"name": name, "state": state}))
            (app / ".com.apple.mobile_container_manager.metadata.plist").write_bytes(
                plistlib.dumps({"MCMMetadataIdentifier": identifier}))
            files = []
            for n, content in enumerate((b"same", b"same", b"else", b"same")):
                path = app / "tmp" / f"00000000-0000-4000-8000-{n:012}" / ("a" * 24 + ".mp3")
                path.parent.mkdir(parents=True)
                path.write_bytes(content)
                if n != 3:
                    os.utime(path, (old + n, old + n))
                files.append(path)
            cache = app / "Library/Caches/com.apple.nsurlsessiond/Downloads" / bundle
            cache.mkdir(parents=True)
            for n, content in enumerate((b"same", b"only")):
                path = cache / f"CFNetworkDownload_{n}.tmp"
                path.write_bytes(content)
                os.utime(path, (old, old))
                files.append(path)
            copies[device] = files
        clean = self.keeper["clean_test_downloads"]
        with patch.dict(clean.__globals__, DRY_RUN=True):
            clean()
        self.assertTrue(all(p.exists() for files in copies.values() for p in files))
        clean()
        for device, files in copies.items():
            expected = [False, True, True, True, False, True] if device.name == "0" else [True] * 6
            self.assertEqual([path.exists() for path in files], expected, device)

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
