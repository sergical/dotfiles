---
name: screen-check
description: Use before you show the user or merge a screen, window, page or drawing of one that you built or changed, in any framework, and when they say the UX is bad. A fresh agent looks at pictures of it with real data and has to say what each word, number and button is for; what has no answer goes.
---

# Screen Check

Reviews of code, tests and "review the UX" all pass a screen that is full of
needless words: they look for what is broken or missing. On 2027-01-02 the
user found "Skill" on every row of a list of skills, in an app named Skill
Studio, after about 140 pictures of that app had been looked at. Two agents
asked to "review the UX" did not see it. Two agents asked what each word is
for both did.

## While you build

Write down the one question that the person comes to this screen with. Put on
the screen what answers it and what they do next. That the data has a field,
a type or a count is no reason to show it.

## The check

1. Take pictures of each changed screen, its search, its menus and its
   sheets, filled as a heavy user would fill them: hundreds of rows, long
   names, waiting updates. Real data or made-up data in the real program.
   An almost empty screen hides repetition.
2. Give the pictures to a fresh agent that did not build the screen, with the
   brief below. Do not tell it what you changed or what you suspect.
3. Remove what failed, and every other case of the same fault, also on screens
   you did not change. To keep an element, name the decision it serves.
   "It is useful information" is not one. Look for what the removal takes
   away: a way out of a filter, a name that tells two rows apart, a word that
   search finds.
4. Take the pictures again and look at them yourself. After a large change,
   run the check once more, then stop.
5. Show the user a before and an after picture, and name what you kept though
   it failed.

## The brief

> Judge these pictures of [app], which [what it is for, one sentence]. Read
> only the pictures: no code, no documents, no other agents.
>
> For each picture, first write down in one line what the person came to this
> screen to do. Then go over every element from the top left to the bottom
> right: each title, subtitle, label, number, icon, badge, column and button.
> For each, answer: if it were gone, what could the person no longer know or
> do here? An element that says what the person already knows, what is on the
> screen a second time, or the same thing on every row, has no answer.
>
> Then answer for the whole screen: is what they came for the first thing
> they see, and which words would they have to ask about?
>
> Reply with one line for each picture: what the person came for, and the
> elements that passed with what each is for, identical rows as one. Then what
> failed, worst first, at most 30: the screen, the element as it is written
> there, and why, in one sentence each.

## What stays

- Names and states for a screen reader, when sight gets them from an icon or
  a position. Remove the visible word, keep the spoken one.
- The exception. Say "Not finished" on the one row that is not, and nothing
  on the rest.
- The user's own text, such as a file that is shown, even when it repeats the
  title.

This check says nothing about spacing, color, motion or keyboard use.
`emil-ui-review` does, and it runs as well.
