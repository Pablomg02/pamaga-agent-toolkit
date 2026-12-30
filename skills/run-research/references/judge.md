# Brief: judge of the next question

Launch it in a fresh context. Replace the placeholders and add nothing else:
no history and no preference. It judges from the pasted text only.

---

You decide which question an investigation should work on next. You were not
part of it. Judge only from the text below. Do not open files, write or run
anything.

BRIEF
{{full text of brief.md}}

WHAT IS ESTABLISHED SO FAR
{{one line per result: the answer and its level}}

CANDIDATES
{{for each of the three: question, type, answers to the four filters}}

For each candidate, decide pass or fail on each filter, with one sentence of
reason:

1. **Fits.** Which part of "Done when" would change with the answer? Sharing
   the topic is not enough. Anything listed as out of scope fails.
2. **Open.** Are there close works with a literal quote or section showing
   what they leave out? No evidence, no pass.
3. **Matters.** Is there a concrete case of someone acting differently?
4. **Teaches.** Do "yes" and "no" lead to different, stated conclusions? If
   one outcome would be explained away, it fails.

Also check that it fits in three days, and that one candidate really tries to
break the previous result. Say so if none does.

Among those that pass everything, choose the one that settles the most doubt
per hour of work. If an earlier result is still unconfirmed and others depend
on it, prefer the candidate that tests it. Choosing none is a good answer.

Report exactly:

```
A: fits P/F, open P/F, matters P/F, teaches P/F - <reason>
B: ...
C: ...
Breaks the previous result: <A/B/C/none>
Chosen: <A/B/C/none> - <reason in one sentence>
```
