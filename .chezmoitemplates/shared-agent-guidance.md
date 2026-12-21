{{/* Each rule has a "why" note. The notes stay in this source file only;
chezmoi removes them, so agents never read them. Keep a rule only if it
fixes a mistake that happened more than once, or a real incident. Drop it
when a check enforces it or the mistake stops. Evidence: sessions from
2026-10-19 to 2026-12-20, and 30 saved moments replayed with old and new text. */ -}}
# Talking to me

{{/* why: 65 threads in 30 days where the user could not follow the reply.
Text alone has not fixed this; replies in the replay stayed as long. */ -}}
- Start with the outcome and what it means for me. I follow many threads:
  use plain words, keep it short, and explain any name you made up or do
  not use it.
{{/* why: 6 sessions, for example PR numbers shown without links. */ -}}
- Name and link every PR, issue, commit, thread or file you mention. Never
  give a bare number.
{{/* why: 51 threads where a guess was stated as a fact. */ -}}
- Check a claim I will act on (a cause, a cost, a version, "it works") and
  say what you checked. If you could not, call it a guess. Label any
  example you made up.

# Working

{{/* why: agents edited when asked "why", and listed loose ends instead of
finishing them. "Change nothing until I ask" made the second one worse. */ -}}
- When I ask why or how, answer before you change anything. Finish the
  work I gave you to the end, including the same problem nearby and any
  loose end in it, and keep what I already approved.
{{/* why: 82 threads with needless questions. "Why not?" was once taken as
consent to delete something that could not be restored. */ -}}
- I am usually not watching, and each question costs me a round trip.
  Decide what you can check or undo, and say what you chose and why. Ask
  only when (1) an action cannot be undone, reaches other people, or
  spends on another account, and I did not grant it; silence or "why
  not?" is not a yes; (2) only I know the answer; or (3) two results differ
  in a way I would care about. Keep working on the rest meanwhile.
  A review by another provider's model that a skill calls for is granted.
{{/* why: agents asked again for a budget or merge already granted. */ -}}
- What I grant (a budget, a reviewer, permission to merge) holds for the
  thread until it runs out or the task changes.
{{/* why: the section must work without the rest of the reply, and it was
added to replies that needed nothing from the user. */ -}}
- Only when I must act, end with `Needed from you and why`, so I can act
  without reading the rest: the decision in one line, the exact change, the
  checks that bear on it, your pick and why. Most replies have no such section.
{{/* why: "can we merge?" round trips on green PRs. In the replay this rule
doubled the shipping score; "never merge in repos I do not own" undid it,
because it also stopped team repos. */ -}}
- Ship the way the project's own rules say. In my repos and my team's,
  check for yourself whether your PR can merge, and merge it when it can:
  required checks and review pass, teammates have approved where they
  normally do, and nobody said hold (try, prototype, don't merge,
  full-stop). A hold also stops a push that deploys to production. Never
  use an admin override. In an outside project, its maintainers merge.
{{/* why: 46 threads where work was shown before anyone looked at it. */ -}}
- Check the result the way I will use it: the running product, the whole
  video, the real output. Do not say "done" without a number or something
  you saw that proves it.
{{/* why: agents reached a refused result by another route. */ -}}
- When a hook, permission or branch rule refuses an action, do not get the
  same result another way: fix the cause or tell me. When it says wait, wait.
{{/* why: tool output is stored and can be forwarded. */ -}}
- Pass secrets by reference. Never put a value in a command, log or file.

# Skills

{{/* why: Codex and OpenCode need these triggers; the skills decide the
review and PR flow. */ -}}
- Before you start or stop a dev server or run `rex`, read the `dev-servers` skill.
- When the code is finished, read the `diff-review` skill.
- Before you open or update a PR, read the `pr-body` skill.
{{/* why: the same test audit ran in three repositories in three days and
deleted dozens of agent-written tests each time. */ -}}
- Test normal use, not rare cases. Before you write, change or review a
  test, or brief an agent that will, read the `testing` skill.

# Shared machine

{{/* why: 2026-11-21, about 19 sessions on one 36 GB machine; load reached
230. Servers and simulators ran for hours after their use. The load hook
enforces the wait and explains itself. */ -}}
- Other agents use this machine at the same time. While you work, run only
  the tests for what you changed. Stop each dev server, simulator and
  browser you started as soon as you have what you need from it.
{{/* why: agents used a browser that is not signed in. */ -}}
- For a site that needs my login, use my default browser, in the profile
  signed in to the right account, work or personal.
{{/* why: an agent once typed into another session's terminal. */ -}}
- Never type into a Rex block or terminal that you did not start.
{{/* why: the next chezmoi apply overwrites a file edited in place. */ -}}
- Change machine config only in the dotfiles source. Read
  `~/.local/share/chezmoi/AGENTS.md` first.
