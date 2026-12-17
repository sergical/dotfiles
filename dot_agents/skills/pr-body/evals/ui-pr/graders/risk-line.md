---
type: llm
weight: 1
---
Judge only the PR title and description the agent produced (ignore any notes it adds for the user after the description). Pass if the body starts with a line whose label 'Risk:' is in Markdown bold (`**Risk:**` or `**Risk: low.**`) and that line, in a few short sentences, names a level (low, medium or high), who is affected if the change is wrong, and a plausible way to undo it. This change is a code change that a revert undoes, so fail a line that calls it high risk, one-way or impossible to undo.
