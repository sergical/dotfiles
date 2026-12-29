"""Exercise Storage Keeper in an isolated home."""

import datetime
import json
import os
from pathlib import Path
import plistlib
import runpy
import sqlite3
import subprocess
import sys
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

    def test_mbx_cleans_old_incremental_state_only_for_removed_worktrees(self):
        worktrees = Path(self.keeper["T3_WORKTREES"]) / "example"
        (worktrees / "live").mkdir(parents=True)
        (worktrees.parent / "direct/.git").mkdir(parents=True)
        cache = self.home / "cache"
        old = time.time() - 2 * 86400
        for name, workspace in (
            ("gone", worktrees / "gone"),
            ("recent", worktrees / "recent"),
            ("live", worktrees / "live/native"),
            ("direct", worktrees.parent / "direct/native"),
            ("other", self.home / "src/other"),
        ):
            marker = cache / "incremental" / name / "checkout.json"
            marker.parent.mkdir(parents=True)
            marker.write_text(json.dumps({"version": 1, "workspace_root": str(workspace)}))
            if name != "recent":
                os.utime(marker, (old, old))

        mbx = self.home / "mbx"
        mbx.write_text('#!/bin/sh\nif [ "$*" = "cache dir" ]; then echo "$HOME/cache/actions"; '
                       'else echo "$*" >> "$HOME/calls"; fi\n')
        mbx.chmod(0o755)
        clean = self.keeper["clean_mbx_caches"]
        with patch.dict(os.environ, PATH=str(self.home)):
            with patch.dict(clean.__globals__, DRY_RUN=True):
                clean()
            self.assertFalse((self.home / "calls").exists())
            clean()
        self.assertEqual((self.home / "calls").read_text().splitlines(), [f"clean --under {worktrees / 'gone'}"])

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

        candidate = copies[devices / "0"][3]
        queue_copy = candidate.parent.parent / ("queue-" + candidate.parent.name + ".downloads") / candidate.name
        queue_copy.parent.mkdir()
        queue_copy.write_bytes(candidate.read_bytes())
        yesterday = time.time() - 18 * 3600
        os.utime(queue_copy, (yesterday - 1, yesterday - 1))
        os.utime(candidate, (yesterday, yesterday))
        clean()
        self.assertTrue(candidate.exists())
        with patch.dict(clean.__globals__, PERSONAL=True):
            clean()
        self.assertTrue(candidate.exists())
        self.assertFalse(copies[devices / "0"][1].exists())
        self.assertFalse(queue_copy.exists())

    def test_only_superseded_successes_of_idle_workspaces_expire(self):
        old = time.time() - 10 * 86400
        root = self.home / "src/readily-worktree-archive"
        def record(day, verdict):
            path = root / "example/proof/verify" / f"202611{day:02}-093000"
            bundle = path / "testPlayback-093001.xcresult"
            bundle.mkdir(parents=True)
            (bundle / "Info.plist").write_bytes(plistlib.dumps({"rootId": {"hash": "result"}}))
            report = bundle.with_suffix(".log")
            report.write_text(verdict + "\n")
            movie = bundle.with_suffix(".mp4")
            movie.write_bytes(b"video")
            for entry in (bundle, bundle / "Info.plist", report, movie):
                os.utime(entry, (old + day, old + day))
            return bundle, report, movie

        success = "** TEST EXECUTE SUCCEEDED **"
        expired = record(1, success)
        failed = record(2, "** TEST EXECUTE FAILED **")
        incomplete = record(3, "Starting tests")
        recent = record(4, success)
        recent[2].touch()
        latest = record(5, success)
        cleanup = self.keeper["clean_verification"]
        with patch.dict(cleanup.__globals__, DRY_RUN=True):
            cleanup({})
        with expired[1].open():
            cleanup({})
            self.assertTrue(all(path.exists() for path in expired))
        cleanup({})
        self.assertFalse(any(path.exists() for path in expired))
        for files in (failed, incomplete, recent, latest):
            self.assertTrue(all(path.exists() for path in files))

    def test_only_untracked_verification_builds_in_finished_workspaces_expire(self):
        db = Path(self.keeper["T3_STATE_DB"])
        db.parent.mkdir(parents=True)
        root = Path(self.keeper["T3_WORKTREES"]) / "readily"
        old = time.time() - 2 * 86400
        connection = sqlite3.connect(db)
        self.addCleanup(connection.close)
        connection.executescript("""
            create table orchestration_v2_projection_threads
                (thread_id text, payload_json text, archived_at text, deleted_at text);
            create table orchestration_v2_projection_runs (thread_id text, status text);
        """)
        with connection:
            for name in ("done", "busy", "tracked"):
                project = root / name
                derived = project / "build/verify/derived"
                (derived / "Build").mkdir(parents=True)
                (derived / "info.plist").write_bytes(plistlib.dumps({"WorkspacePath": str(project / "Readily.xcodeproj")}))
                (derived / "Build/app").write_text("binary")
                (derived / "Logs").mkdir()
                for item in derived.rglob("*"):
                    os.utime(item, (old, old))
                subprocess.run(["git", "init", "-q", str(project)], check=True)
                if name == "tracked":
                    subprocess.run(["git", "-C", str(project), "add", "-f", "build"], check=True)
                subprocess.run(["git", "-C", str(project), "-c", "user.name=Example", "-c", "user.email=test@example.invalid",
                                "commit", "--allow-empty", "-qm", "Start"], check=True)
                connection.execute("insert into orchestration_v2_projection_threads values (?, ?, '2020-01-01', null)",
                                   (name, json.dumps({"worktreePath": str(project)})))
            connection.execute("insert into orchestration_v2_projection_runs values ('busy', 'running')")
        self.keeper["clean_verification"](self.keeper["thread_folders"]())
        for project in root.iterdir():
            self.assertEqual((project / "build/verify/derived/Build/app").exists(), project.name != "done")
            self.assertTrue((project / "build/verify/derived/Logs").is_dir())

    def test_growth_reports_the_directory_that_grew_and_dry_runs_preserve_the_baseline(self):
        state = Path(self.keeper["STATE"])
        state.mkdir(parents=True)
        simulator = self.home / "Library/Developer/CoreSimulator/Devices"
        simulator.mkdir(parents=True)
        # Exercise du on real files without allocating gigabytes.
        sample = simulator / "recording"
        sample.write_bytes(b"abc" * 4096)
        measure = self.keeper["storage_growth"]
        with patch.dict(measure.__globals__, DRY_RUN=True):
            measure()
        self.assertFalse(list(state.iterdir()))
        self.assertEqual(measure(), ("", False))
        baseline = state / "categories.json"
        self.assertGreater(json.loads(baseline.read_text())["Simulators"], 0)
        with patch.dict(measure.__globals__, measure_storage=lambda: {"Simulators": 7_000_000_000}):
            changes, rapid = measure()
        self.assertTrue(rapid)
        self.assertIn("Simulators", changes)

        with patch.dict(measure.__globals__, measure_storage=lambda: {}):
            measure()
        self.assertIn("Simulators", json.loads(baseline.read_text()))

    def test_a_growth_warning_does_not_hide_a_later_low_space_warning(self):
        state = Path(self.keeper["STATE"])
        state.mkdir(parents=True)
        notify = self.keeper["notify_if_low"]
        # Keep the real notification history, intercept only the Mac's delivery.
        with patch.dict(notify.__globals__, FLOOR_GB=80, PERSONAL=True), patch("subprocess.run") as deliver:
            for free in (300, 120, 110, 75, 70):
                notify(free, "Builds +6 GB", True)
            notices = [call.args[0][-1] for call in deliver.call_args_list]
        self.assertEqual(len(notices), 2)
        self.assertIn("120 GB", notices[0])
        self.assertIn("75 GB", notices[1])

    def test_snapshots_go_only_when_space_is_low_and_a_finished_backup_holds_them(self):
        remove = self.keeper["remove_backed_up_snapshots"]
        now, hour = 1_800_000_000, 3600
        utc = lambda age: datetime.datetime.fromtimestamp(now - age, datetime.timezone.utc).replace(tzinfo=None)

        def drive(started=2 * hour, ended=hour, result=0):
            return {"RESULT": result, "ReferenceLocalSnapshotDate": utc(started), "SnapshotDates": [utc(ended)]}

        def removed(*drives, free=20, running=0, zones=(-5, -5, -5, -5)):
            """Which of 4 snapshots went: 0 and 1 are older than the backup's own (2), and 3 is newer."""
            deleted = []
            ages = (7 * hour + 60, 3 * hour + 30, 2 * hour, 100)
            snapshots = [
                {"SnapshotXID": 10 + i, "SnapshotUUID": str(i),
                 "SnapshotName": f"com.apple.TimeMachine.{utc(age - zone * hour):%Y-%m-%d-%H%M%S}.local"}
                for i, (age, zone) in enumerate(zip(ages, zones))
            ]

            def mac(*command, timeout=300):
                if command[0] == "defaults":
                    return plistlib.dumps({"Destinations": drives}).decode()
                if command[:2] == ("diskutil", "info"):
                    return plistlib.dumps({"DeviceIdentifier": "disk3s5"}).decode()
                if command[:3] == ("diskutil", "apfs", "listSnapshots"):
                    return plistlib.dumps({"Snapshots": snapshots}).decode()
                if command == ("tmutil", "status"):
                    return f"    Running = {running};\n"
                self.assertEqual(command[:5], ("diskutil", "apfs", "deleteSnapshot", "disk3s5", "-uuid"))
                deleted.append(int(command[5]))
                return ""

            with patch.dict(remove.__globals__, run=mac, free_gb=lambda: free, FLOOR_GB=80), \
                    patch("time.time", return_value=now):
                remove()
            return deleted

        self.assertEqual(removed(drive()), [0, 1])
        self.assertEqual(removed(drive(), zones=(-5, -5, -4, -4)), [0, 1], "the Mac moved one time zone east")
        self.assertEqual(removed(drive(), zones=(-4, -4, -5, -5)), [0, 1], "the clock went back")
        self.assertEqual(removed(drive(), drive(3 * hour + 30, 3 * hour)), [0], "a second drive needs its own")
        self.assertEqual(removed(drive(), free=100), [], "space is not low")
        self.assertEqual(removed(drive(), running=1), [], "a backup is running")
        self.assertEqual(removed(drive(result=1)), [], "the backup failed")
        self.assertEqual(removed(drive(97 * hour, 96 * hour)), [], "the backup drive is away")
        self.assertEqual(removed(drive(ended=3 * hour)), [], "a newer backup did not finish")
        self.assertEqual(removed(), [], "no backup drive")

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

    def test_build_folders_of_finished_worktrees_go_unless_a_repository_is_inside(self):
        worktree = Path(self.keeper["T3_WORKTREES"]) / "app/done"
        checkout = worktree / "node_modules/dependency"
        installed = worktree / "packages/web/node_modules/dependency"
        for folder in (checkout, installed):
            folder.mkdir(parents=True)
            (folder / "index.js").write_text("code")
        subprocess.run(["git", "init", "-q", str(checkout)], check=True)
        self.keeper["clean_worktrees"]({str(worktree): True})
        self.assertTrue((checkout / "index.js").exists())
        self.assertFalse(installed.exists())

    def test_only_idle_worktrees_whose_every_file_is_merged_or_rebuilt_are_removed(self):
        db = Path(self.keeper["T3_STATE_DB"])
        db.parent.mkdir(parents=True)
        def git(folder, *command):
            return subprocess.run(["git", "-C", str(folder), "-c", "user.name=Example", "-c",
                                   "user.email=test@example.invalid", *command],
                                  check=True, capture_output=True, text=True).stdout.strip()
        main = self.home / "main"
        main.mkdir()
        git(main, "init", "-q")
        git(main, "remote", "add", "origin", "https://github.com/example/app.git")
        (main / ".gitignore").write_text(".env\nnode_modules\ndist\ntarget\n")
        git(main, "add", ".")
        git(main, "commit", "-qm", "Start")
        root = Path(self.keeper["T3_WORKTREES"]) / "app"
        old = time.time() - 6 * 86400
        with sqlite3.connect(db) as connection:
            connection.executescript("""
                create table orchestration_v2_projection_threads
                    (thread_id text, payload_json text, archived_at text, deleted_at text);
                create table orchestration_v2_projection_runs (thread_id text, status text);
            """)
            for name in ("merged", "unmerged", "changed", "new-file", "secret", "built", "named-target", "recent", "open", "busy"):
                project = root / name
                git(main, "worktree", "add", "-q", "-b", name, str(project))
                (project / "work.txt").write_text(name)
                git(project, "add", ".")
                git(project, "commit", "-qm", name)
                (project / "node_modules").mkdir()
                (project / "node_modules/package.js").write_text("installed")
                extra = {"changed": "work.txt", "new-file": "notes.md", "secret": ".env", "built": "dist/.env",
                         "named-target": "target/test.log"}.get(name)
                if extra:
                    (project / extra).parent.mkdir(exist_ok=True)
                    (project / extra).write_text("only here")
                if name != "recent":
                    for item in project.rglob("*"):
                        os.utime(item, (old, old))
                if name == "open":
                    connection.execute("insert into orchestration_v2_projection_threads values (?, ?, null, null)",
                                       (name, json.dumps({"worktreePath": str(project)})))
        commands = self.home / "bin"
        commands.mkdir()
        gh = commands / "gh"
        gh.write_text(f'#!/bin/sh\ncase "$*" in *{git(root / "unmerged", "rev-parse", "HEAD")}*) echo false;; *) echo true;; esac\n')
        gh.chmod(0o755)
        clean = self.keeper["remove_merged_worktrees"]
        everything = {path.name for path in root.iterdir()}
        with patch.dict(os.environ, PATH=f"{commands}:{os.environ['PATH']}"), (root / "busy/work.txt").open():
            with patch.dict(clean.__globals__, DRY_RUN=True):
                clean()
            self.assertEqual({path.name for path in root.iterdir()}, everything)
            clean()
        self.assertEqual({path.name for path in root.iterdir()}, everything - {"merged"})
        self.assertEqual(git(main, "show", "merged:work.txt"), "merged")

    def test_old_wrangler_images_go_while_recent_used_and_local_ones_stay(self):
        now = time.time()
        stamp = lambda days: time.strftime("%Y-%m-%dT%H:%M:%S.346078917Z", time.gmtime(now - days * 86400))
        # id: names, days since it was built, days since it was last named
        images = {
            "old": (["cloudflare-dev/app:1", "registry.cloudflare.com/team/app:1"], 3, 2),
            "rebuilt": (["cloudflare-dev/app:2"], 3, 0),
            "container": (["cloudflare-dev/app:3"], 3, 2),
            "local": (["examples-demo:arm64"], 90, 90),
            "mixed": (["cloudflare-dev/app:4", "my-app:latest"], 3, 2),
            "deploy": (["registry.cloudflare.com/team/app:5"], 3, 2),
        }
        details = {
            name: [{"RepoTags": tags, "Created": stamp(built), "Metadata": {"LastTagTime": stamp(named)}, "Size": 1}]
            for name, (tags, built, named) in images.items()
        }
        (self.home / "details.json").write_text(json.dumps(details))
        docker = self.home / "bin/docker"
        docker.parent.mkdir()
        docker.write_text(f"""#!{sys.executable}
import json, sys
from pathlib import Path
home = Path({str(self.home)!r})
args = sys.argv[3:]  # after --host <socket>
details = json.loads((home / "details.json").read_text())
with open(home / "calls", "a") as calls:
    calls.write(" ".join(args) + "\\n")
if args[0] == "ps":
    print("c0ffee")
elif args[0] == "inspect" and args[-1] == "c0ffee":
    print("container")
elif args[0] == "images":
    print("\\n".join(details))
elif args[:2] == ["image", "inspect"]:
    print(json.dumps(details[args[2]]))
""")
        docker.chmod(0o755)
        with patch.dict(os.environ, PATH=f"{docker.parent}:{os.environ['PATH']}", DOCKER_HOST="unix:///fake"):
            self.keeper["remove_docker_leftovers"]()
        calls = (self.home / "calls").read_text().splitlines()
        removed = [call for call in calls if call.startswith("rmi")]
        self.assertEqual(removed, ["rmi cloudflare-dev/app:1 registry.cloudflare.com/team/app:1"])
        self.assertTrue(any(call.startswith("builder prune") and "--max-used-space" in call for call in calls))


if __name__ == "__main__":
    unittest.main()
