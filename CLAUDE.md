# Rules for agents in this repository

This project uses synapse: `synapse check` judges every branch and
`synapse merge` merges it with the signed approval of a person
(docs/rules.md of synapse).

## The gate belongs to the person

- Never merge, sign or approve. `synapse merge` is the person's step: it
  signs the merge commit with their key and roles.
- Never sign a commit. When an increment needs a
  `Test-first: exempt (<reason>)` commit, prepare the change and ask the
  person to make and sign that commit.
- Stop at each gate and ask the person to review. Name the roles the
  merge needs, as `synapse check` prints them.

## Branches and items

- Start an item with `synapse new`; it takes the next free id.
- Planning branches (`planning/<id>-…`) change documents only. Code goes
  on increment branches `synapse/<id>-inc-<n>` (rule `planning paths`).
- Write no code for an increment before the plan that lists it is
  merged, unless the person asks for a stack (rules `plan`,
  `plan-as-merged`).
- Mark each choice you make yourself in an intent, spec or plan as
  `(agent's choice, to confirm)`; the person answers it before the merge
  (rule `open-choices`).

## Test-first

- The first commit of an increment changes only the test paths of
  `synapse.toml` (`[tests] paths`), and the build fails at it. Keep those
  tests until the tip (rule `test-first`).
- Run the project's build at the test commit, which must fail, and at
  the tip, which must pass, before you hand the branch over.

## Commits

- Every commit says whether an AI helped:
  `Assisted-by: <harness>:<model>` (rule `assisted-by`).
- Trailers stand in the last paragraph of the message, with no blank
  line between them.
- Name an earlier increment you fix: `Fixes: <id> INC-<n>` (rule
  `fixes`).
- Never write `.synapse/runs/`; only synapse writes run records (rule
  `run record`).
- No secrets in commits; a fake one in a test carries
  `synapse:allow-secret` on its line (rule `secrets`).
- Point out every change to a file tools load outside the sandbox:
  `AGENTS.md`, `CLAUDE.md`, `.claude/**`, `.mcp.json`, editor, hook and
  package-manager configuration.

## Before handing over

- Run `synapse check` on the branch; it applies the rules of
  `synapse merge`.
- Hand over the branch, its tip, the result of `synapse check`, and what
  you did not verify.
- Run the build at the tip as your last command before the report, and
  quote its last lines in the report. Never report a build as passing
  from an earlier run (retro of ext-0004 INC-2, whose report claimed a
  passing build while ruff failed at the tip).

## This project

- The build with all checks is `checks.build` of `synapse.toml`:
  `uv run poe check`.
- Tests live under `tests/`, the test path of `synapse.toml`.
