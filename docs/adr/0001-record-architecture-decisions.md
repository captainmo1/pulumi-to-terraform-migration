# ADR-0001: Record architecture decisions

- Status: accepted
- Date: 2026-12-02

## Context and problem statement

This repository migrates a live AWS system from Pulumi to Terraform. Most of the interesting work is in the decisions
(wave order, release method, state ownership, rollback), not in the code. Those decisions need to be reviewable,
defensible, and still understandable after the fact, by someone who was not there.

## Decision drivers

- Reviewers should be able to find *why* something was done without reading commit history.
- Deviations from the plan in `docs/PLAN.md` must be explicit, not silent.
- Lightweight: writing a record must take minutes, not hours.

## Considered options

1. **MADR** (Markdown Architectural Decision Records) in `docs/adr/`.
2. Nygard-style ADRs (Context / Decision / Consequences only).
3. Decisions documented only in PR descriptions.

## Decision outcome

Chosen option: **MADR**, because it adds the two sections that matter most for an interview-grade record
(considered options and decision drivers) while staying a single short Markdown file next to the code.

Conventions:

- File name `docs/adr/NNNN-kebab-case-title.md`, numbered sequentially.
- Sections: status, date, context and problem statement, decision drivers, considered options, decision outcome,
  consequences. Optional sections are dropped rather than left empty.
- An accepted ADR is not rewritten. A changed decision gets a new ADR that supersedes the old one, and the old one's
  status becomes `superseded by ADR-NNNN`.
- Any deviation from `docs/PLAN.md` gets an ADR in the same commit as the deviation.

### Consequences

- Good: decisions live in the repo, are reviewed in PRs, and show up in `git log -- docs/adr`.
- Good: rejected alternatives are written down, which is exactly what an interviewer probes.
- Bad: one more file per decision. Acceptable at this scale; PR descriptions alone (option 3) would scatter the
  reasoning and are not versioned with the code.
