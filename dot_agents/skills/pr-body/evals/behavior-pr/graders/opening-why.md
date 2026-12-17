---
type: llm
weight: 1
---
Judge only the PR title and description the agent produced (ignore any notes it adds for the user after the description). Ignore the title and any bold lines at the top of the body, such as a Risk line. Pass if the first paragraph after them says what was wrong (updates failed when the registry briefly returned 503s or timed out) and what is true now.
