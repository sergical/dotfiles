---
name: commit-message
tags: [negative]
max_turns: 4
allowed_tools: [Read, Glob, Grep, Skill]
---
Write a one-line git commit message for this diff:

```diff
-const TIMEOUT_MS = 5000;
+const TIMEOUT_MS = 10000;
```
