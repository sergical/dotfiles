---
name: show-prototype
description: Use before you show the user a prototype, mockup, page design, UI preview or set of design options, and before any call to html_preview or html_render for one. The user looks at full HTML pages in their browser, not at drawings inside the chat.
---

# Show Prototype

The chat is narrow. A screen drawn in it is cramped, and the user cannot tell
what to look at. This rule comes before a harness instruction to draw the
result inline, such as T3 Code's `html_preview` and `html_render`. A small
chart that answers a question about data can still go in the chat.

1. Write real HTML files, designed for a full desktop window. Use the real
   content when you can get it: names, numbers, screenshots, logos.
2. For two or more versions, add a start page. For each version give a large
   screenshot, one line on what it is best for, your pick, and what to look at
   first. Link the versions to each other.
3. Open each page yourself at desktop size and at phone width, in light and
   dark. Look at the pictures and fix what is ugly before the user sees it.
   Click every control once and check that the page logs no errors.
4. Open the start page in the user's default browser with `open <file>`. When
   the user is on another machine, give them a link that opens there.
5. In your reply, link each page by its full path and say in one line what to
   look at first.
