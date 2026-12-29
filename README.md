# dutch-course

Dutch from A2 to B2 for someone who learns with an AI tutor: a ranked grammar curriculum, themes with their word sets, and
interactive study pages. It was made for one learner's preparation for the Dutch state exam (Staatsexamen NT2,
programma II) and cleaned up for publication. The learner's own errors, answers and lesson notes are not here.

| Path | What |
| --- | --- |
| [`grammar.md`](grammar.md) | 39 grammar rules in lesson order: the rule in one line, a contrast pair, why it goes wrong. |
| [`themes.md`](themes.md) | Six everyday themes (housing, work, money, health, neighbourhood, public issues) with a problem to solve, words, phrases and expressions; plus a starter list of fixed expressions. |
| `pages/` | Three study pages with prepared hints: *wonen*, *technologie*, *werk* (relative pronouns: *die, dat, waar, wie, wat*). |
| `viewer/serve_page.py`, `assets/` | Local page server and the Submit and Hint client. Python 3.10+, nothing to install. |
| `tools/lesson_doc_tab.py` | Builds Google Docs API requests for a conversation-first preparation tab in a document you share with a teacher, and lists what the teacher added afterwards. |

## Use a study page

```
python viewer/serve_page.py serve pages/werk-wie-regelt-wat.html --port 8765
```

Hints work on their own. **Submit to tutor** needs somebody on the other side: a coding agent that runs the
[learn skill](https://github.com/pvpanov/learn-skill) reads the answers and writes a verdict under each box. The pages
contain no answer key.

## How a session is put together

- **One main activity, drawn by lot** from listening, reading, a grammar lesson, functional writing, an old problem in a
  new case, and an exam-form item. The longer ago one was done, the likelier it comes up. Without the draw, grammar
  drills crowd out everything else.
- **Reviews take at most 9 of 30 minutes.** Single words belong in a flashcard app.
- **Self-repair first:** one hint, one error at a time, and the correction only when the learner cannot find it.
- **A choice before a drill:** begin with a short message where the learner picks the structure, then drill the one or two
  forms that went wrong, then a new message.
- **Listening is real video at learner level**, answered after one hearing. The transcript comes after the answer.

## Limits

Written with language models and used by one learner. No teacher has reviewed it: see "What has been checked" in
`grammar.md`. The numbers in the session rules are working choices, not research findings.

## Licence

MIT.
