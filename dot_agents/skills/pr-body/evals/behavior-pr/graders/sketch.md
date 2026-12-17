---
type: llm
weight: 1
---
Judge only the PR title and description the agent produced (ignore any notes it adds for the user after the description). Pass if the description has a Before → After section that sketches the request flow before and after as pseudo-code, a call tree or a diagram. A sketch inside a ```diff block counts. A pasted copy of the real code diff does not.
