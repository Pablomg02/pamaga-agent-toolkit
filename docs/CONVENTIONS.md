# Conventions

How skills, commands and agents are written in this repository so the same
files work in opencode, Claude Code, Antigravity CLI and Grok CLI.

## Skills

- One folder per skill: `skills/<name>/SKILL.md`. `<name>` is lowercase
  hyphen-separated, up to 64 characters, and matches the folder name.
- Names are descriptive and must not collide with commands or agents built
  into the harnesses (Claude Code ships `/code-review`, `/review`, `/plan`,
  `/init`, `/simplify`...; opencode ships the `plan` and `build` agents).
  Prefer `verb-noun`: `make-plan`, `deep-review`.
- Frontmatter keeps the portable minimum: `name` and `description`. The
  description covers both what the skill does and when to use it, front-loading
  the words the user is likely to type.
- A skill that only other skills load (such as `plans-convention`) adds
  `user-invocable: false`. Claude Code then hides it from the `/` menu, the
  validator requires that it has no opencode wrapper, and opencode ignores
  the field.
- Body: plain Markdown, model-agnostic and tool-agnostic ("run the tests", not
  "use the Bash tool"), so it works with any model or harness.
- Skills are model-invocable: the agent loads them on its own when the
  description matches. There is no manual gating.
- Keep `SKILL.md` under 500 lines. Detail that is only needed at one step
  (subagent briefs, checklists, long examples) goes in `references/` and is
  linked from the step that needs it.
- Bundled files live inside the skill folder in `references/`, `scripts/`,
  `templates/` or `assets/`, and are referenced from `SKILL.md` relative to
  it, in backticks (`references/guide.md`). The validator checks that every
  referenced file exists and warns about bundled files nobody references.
- Write skills, and every artifact they produce (plans, tickets, pages), in
  English. Reports shown in chat follow the user's language. The exception is
  `run-research`, whose pages are in the user's language: the user has to read
  and defend them every week.
- Explain why a rule exists instead of only stating it: a model that knows
  the reason handles the cases the rule did not foresee.

## Skills that depend on other skills

Say it in the first lines of the body: "Load the `plans-convention` skill
first". When the skill uses files of the other one, refer to that folder as
`<plans-convention>` (for example
`python3 <plans-convention>/scripts/plans.py`) and say so once. The
validator checks that those files exist too.

## Subagents inside skills

Skills that orchestrate subagents keep each subagent's prompt as a brief in
their own `references/` folder, and launch it on the harness's
general-purpose agent (`general-purpose` in Claude Code, `general` in
opencode). The skill is then self-contained: installing it is enough.

A brief:

- stands alone: the subagent knows nothing but the brief, so it never says
  "as discussed";
- states objective, scope (paths it may touch), what is out of scope, and how
  success is checked;
- ends with an exact report format, so the coordinator can act on the
  answer without interpreting prose;
- uses `{{placeholders}}` for what the coordinator fills in.

Every orchestrating skill also says what to do when the harness has no
subagents: play the roles one at a time, keeping verification as a separate
pass.

## Bundled scripts

- Python 3.9+, standard library only, invoked as `python3 <path>`, so they
  run on Linux, macOS and Windows without installing anything.
- Deterministic work (ids, moving folders, hashes, validation) belongs in a
  script, not in instructions: the model calls it instead of re-deriving it.
- Every script has tests in `tests/`.
- `scripts/installer/` is the toolkit's own installer: a package with a pure
  engine (`catalog.py`, `versions.py`, `harnesses.py`, `state.py`,
  `actions.py`), a non-interactive CLI (`cli.py`) and a terminal UI
  (`tui/`). `scripts/install.py` is the entry point and `scripts/install.sh`
  is a thin shim that keeps the legacy arguments. Its tests are
  `tests/test_installer_*.py`; they use temporary directories and a fake
  `HOME` and never touch the network.

## Invoking a skill

- **Claude Code**: the skill itself is registered as `/name`. Nothing else is
  needed.
- **Antigravity CLI**: the same: skills are model-invoked and the CLI turns
  every one into `/<name>` on its own, so it gets no wrappers either.
- **opencode**: skills are model-invoked only, so every user-invocable skill
  gets a thin wrapper at `commands/<name>.md` so the user can also run
  `/name`.
- **Grok CLI**: the skill itself is already `/<name>`. It gets no wrapper: a
  file in `commands/` would become a second skill with the same name.

Wrapper template:

```markdown
---
description: <same as the skill>
---

Load and follow the `<name>` skill. $ARGUMENTS
```

Do not write wrappers by hand: `python3 scripts/validate.py --fix` creates
or refreshes them from each skill's description, and the validator fails if
one is missing or out of date.

`commands/` is opencode-only: the installer puts it into opencode and not
into Claude Code, Antigravity CLI or Grok CLI, where wrappers would collide
with the skill's own `/name`.

## Agents

There are none yet: skills keep their subagent prompts as briefs (see above).
If a standalone agent is ever added (opencode, Claude Code and Grok CLI use
the same `agents/<name>.md` format; Antigravity CLI wants
`agents/<name>/agent.md`, so the installer skips agents there):

- One file per agent: `agents/<name>.md`; the body is the agent's prompt.
- Frontmatter keeps the common minimum: `name` and `description`. Claude Code
  requires `name` or it skips the file; opencode accepts it.
- Avoid harness-specific fields in shared files: Claude's `tools` and
  `permissionMode` are unknown to opencode, which silently routes unknown
  fields into provider `options`. When they are needed, use per-harness
  variants.
- `mode: subagent` is opencode-only and ignored by Claude Code; it is safe to
  include.

## Evals

Every skill has `evals/<name>.json` with behaviour cases and trigger cases;
see [evals/README.md](../evals/README.md). Add a case whenever a skill
misbehaves in real use, before fixing it.

## Checks

Run before every commit (CI runs the same on Linux and macOS):

```bash
python3 scripts/validate.py              # --fix to regenerate wrappers
python3 -m unittest discover -s tests
shellcheck scripts/install.sh
```
