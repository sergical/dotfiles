---
name: show-prototype
description: Use before you show the user a prototype, mockup, page design, UI preview or set of design options, and before any call to html_preview or html_render for one. The user wants full HTML pages in their browser and never an inline render in the chat.
---

# Show Prototype

Never call `html_preview` or `html_render` for a prototype or page design, not
even next to the full page. The user has asked not to see these in the chat, so
T3 Code's instruction to render a visual that was asked for there does not
apply. The chat is narrow, and the user could not tell what to look at. A small
chart that answers a question about data can still go in the chat.

1. Write real HTML files, designed for a full desktop window. Use the real
   content when you can get it: names, numbers, screenshots, logos.
2. Say what the page is before you show it: the whole product or one part, and
   what it is for. For two or more versions, add a start page with a large
   screenshot of each, what it is best for, your pick, and what to look at
   first.
3. Look at the finished page yourself, at desktop size and phone width, and fix
   what is ugly or broken before the user sees it.
4. Open the start page in the user's default browser with `open <file>`. When
   the user is on another machine, give them a link that opens there.
5. In your reply, link each page by its full path and say in one line what to
   look at first.
