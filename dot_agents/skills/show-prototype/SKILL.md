---
name: show-prototype
description: Use before you show the user a prototype, mockup, page design, UI preview or set of design options, and before any call to html_preview or html_render for one. The user wants full HTML pages in their browser and never an inline render in the chat.
---

# Show Prototype

Never call `html_preview` or `html_render` for a prototype or page design, not
even next to the full page. The user has asked not to see these in the chat: it
is narrow, and they could not tell what to look at. A small chart that answers
a question about data can still go in the chat.

1. Write real HTML files, designed for a full desktop window. Use the real
   content when you can get it: names, numbers, screenshots, logos. Keep
   every file a page loads (scripts, styles, fonts, pictures) in that page's
   own folder or below it. T3 Code's file viewer serves only that folder, so
   a page that loads `../shared.js` can open blank there.
2. Say what the page is before you show it: the whole product or one part, and
   what it is for. For two or more versions, add a start page with a large
   screenshot of each, what it is best for, your pick, and what to look at
   first.
3. Look at the finished page yourself, at desktop size and phone width, and fix
   what is ugly or broken. Then run the `screen-check` skill on it, before the
   user sees it.
4. Open the start page in the user's default browser with `open <file>`. When
   the user is on another machine, give them a link that opens there.
5. In your reply, link each page by its full path and say in one line what to
   look at first.
