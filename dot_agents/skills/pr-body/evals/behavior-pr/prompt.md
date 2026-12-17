---
name: behavior-pr
tags: [behavior, trigger]
max_turns: 8
allowed_tools: [Read, Glob, Grep, Skill]
---
I'm about to open a pull request in our CLI repo. Write the PR title and description for this diff. I ran `cargo test -p fetcher` and the new test `retries_then_succeeds` passed; it failed on main.

```diff
--- a/crates/fetcher/src/http.rs
+++ b/crates/fetcher/src/http.rs
@@ pub fn get_json(url: &str) -> Result<Value, FetchError> {
-    let resp = client().get(url).send()?;
-    Ok(resp.json()?)
+    let mut delay = Duration::from_millis(200);
+    for attempt in 1..=3 {
+        match client().get(url).send() {
+            Ok(resp) if resp.status().is_server_error() && attempt < 3 => {}
+            Ok(resp) => return Ok(resp.json()?),
+            Err(e) if e.is_timeout() && attempt < 3 => {}
+            Err(e) => return Err(e.into()),
+        }
+        sleep(delay);
+        delay *= 2;
+    }
+    unreachable!()
 }
--- a/crates/fetcher/tests/http.rs
+++ b/crates/fetcher/tests/http.rs
+#[test]
+fn retries_then_succeeds() {
+    let server = MockServer::start();
+    server.respond_in_order([503, 503, 200], json!({"ok": true}));
+    let body = get_json(&server.url("/index.json")).unwrap();
+    assert_eq!(body["ok"], true);
+    assert_eq!(server.hits(), 3);
+}
```

Context: users of `skill-studio update` saw "update failed" about once a day when the registry returned a 503 for a few seconds.
