# Profiles

Initialization stores profile choices in the machine-local Chezmoi config.

| Profile | Contents |
| --- | --- |
| Base | Zsh, Git, GitHub CLI behavior, Homebrew intent |
| AI | Shared instructions, Antigravity/Claude/Codex/Cursor/OpenCode2/Pi routing, repository-owned skills, and public dotagents declarations |
| Editor | Cursor preferences, cmux shortcuts, cspell dictionary |
| AWS | Locally rendered SSO profiles from prompted account metadata |
| Personal | Pi models for personal subscriptions, Bedrock and Workers AI; the Codex Claude plugin; a shorter Claude tool and skill list (no Vercel connector or plugin, claude.ai skills by name only). Off by default, so a machine without the flag keeps the default Pi models, has that plugin off, and on macOS gets the hourly `t3-fork-sync` LaunchAgent. |
| All Macs | Zsh routes `cargo` through the mbx build cache when its shim is installed. Install mbx separately. Its cache has one limit, 20 GiB on personal Macs and 40 GiB elsewhere, set in its `config.toml`. Every six hours, `storage-keeper` cleans up finished agent work, unused simulator systems and old deploy images. It also checks package caches weekly and logs free space. On personal Macs with low space it removes the Time Machine snapshots on the Mac that are older than its last finished backup, if that is from the last 3 days. A file that was made and deleted between two backups is then gone. Every 15 minutes, `fseventsd-watch` logs the memory and context switches of the macOS file-change service. It sends a notification at 80 million context switches, before the service is likely to leak, and at 2 GB of memory, and again each time either doubles. |

Storage Keeper removes a T3 worktree only when its last commit is in a merged
pull request, nothing in it is uncommitted, new or ignored except build output,
nothing was written for five days, no process uses it and no open thread owns
it. The branch stays, so `git worktree add` brings the folder back.

In Docker, Storage Keeper removes nameless images after a day, Wrangler's
`cloudflare-dev/` images a day after their last build, and deploy images after
two weeks. It trims build steps to about 5 GB, least recently used first.
Other images built here that still have a name stay, and so do containers and
volumes.

Storage Keeper waits a day before cleaning up Xcode builds, indexes and downloaded
package artifacts for removed agent workspaces. It leaves source checkouts alone.
If mbx is installed, Storage Keeper also checks its incremental Rust cache every
six hours. When a cache record is at least a day old and the entire T3 worktree
is gone, it asks mbx to clean that workspace. A missing subproject in an existing
worktree does not qualify. mbx manages its shared cache and protects active builds.

In the shutdown simulator named `Readily tests`, it compares temporary audio
and downloaded files by content after 12 hours on personal Macs and a day
elsewhere. It keeps one MP3 per recording and leaves other simulators alone.

On personal Macs, Storage Keeper removes finished Readily verification build
products after a day. After seven days it retires recordings, logs and results of
successful tests in finished and archived workspaces, keeping the latest success
per test in each workspace. Failed and incomplete runs stay.

The personal profile also measures disk use by category every six hours.
It logs growth of at least 500 MB and sends a notification below 80 GB free or
when a category has grown by at least 5 GB since its last successful reading
with less than 160 GB free. Each alert appears at most once a day. These
alerts delete nothing themselves; only the Time Machine snapshot cleanup above
depends on free space.

Initialization also asks for `executor_url`, the hosted Executor MCP address.
When set, it configures Executor for Antigravity, OpenCode and Pi, and pins the
`executor` command to that server through `EXECUTOR_HOST` in `~/.zshenv`. The
private address stays in the machine-local config and out of this repository.

OpenCode also gets local stdio entries for the DaVinci Resolve MCP and the
Blender Lab MCP bridge, each only where that app is installed. They run on the
same machine as the app, so they do not go through the hosted Executor.

The macOS-only Brewfile, Cursor paths, and cmux configuration are ignored on
other operating systems.
