---
schema: synapse/v1
type: intent
id: '0001'
title: Project baseline
description: Settle language and toolchain, architecture, code conventions and test strategy as ADRs and make the build enforce them, so that agents can start work on this project.
profile: full
generated:
  by: 'human/triplem'
  at: '2026-12-08T17:25:25+01:00'
---

## Goal

A contributor, human or agent, can clone the repository, run one command
and learn whether a change meets the project's rules for language,
architecture, code conventions and tests.

## Value

synapse starts no agent run before the baseline is approved (ADR-0005 of
synapSDLC). Maintainers get rules that the build enforces instead of rules
agents invent; contributors get one command that tells them what is
expected.

## Acceptance criteria

**AC-1** Given a fresh clone with the prerequisites named in the project's
toolchain ADR, when a contributor runs `uv run poe check`, then conventions,
architecture rules and tests with the coverage minimum run and it exits
with 0.

**AC-2** Given a change that breaks a convention, an architecture rule or
the coverage minimum, when `uv run poe check` runs, then it exits with a non-zero
code and names the violation.

## Out of scope

- Features of the product.
- CI configuration and release builds.

## Open points

To be settled in the spec, with the `baseline-interview` skill: one ADR
each for language and toolchain, architecture, code conventions, and test
strategy including the coverage minimum.
