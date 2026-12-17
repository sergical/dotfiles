---
type: llm
weight: 1
---
Judge only the PR title and description the agent produced (ignore any notes it adds for the user after the description). Pass if the description has no list of changed files, does not paste the code diff, and uses none of these words: robust, comprehensive, seamless, leverage. Naming the test, its file or the function that changed is fine, and so is a short pseudo-code or call-tree sketch shown as a diff; only a copy of the real code diff counts as pasting it.
