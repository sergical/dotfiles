# pr-body evals

Cases in the `claude plugin eval` format. `claude plugin eval` does not detect a
bare skill folder, so wrap the rendered skill in a throwaway plugin first:

```sh
w=$(mktemp -d); mkdir -p "$w/.claude-plugin" "$w/skills"
echo '{"name":"pr-body-eval","version":"0.0.0"}' > "$w/.claude-plugin/plugin.json"
cp -RL ~/.agents/skills/pr-body "$w/skills/" && mv "$w/skills/pr-body/evals" "$w/evals"
cd "$w" && claude plugin eval . --trust-plugin --model claude-opus-5-5 \
  --judge-model claude-sonnet-5-5 --runs 2 --max-cost-usd 5 --threshold 0 --no-publish
```

Each case runs with and without the skill. Compare the per-grader pass counts
of the two arms; `skill-fired` and `no-pr-body` show whether the skill loaded.
