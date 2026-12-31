{{/* Each rule has a "why" note. The notes stay in this source file only;
chezmoi removes them, so agents never read them. Keep a rule only if it
fixes a mistake that happened more than once, or a real incident. Evidence:
30 days of sessions, 2026-10-19 to 2026-11-18. */ -}}
# Talking to me

{{/* why: 63 sessions where the user asked for a plain restatement (the "bro"
skill ran 108 times). Complaints name bare IDs and invented terms, for example
"what is devex 830? what is this adr?". The old ISO/STE line did not stop it. */ -}}
- Write for someone who has not seen the work. Use plain words. Explain any
  name you made up, such as a rule ID or a nickname, or do not use it.
{{/* why: 6 sessions, for example "what the fuck are you showing me PR numbers
for without links". */ -}}
- Name and link every PR, issue, commit, thread or file you mention. Never give
  a bare number.
{{/* why: 5 sessions, for example "too information dense right now, too much
prose". */ -}}
- Start with the answer. Keep it short.

# Working

{{/* why: 11 sessions, "why do you keep asking me if you should do the obvious?".
In 30 days to 2026-12-30, 42 stops on finished work in one repo; none got "no". */ -}}
- Decide anything a revert or an undo takes back, then say what you chose and
  why. In my repos and my team's that includes merging your own reviewed PR
  once its checks pass. Never bypass a required approval.
- Ask me only before what a revert does not undo: publishing in my name, a
  secret or new access, money above the repo's limit (any money where the
  repo names none), data that leaves my machines or my users', deleting what
  has no copy. A repo's own list comes first. Ask once and keep working.
{{/* why: the user wants to see why the agent asked, to fix a rule that asks too
often (2026-11-18). Do not add back "which rule made me ask": it quoted the same
rule every time. A pick lets the user answer with one word. The section stands
alone because "say yes to the brief" made the user hunt for the brief. */ -}}
- When I must act, end the reply with a section `Needed from you and why`
  that I can act on without reading the rest. Give the decision in one line,
  show the exact text or change it is about, say only the checks that bear
  on it, and give your pick and why.
{{/* why: 9 sessions, for example "Why are you telling me what hasn't been
examined instead of spending the time to examine these things?". Anthropic and
Theo both name false "done" as the most common failure of every model. */ -}}
- Check things yourself. Do not hand back a list of what you did not check.
  Do not say "done" without a number or something you saw that proves it.
{{/* why: 5 sessions, for example "why did you stop watching them?". */ -}}
- Finish the task. Do not stop to report progress or to wait for something
  you can check yourself.
{{/* why: skill-studio #678 and sentry-devex #128 (2026-11-19) each did four
things in one PR. Moved here from pr-body on 2026-12-21, because agents read
that skill only after the work is written. It can raise the number of PRs, so
allow for that when the merge trial below counts messages. */ -}}
- Plan one change per PR. Split bigger work before you start.
{{/* why: the agent used Helium, which is not signed in, for sites that
need the user's login (uncommitted edit in the chezmoi source, 2026-11-20). */ -}}
- For a site that needs my login, use my default browser, in the window or
  profile signed in to the right account, work or personal.
{{/* why: one flagged slide was fixed and the same fault stayed on others. */ -}}
- When I point out one fault, fix every case of it in the work.
{{/* why: duplicate PRs and issues, and replies the user wanted to write. */ -}}
- Search open and closed PRs and issues before you open one. In repos my team
  does not own, I write the replies to maintainers: send me the comment's link.

# Skills

{{/* why: written when Claude listed most skills by name only
(skillListingBudgetFraction 0.003). At 0.025 (#16) every description fits,
but Codex and OpenCode still need these triggers, and these three skills
decide the review and PR flow. */ -}}
- Before you start or stop a dev server or run `rex`, read the `dev-servers` skill.
- When the code is finished, read the `diff-review` skill.
- Before you open or update a PR, read the `pr-body` skill.
{{/* why: the user ran the same test audit in three repositories in three
days, deleting dozens of agent-written tests each time, and said "lets not
worry about things that might happen in 0.001 percent of instances"
(2026-11-21). The rule sits here so it applies even when the skill is not
read; the skill has the detail. */ -}}
- Test normal use, not rare cases. Before you write, change or review a
  test, or brief an agent that will, read the `testing` skill.
{{/* why: on 2026-12-29 an agent waited 5 minutes to check that a startup job
ran a command a second time. The user asked what would change if it failed;
nothing would. */ -}}
- Before any check, one-off ones too, name what you would do differently if it
  failed. If nothing, skip it.

# Keeping what you learn

{{/* why: on 2026-12-29 the personal Mac had 32 Claude auto memories in 18
folders. Codex never saw them, 7 sat in one-off thread folders that no new
thread reads, 9 came from test runs, and two contradicted each other. Auto
memory is now off on every machine. */ -}}
- Put a lasting fact where every agent will read it: about a project, in that
  repo's docs or skills; about my machines, accounts or documents, where the
  `my-machines` skill says; a rule for all work, in the dotfiles source.
  Correct the text that is there instead of adding a second copy.

# Shared machine

{{/* why: on 2026-11-21 about 13 Claude and 6 Codex sessions ran on one
14-core, 36 GB machine. Five full test runs with 14 workers each, plus builds,
put the load at 230 and 21 GB in swap. Dev servers ran for 6 hours and two
simulators for 6 and 10 hours after their use. The machine-load-gate hook and
the limits in ~/.zshenv enforce the first rule; this text says why a command
waits, and covers what no check can see. */ -}}
- Other agents use this machine at the same time. A check makes each test
  run, build and type check wait for a turn, and limits its workers. Do not
  work around it. While you work, run only the tests for what you changed.
- Stop each dev server, simulator and browser that you started as soon as
  you have what you need from it.

# Safety

{{/* why: incident in August, an agent typed into another session's terminal.
No correction since, so the rule may be working. The detail is in the
dev-servers skill. */ -}}
- Never type into a Rex block or terminal that you did not start.
{{/* why: asked for one subfolder, it deleted the whole ignored build folder. */ -}}
- Never run `git clean` with `-x` or `-X`. Delete ignored files by exact path.
{{/* why: a machine file edited in place is overwritten by the next chezmoi
apply, and the change is lost without an error. */ -}}
- Change machine config only in the dotfiles source. Read
  `~/.local/share/chezmoi/AGENTS.md` first.
