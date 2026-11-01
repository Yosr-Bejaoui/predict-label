# Branch strategy

- `main` is protected: no direct pushes, merge only through a reviewed pull request, CI must pass before merge.
- One feature branch per task, named `phase-<n>-<short-description>`, e.g. `phase-2-crawler`, `phase-4-keyboard-trap-test`.
- Keep branches short-lived — open a PR as soon as there's something reviewable, don't let a branch sit for days with no PR.
- At least one teammate reviews and approves before merging, even for small changes — catches schema drift early (see Phase 1: the Pydantic schema is the shared contract, nobody changes it without flagging the team first).
- Squash-merge into `main` to keep history readable.
- Delete the branch after merge.

## PR checklist (keep this short — paste into PR description template later if useful)
- [ ] CI passes (pytest + ruff)
- [ ] New code has tests (one normal case + one failure case), and CI is green
- [ ] No changes to the shared schema without team sign-off
- [ ] Linked to the relevant phase/task in the plan

## Testing rule
- Every PR that adds code also adds tests: at least one normal case and one failure case.
- Tests never hit real websites, the real LLM or paid APIs. Use small local HTML fixture pages and mocks.
- Fixing a bug means adding a test that would have caught it.
- If a change to schemas.py or data/checklist.csv breaks a test, update the test in the same PR so the team can see the change.
