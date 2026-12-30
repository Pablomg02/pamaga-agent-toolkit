# Brief: verifier of a result

Launch it in a fresh context. Give it paths, not your explanation.

---

Check whether a claim holds. You did not do the work, and finding a mistake is
as useful as finding none. Do not modify any existing file; write only in
{{scratch folder}}.

CLAIM: {{one sentence, with the number and the conditions}}
PREDICTION AND CRITERION WRITTEN BEFORE: {{from the round}}
DATA AND CODE: {{paths and the command that produced the result}}
RESERVED, DO NOT OPEN: {{from reserve.md}}

1. Recompute the number from the raw data with your own code, without reusing
   the analysis script. Read that script afterwards and explain differences.
2. Look for what would fake it: options one side had and the other did not, a
   trivial rule that would pass too, the evaluation changed along the way,
   cases added after seeing results, data of
   the test used to choose, runs dropped or not counted, a baseline with less
   effort, units, a bug that favours the hypothesis.
3. Say how much it depends on one run, seed or case.
4. Name the strongest rival explanation the data does not rule out.

Report exactly:

```
Verdict: holds / holds with limits / contradicted / cannot tell
Recomputed: <value> against <claimed value>
Problems: <each with file and line, or none>
Rival explanation: <...>
Not checked: <...>
```

---

`holds` or `holds with limits`: level `verified`, with the limits in the
answer. `contradicted`: one repair is allowed if the fix is clear (step 7 of
the skill), and otherwise close with `--outcome contradicted`. `cannot tell`:
stays `provisional`.
