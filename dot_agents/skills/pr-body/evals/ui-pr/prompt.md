---
name: ui-pr
tags: [ui, trigger]
max_turns: 8
allowed_tools: [Read, Glob, Grep, Skill]
---
Write the pull request title and description for this change to our desktop app. I haven't taken screenshots yet.

```diff
--- a/apps/desktop/src/components/ui/Switch.tsx
+++ b/apps/desktop/src/components/ui/Switch.tsx
@@
-  const track = checked ? "bg-accent" : "bg-surface-2";
+  const track = checked ? "bg-accent" : "bg-surface-3 ring-1 ring-inset ring-border-strong";
```

Why: in light mode an "off" switch was nearly invisible against the card background (contrast about 1.1:1). A user turned one on by accident because they could not tell where it was.
