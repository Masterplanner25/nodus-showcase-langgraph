# Security Policy

## Supported versions

Only the current `master`. This is a demo with no releases.

## Before reporting: what is by design

- **With a real model, the input text goes to the provider you configure.** Its answers
  become one of three labels, or `positive` or `negative`.

The demo writing outside `output/` or `.nodus/`, or running anything from model output, is
a vulnerability: please report it.

## Reporting a vulnerability

Please **do not** open a public GitHub issue. Use
[private vulnerability reporting](https://github.com/Masterplanner25/nodus-showcase-langgraph/security/advisories/new).

Include a description, steps to reproduce, and the potential impact.

A vulnerability in [Nodus](https://github.com/Masterplanner25/Nodus) or
[nodus-llm](https://github.com/Masterplanner25/nodus-llm) belongs to that repository.
