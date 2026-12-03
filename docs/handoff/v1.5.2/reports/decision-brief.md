# Six decisions after the plate experiment

**Prepared December 2, 2026.** Plain-English issues, options, trade-offs and a recommendation for each. Nothing here is authorized; each item needs a decision from the project owner.

---

## Issue 1 — The bore size can be silently wrong in TinkerQuarry

**The problem.** When a design carries the hole size as a typed feature instead of a named dimension, TinkerQuarry's plate template ignores it and builds the 8 mm default. One phrasing is worse than a default: "a 50 mm diameter plate with a 5 mm bore" builds a **49 mm bore** and logs "Used your stated hole diameter of 50 mm." The printability gate never measures the bore, so both cases pass as valid.

**Option A — Fix it properly.** Bind typed features, narrow the phrase matcher so "diameter" cannot claim a plate's bore, add a bore-versus-envelope check, and add tests that pin both the correct and the wrong behaviour.

- Pro: fixes the root cause and the 49 mm corruption; tests stop it coming back.
- Con: touches a resolver shared by every template family, so it needs a careful diff and a wide test run.

**Option B — Guard only.** Detect the mismatch and refuse with a clarification instead of building the wrong part. Leave the binding logic alone.

- Pro: small, low-risk, stops bad parts reaching the user immediately.
- Con: the common typed-feature case stays broken; and the 49 mm corruption still needs the matcher narrowed anyway, so it does not really avoid touching the binder.

**Option C — Document it.** Leave behaviour, add a UI warning.

- Pro: cheapest of all.
- Con: does not stop wrong geometry. A warning on a 49 mm bore is not a fix.

**Option D — Defer.** Do nothing now.

- Pro: no cost today.
- Con: a shipping defect that produces physically wrong parts keeps shipping.

**Recommendation: A, sequenced with B first.** Land the envelope-and-body-count guard as cheap insurance, then do the resolver fix with tests. Reason: the failure is silent and produces a part the user would print, and the code path is shared, so the fix has to be tested rather than rushed. This is independent of SolidCraft and should not wait on the backend decision.

---

## Issue 2 — Whether to run the 15-case benchmark

**The problem.** One plate passes. The adoption decision needs breadth: primitives, brackets, enclosures, precision fits, threads, a curved or lofted part, an assembly, three repetitions each, plus native edit and failure behaviour. The plan estimates 4–8 engineer-days.

**Option A — Run the full benchmark now.**

- Pro: produces exactly the evidence a backend decision needs.
- Con: expensive, and if something structural fails early, much of it is wasted.

**Option B — Run a short breadth pass first, five or six cases.**

- Pro: finds structural blockers in a fraction of the time and tells you whether the full run is worth it.
- Con: is not the evidence the gate asks for, so a second pass is still required.

**Option C — Stop at the plate.** Record SolidCraft as promising but unproven and revisit later.

- Pro: no further cost.
- Con: leaves the portfolio with one data point and nothing to plan against.

**Option D — Drop SolidCraft.**

- Pro: saves the whole effort.
- Con: the plate passed cleanly; discarding on one case without checking breadth is premature and not evidence-based.

**Recommendation: B, then A if nothing structural fails.** Reason: the plate showed that "exit 0, no warnings" is worth very little, because SolidCraft silently split the part for an oversized bore. The risk is not marginal quality, it is whole categories being unusable. A short pass finds that cheaply. Commit to the full benchmark only when the short pass looks sound.

---

## Issue 3 — The untested desktop edit

**The problem.** Everything proven so far is headless. The plan wants a person to open the saved plate in the SolidCraft window, change the bore, regenerate, and export. That is the question Phase 0 called decisive, and it is still open. It needs your approval because it means a visible window on your desktop.

**Option A — Supervised GUI session, one hour.**

- Pro: closes the last open question from the plan's Phase 1, cheaply.
- Con: needs your desktop for a short while, and proves only this machine and this build.

**Option B — Stay headless, treat GUI as a product question later.**

- Pro: no interruption; the technical result already stands.
- Con: leaves the plan's own decisive question unanswered.

**Option C — Automate the GUI without supervision.**

- Pro: no interruption.
- Con: driving an interactive authenticated app on your desktop is exactly what needs your approval, and the risks land in your session, not mine.

**Recommendation: A, when you are at the machine, and not as a gate.** Reason: it is the cheapest remaining evidence and it answers the question the handoff flagged. It does not change the headless result; it tells you whether the product story holds.

---

## Issue 4 — Two licence-control gaps

**The problem.** Two separate defects exist today, neither caused by SolidCraft.

1. `license_scan.py` inspects only the Python lock and engine imports. It never looks inside `tools/` binaries or npm packages, so an external engine binary added there passes silently.
2. `build_installer.py` stages `LICENSE` but not `THIRD_PARTY_LICENSES.md`, and no engine endpoint serves the notices, so the shipped installer carries the GPL text with no third-party notices at all.

**Option A — Fix both, as their own small change with a release.**

- Pro: removes a real compliance exposure and makes any future engine addition safe by default.
- Con: repository work you have not authorized, and users only see it after a release.

**Option B — Fix only the installer notices.**

- Pro: smallest change with the clearest user-facing effect.
- Con: leaves the scanner blind, so the next engine added still passes silently.

**Option C — Defer until an engine is actually added.**

- Pro: no work now.
- Con: the notice gap already ships, and the failure mode if an engine arrives first is silent.

**Recommendation: A.** Reason: item 2 is live in what users download, and item 1 is the control that would have caught it. They are the same class of defect and cheap to fix together. Note this one needs a repository change, which is a separate yes from anything SolidCraft.

---

## Issue 5 — v0.53.0 and the native format change

**The problem.** v0.53.0 shipped November 30, one day after our pin. It moves design format 75 to 76 and drawing format 12 to 13, changes save validation, and changes geometry behaviour. All evidence is pinned to 0.52.0. Documents saved by one version may not reopen in the other.

**Option A — Run a compatibility check on a copy.** Open the 75 document in 0.53.0, save as 76, reopen, re-export, and compare against the 0.52.0 baseline.

- Pro: answers the upgrade question while the baseline is fresh, using the same plate.
- Con: small cost, and it may force a decision you are not ready to make.

**Option B — Stay on 0.52.0 until the benchmark is done.**

- Pro: keeps one variable fixed and the evidence chain consistent with Phase 0.
- Con: builds evidence on a version that is already one release behind, and the format question arrives later at a worse moment.

**Option C — Move to 0.53.0 now.**

- Pro: most current.
- Con: discards the source correspondence the Phase 0 review is built on and risks silent format breakage. Weakest option.

**Recommendation: A, after or alongside the benchmark, not instead of it.** Reason: the benchmark's value depends on matching the reviewed source, so keep 0.52.0 for that. Then run one compatibility pass on 0.53.0 before any decision to migrate, and decide the archived-document compatibility window at the same time.

---

## Issue 6 — Whether to build a prototype adapter

**The problem.** The report now says where a SolidCraft runner attaches inside TinkerQuarry, how it should behave, and what it must validate. Building it was not authorized.

**Option A — Thin prototype behind a flag, one family only.**

- Pro: tests the seam against the real pipeline and finds friction cheaply.
- Con: adds code to a GPL repo that cannot ship yet, and some of it may need rework after the benchmark.

**Option B — Keep the seam as design only.**

- Pro: no code, no maintenance, no rework risk.
- Con: the seam assumptions stay untested and integration surprises land later.

**Option C — Build the full production adapter.**

- Pro: complete end to end.
- Con: far too early; depends on breadth evidence and licence clearance that do not exist yet.

**Recommendation: B now, A after the benchmark.** Reason: the seam is currently a design, and building before breadth is known risks rework for families that may not need a backend at all. If you want early integration feedback, A is defensible behind a flag with no saved-design changes, but it is not the best use of effort yet.

---

## Summary

| # | Issue | Recommendation |
|---|---|---|
| 1 | Bore silently wrong | Fix properly, guard first |
| 2 | 15-case benchmark | Short breadth pass, then full |
| 3 | Desktop edit | Supervised session, not a gate |
| 4 | Licence gaps | Fix both, small change |
| 5 | v0.53.0 format change | Compatibility pass after benchmark |
| 6 | Prototype adapter | Design only for now |
