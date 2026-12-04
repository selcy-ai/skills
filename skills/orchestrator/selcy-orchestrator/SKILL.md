---
name: selcy-orchestrator
allowed-tools: Bash, Read, Grep, Glob, Write, Edit, Agent
description: "Turns an approved @selcy-sdd spec bundle into a kanban board of feature cards, then works them as the dispatcher spawns it. Each card delegates one feature to `opencode run`, resumes that same session if the build is interrupted instead of starting a new one, runs an independent review (one per wave when features build in parallel) and an independent test suite per feature, fixes bugs the written contract already defines — up to two rounds, then blocks — and escalates only what the bundle is silent on. Fully autonomous once the bundle is approved — the board is the trigger, the contract is the boundary."
---

## Contents

- [What this skill does](#what-this-skill-does)
- [The session contract](#the-session-contract)
- [The worker has no memory between ticks](#the-worker-has-no-memory-between-ticks)
- [The trigger](#the-trigger)
- [Prerequisites](#prerequisites)
- [The twelve skills, and what this orchestrator does with each](#the-twelve-skills-and-what-this-orchestrator-does-with-each) — the twelve it can route. See "The two it never touches" for `@selcy-brainstorm` and `@selcy-orchestrator-ops`.
- [Phase A: Bootstrap the board](#phase-a-bootstrap-the-board)
  - [A0. Confirm the gate state](#a0-confirm-the-gate-state)
  - [A1. Create one card per remaining feature](#a1-create-one-card-per-remaining-feature)
  - [A2. Report and finish](#a2-report-and-finish)
- [Phase B: The worker loop](#phase-b-the-worker-loop)
  - [B0. Read the card](#b0-read-the-card)
  - [B0b. Where design runs](#b0b-where-design-runs--the-one-delegated-skill-with-a-choice)
  - [B0c. Read-only scouts — when the reading is the work](#b0c-read-only-scouts--when-the-reading-is-the-work)
  - [B1. Delegate one feature](#b1-delegate-one-feature)
  - [B2. Read the result](#b2-read-the-result)
  - [B2b. The fix loop, when the failure is a bug](#b2b-the-fix-loop-when-the-failure-is-a-bug)
  - [B3. Review and test, in separate sessions](#b3-review-and-test-in-separate-sessions)
  - [B3c. Read all six results](#b3c-read-all-six-results)
  - [B4. Block and report](#b4-block-and-report-and-hand-the-fix-back-to-the-build-session)
- [What this skill never does](#what-this-skill-never-does)
- [Session hygiene](#session-hygiene)
- [Where the reports go](#where-the-reports-go)
- [When to stop the whole run, not just one card](#when-to-stop-the-whole-run-not-just-one-card)
- [How to resume after a stop](#how-to-resume-after-a-stop)
- [Portability](#portability)
- [Scheduling: the dependency graph, waves, and parallel execution](#scheduling-the-dependency-graph-waves-and-parallel-execution)
  - [What an edge means](#what-an-edge-means)
  - [Waves](#waves)
  - [Concurrency limit](#concurrency-limit-2-default-more-only-if-the-engineer-says-so)
  - [Fan-out and fan-in](#fan-out-and-fan-in)

## What this skill does

The automation layer for [skills](https://github.com/selcy-ai/skills). It turns an approved spec bundle into a built product with no further human attention.

`@selcy-sdd` writes the bundle. You approve the plan. Then this skill takes over: it reads `context/progress-tracker.md`, creates one kanban card per remaining feature, and the dispatcher keeps spawning the orchestrator profile to work them until the tracker says every feature is done or something needs a human.

It exists because the selcy loop is deliberately one feature per chat, and a human opening a new chat per feature is the bottleneck on a seven-feature project. The loop's safety does not come from the human being present each time; it comes from the contract being in the files. This skill drives that loop mechanically, and stops the moment the contract cannot answer a question.

## The session contract

Every `opencode run` creates a session, and those sessions are how the engineer reviews what happened. Left unmanaged, one feature ends up as `feat-04`, `feat-04-r1`, `feat-04-r2` running side by side, and the engineer cannot tell which one is real. Four rules prevent that:

**The session prefix comes from the project directory.** Every session this worker creates carries the project's own prefix, derived once per project from the directory name (`/root/workspaces/agent-build/inventory` → `inventory`, `…/weather-dashboard` → `weather-dashboard`), then recorded in `context/progress-tracker.md` and the first card so every tick and every wave reuses it. `feat-<NN>-<slug>` below means `<prefix>-<NN>-<slug>` — `inventory-04-order-input-manual`, `dash-08-test`. A project may adopt any prefix it wants (`<project>-cp<NN>` ran for months and was fine); what is forbidden is two prefixes in one project, because then the drift check cannot recognize its own sessions and the engineer cannot grep the list. Skill prefixes in this document are written as `feat-` for readability; substitute the project's recorded prefix.

| Kind of work | Session | Why |
| --- | --- | --- |
| **Build** | `feat-<NN>-<slug>`, **resumed** if interrupted | A build accumulates context. Throwing it away after a crash means re-reading the whole bundle and re-doing the reasoning. |
| **Review** | `feat-<NN>-<slug>-review` (serial wave) or `feat-w<N>-review` (wave with siblings), always new | A reviewer that inherits the builder's session inherits its rationalization. Fresh session, code on disk versus the spec. |
| **Test** | `feat-<NN>-<slug>-test`, always new | A tester that inherits the builder's session writes tests for what the builder already thought of, not the edge cases it missed. |
| **Verify** | `feat-<NN>-<slug>-verify`, on-demand only, never a stage | `@selcy-check verify` writes nothing — its proof is the session transcript. The session id in the card is the only place that proof is findable, so record it when you spawn one. |

The worker never lets one feature accumulate build sessions. A new build session is created **once**, on the first delegation; every interruption after that resumes it. The session id is the card's memory across dispatcher ticks, which is the only reason a resume is possible at all.

## The worker has no memory between ticks

Every dispatcher tick is a fresh turn. A gateway restart, a reclaimed card, a new spawn — none of them carry the previous turn's chat forward. Anything held only in chat is forgotten by the next tick, and the failure looks like the worker ignoring an instruction it was already given: "apakah kamu lupa semuanya karena restart?" is this rule failing.

So the worker treats its own turn as stateless and writes everything the next tick needs somewhere durable:

- **The build session id** → a card comment and the card metadata, written before the run finishes, not after.
- **The skill prefix the build harness loads** (`@` or `/`) → a card comment, the card metadata, and `context/progress-tracker.md`, detected once per project and reused on every delegation after that. Without this, every tick re-derives or guesses how to load a skill, and a wrong prefix silently turns the delegation into a hand-rolled prompt.
- **The session prefix** (derived from the project directory name: `inventory`, `weather-dashboard`) → a card comment, the card metadata, and `context/progress-tracker.md`, derived once per project and reused for every session title after that. Without it, drift checks cannot recognize their own sessions and the engineer cannot grep the session list by project.
- **The review and test model choices** → a card comment, asked once and reused.
- **The block reason and the resume command** → the card, and also the reply to the engineer.
- **Feature progress** → `context/progress-tracker.md`, which is the file B0 reads first for exactly this reason.

If a rule the engineer gave you in a previous tick is not in this skill, in the card, or in a `context/` file, you do not have it. Say so instead of silently proceeding without it — a worker that forgets a correction and repeats the mistake is worse than one that asks again.

## The trigger

This skill does not run on a timer and does not need a human to start each feature. The kanban dispatcher is the trigger.

The dispatcher is a loop inside the Hermes gateway that ticks every 60 seconds. On every tick it claims any card in `ready` status and spawns the assigned profile as a worker. So the whole automation is: **create the cards once, then walk away.** The board is the event loop.

This is why the skill is split in two:

- **Phase A — Bootstrap.** Run once, by you, in a chat. Reads the tracker, creates one card per remaining feature, links them in order. Then it is done. It never runs again for this project.
- **Phase B — Worker loop.** Never started by you. The dispatcher spawns the orchestrator profile once per card. The worker delegates that one feature to `opencode run`, verifies it, and closes the card. The next tick spawns it again for the next card.

## Prerequisites

All six must be true, or the skill stops and says which one is missing:

1. A `context/` bundle exists in the project directory — written by `@selcy-sdd`, reverse-engineered by `@selcy-audit`, or carrying a change spec from `@selcy-sdd change`. Any of the three doors works. The orchestrator reads the tracker, not the bundle's origin, and a change spec is worked exactly like a feature spec.
2. `context/progress-tracker.md` names a current goal that is a spec file in `context/feature-specs/`.
3. `opencode` is on PATH and can run in the project directory.
4. The kanban toolset is enabled on the profile running this skill (`hermes tools enable kanban` on the current profile). Without it the `kanban_*` tools are not in the schema and the worker cannot close its own card. **There is no separate `selcy-orchestrator` profile to create** — the profile that runs this skill is the worker. If you are running this in the `selcy` profile, `selcy` *is* the orchestrator the dispatcher spawns; `assignee="selcy-orchestrator"` in the card below names the role, and the profile running the skill fills it. A project whose profile has the kanban tools is autopilot-ready; one that does not, runs hybrid (see the Scheduling section). Both modes delegate to the same `@selcy-implement` / `@selcy-check` / `@selcy-test` commands.
5. **The delegation form itself is probed, once, before the first delegation** — not assumed. Run the exact shape every later delegation will use, with a trivial `--auto` that cannot do damage:

   ```bash
   cd <project-dir> && opencode run --title "probe" --auto "echo ready"
   ```

   Exit non-zero, or exit zero with output that is a usage block / `Unrecognized flag` / any error text, means the form is wrong on this client — stop and say so, naming the flag or parse that failed. A flag that does not exist on this `opencode` build must be caught here, at the gate, not sixty seconds into the first build where the engineer finds a dead card and no build. The probe is the only test of the delegation that costs nothing; the first real build is the expensive one. Do not substitute `opencode run --help` for the probe — a help listing says the CLI parses, it does not say the delegation shape runs.
6. **The project is a git repository, or the engineer has acknowledged the degraded mode out loud.** Not a silent assumption, because the loop leans on git at every stage: the review's diff comes from `git diff`, the test window from `git status`, the checkpoint from `git tag feat-<NN>`, the close from a commit, and ops verifies all four against the repo. A project that is not a repo (a greenfield seeded with `Hosting: local only` and no `git init`, a spike, a scratch build) does not have those artifacts, and the loop must not discover it at the first delegation. When it is not a repo, **say so and ask**: either `git init` first (run it, then continue — the loop is unchanged once the repo exists), or run degraded with the engineer having heard the cost. The acknowledgement must name what stops working: no review diff and no checkpoint tag, so `@selcy-check review` and `@selcy-test` fall back to their named non-git branches (whole-file review instead of diff, file-mtime window instead of `git status`), and ops's artifact verification degrades to checking the files exist on disk. The build itself — `@selcy-implement` delegating, gating, building, updating the tracker — is unaffected. In degraded mode, say "running degraded, no git" in each report so the engineer never reads a verdict that silently skipped the git-backed stages.

The skill never edits the feature list and never runs `@selcy-audit` or `@selcy-sdd change` — those are the other two doors into a bundle, and if the bundle exists they stay named, never run. `@selcy-sdd` is the single and only exception, and it fires exactly once per project: **at bootstrap, when there is no `context/` bundle to read.**

When `context/` is missing or empty at Phase A0, do not stop and do not name the skill for the engineer to run themselves. Run `@selcy-sdd` in the project directory, once. It will ask its interview questions about what to build. **You are the relay, not the answerer:** reproduce every question verbatim to the engineer, wait for the human's answers, feed them back, and let the skill write the bundle. Do not shorten the interview, do not answer on the engineer's behalf, do not guess a scope — the whole point of the gate is that the human decides what gets built. The moment `context/progress-tracker.md` exists and names a Current Goal, the gate closes and the orchestrator continues on its own: cards, delegation, the full loop. It never runs `@selcy-sdd` again for this project — a bundle that already exists and needs a deliberate edit is `@selcy-sdd change`, which stays named, never run, and a codebase that already exists is `@selcy-audit`, also named, never run.

## The twelve skills, and what this orchestrator does with each

The suite has fourteen skills. Two of them this orchestrator never routes at all (below, "The two it never touches"). The twelve it can route are the whole routing problem, and this orchestrator has exactly two relationships to them. Knowing which is which is the whole routing problem, because getting it backwards is the failure mode: delegating a skill that should only be named means the worker makes a decision that belongs to the engineer, and naming a skill that should be delegated means the worker parks the run overnight for a fix the contract already authorized.

| Skill | Relationship | Why
| --- | --- | --- |
| `@selcy-sdd` | **Names it — one gated exception.** | Creating the bundle is a human decision about what to build, so it is named, never run. The single exception is bootstrap with no `context/` bundle at all: the orchestrator runs it once there, relaying its interview to the engineer verbatim and waiting on the human's answers (see Prerequisites). |
| `@selcy-audit` | **Never runs it. Names it.** | Same, on a codebase that already exists. |
| `@selcy-sdd change` | **Never runs it. Names it.** | A deliberate change to a bundle that exists. The change spec it writes is worked like any feature. |
| `@selcy-design` | **Delegates to it, when the spec says so — and it is a stage, not an interrupt.** | A spec carrying a `## Design Reference` gets its design built **before its builder is spawned, in every wave, for every feature** — not only when the engineer asks. Design-before-builder is how the loop was planned at `@selcy-sdd` time (the mockup choice the engineer made there is what put `## Design Reference` into the specs), so the worker scheduling a builder without scheduling its design first is a worker skipping a step the engineer already decided. On API-only and single-screen products the spec carries no `## Design Reference`, so design is never invoked — but absence of the section is planned, never an oversight to repair mid-loop. **Skipped without running when the feature already has a `design/NN-*.md` and a tracker line saying designed** — that is the `@selcy-design full` case, and re-designing an already-designed feature wastes the batch. |
| `@selcy-implement` | **Delegates to it.** The build session runs `@selcy-implement <NN>`, which resolves the feature, runs the input coverage gate, builds, runs Check When Done, updates the tracker, and commits. |
| `@selcy-check` | **Delegates to it.** | The review stage runs `@selcy-check review`; `verify` is delegated when the desk check leaves an item unproven — it is on demand, never a default stage, because it costs a real app boot. |
| `@selcy-test` | **Delegates to it.** | The test stage runs `@selcy-test <NN>` in its own session. It used to be the one exception — it scoped from uncommitted changes, but the builder already committed — so the skill now scopes from the feature's tag/committed range when the tree is clean (see B3b). |
| `@selcy-debug` | **Delegates to it, when the failure is a bug.** | A bug is a disagreement between the code and a contract that is already written down — the spec, a standards file, the data model. Correct is already defined, so the work is execution, not decision: the worker resumes the build session on `@selcy-debug`, gets the fix, and reports what happened. The soft cap is two fix rounds per feature; the third failure blocks (B4). When the failure is *not* a bug but a question the bundle cannot answer, this skill stays named and the worker blocks — `@selcy-debug` cannot fix a missing decision. |
| `@selcy-grill` | **Never runs it. Names it.** | When the block is an owed decision, this is how the engineer settles it properly instead of answering under pressure. |
| `@selcy-debt` | **Delegates to it — record only.** | When the builder surfaced a pre-existing bug in a surface this feature did not build. Writing the finding to `context/debt.md` with an owner and evidence is clerical work with no decision in it, and the skill never fixes anything by contract. The worker runs it, then keeps the feature moving; it blocks only when the finding lands inside this feature's own critical path. |
| `@selcy-sync` | **Delegates to it, after each wave lands.** | Reconciles the tracker and detects drift between standards files and the specs that inherit them. Read-and-report work: it never rewrites a spec, so there is no decision to steal. When it *reports* stale specs, regenerating them is `@selcy-sdd`'s job and may surface an owed decision — so the worker reports the stale list to the engineer and names `@selcy-sdd specs`. |
| `@selcy-deploy` | **Never runs it. Names it.** | Deploy/handoff time. It runs preflight checks and writes the runbook; the orchestrator names it when the tracker says every feature is done and a deploy or handoff is next. |

**The rule behind the table:** the orchestrator delegates the skills that execute work — design when the spec carries a `## Design Reference`, implement, check, test, debug when the failure is a bug, debt's record pass, sync's drift pass after each wave — and names the ones that decide or rewrite contracts: `@selcy-sdd`, `@selcy-audit`, `@selcy-sdd change`, `@selcy-grill`, `@selcy-deploy`, and `@selcy-design full` (the batch call is the engineer's trade-off to accept, never the worker's). That is seven delegating rows and five naming rows, and every one of the twelve appears in exactly one. Get this backwards and the loop breaks in opposite directions: a worker that runs `@selcy-grill` answers an owed decision on the engineer's behalf, and a worker that names `@selcy-debug` when a red test has a spec-defined fix parks the whole run overnight for a decision the engineer already made when they wrote the standards.

**The two it never touches.** `@selcy-brainstorm` runs before any bundle exists, so there is nothing to route it against — it feeds the interview at `@selcy-sdd` time, and once `context/` exists you are past it. `@selcy-orchestrator-ops` is the on-call layer around the board, driven by the engineer watching a stalled card, not a stage the worker schedules. Neither is a relationship this orchestrator picks; both sit outside the table above.

**The one line that decides which side a failure falls on: does the contract already say what correct is?** If yes — the spec names the behavior, the standards file names the rule, the data model names the field — the failure is execution work and the worker delegates the fix. If no, the failure is an owed decision and the worker blocks. Not existing status quo prejudice, not a guess about what the engineer would prefer: the written contract is the test.

**This skill is not a procedural skill, and reading it like one is the mistake.** The other thirteen are procedures: strict steps, strict gates, run them the same way every time. Strictness is what makes them safe unattended inside a build. This skill is the manager layer above them, and a manager's job is judgment — when to delegate, when to fix, when to escalate. A human engineering manager does not wake the VP because a test is red for a reason the spec already names, and does not silently change the auth model because the builder asked. So: **this worker may execute against any contract that is already written down, and may not author one.** The five named-only skills (`@selcy-sdd`, `@selcy-audit`, `@selcy-sdd change`, `@selcy-grill`, `@selcy-deploy`) are exactly the ones that create or rewrite contract, or in deploy's case stand at the handoff boundary — the owner's domain, every time. `@selcy-design full` is named too, not run: choosing the batch trade-off is the engineer's call, never imposed by the worker. Everything else is a tool the worker picks as the situation requires, bounded by that one line, not by a fixed table of "these seven, only ever these seven."

## Phase A: Bootstrap the board

Run this phase once, after you approve the plan. It is the only part you ever start yourself.

### A0. Confirm the gate state

Read `context/progress-tracker.md`. Find:

- **Current Phase** — if it says the build is complete, stop and report that.
- **Current Goal** — the feature to delegate. It must name a spec file.
- **Completed** — features already done. Never create a card for one of these.
- **In Progress** — if a feature is listed here, it resumes rather than starting fresh.

A spec written by `@selcy-sdd change` is worked exactly like a feature spec: same card, same delegation, same verification. The tracker does not distinguish them and neither does the worker.

If Current Goal is missing or names no spec file, stop. That is a bundle state a human must fix.

**No bundle yet — the tier question.** When no `context/` bundle exists and the engineer has not run `/selcy-sdd` yet, bootstrap asks once, in plain text, as a decision panel: **full or lite?** No recommendation, no inference from project size, no pre-marked option (decision 2D). Lite is the engineer's call to name, never the orchestrator's to suggest — a small-looking project may still want the full interview, and only the engineer knows. When the engineer answers, name the command that makes it: `@selcy-sdd` or `@selcy-sdd lite`. Never run it yourself; `@selcy-sdd` is the one gated exception below.

### A1. Create one card per remaining feature

For each feature the tracker names as not completed:

```text
kanban_create(
    title="Build <NN>: <feature name>",
    assignee="selcy-orchestrator",
    body="Build the feature in context/feature-specs/<NN-name>.md. "
         "Update context/progress-tracker.md as needed, then implement "
         "exactly as specified. The spec's ## Check When Done is the contract.",
    parents=[<id of each feature this one Depends-On>],   # omit / empty for Depends-On: none
)
```

Rules that make this safe:

- **One feature per card, one card per feature.** Never two features on one card. A failure must stay contained to one feature.
- **Title numbering is the loop's join key — keep it consistent across cards.** The session prefix is derived once per project from the directory name, so it is not yours to validate; what must hold is the `feat-<NN>` convention every later stage keys off. The card title, the session title the build delegation passes to `opencode run --title`, the review and test session names (B3a/B3b), the per-feature git tag, and the session-cost attribution script all read the same `NN`. Two cards for feature 04 — one titled `Build 04: …` and one `Build 4: …` — split that feature's spend across two keys and look like two features to every downstream reader. Before finishing A1, `kanban_list` the cards you created and confirm the numbers are zero-padded two-digit, sequential, and match the spec filenames exactly.
- **Parents are the DAG edges, nothing else.** A card's `parents` are exactly the features its spec's `## Depends-On` names, plus any overlap edge from the planning check (`@selcy-sdd` records those at freeze time). Never chain cards in tracker order when the spec says otherwise — a worker that links "the card before it" is a worker guessing an edge, and an edge the engineer did not write is a scheduling decision stolen from them. A feature with `Depends-On: none` gets no parents and is ready from the first wave.
- **Multiple parents, one promotion rule.** The dispatcher promotes a card to `ready` only when *all* its parents are done. That is what makes `06 Depends-On: none` parallel-safe while `04 Depends-On: 01, 02, 03` waits — the graph is the truth, not the list order.
- **The body is a pointer, not a brief.** Do not paraphrase the spec, do not add requirements, do not scope it. The builder reads the spec; your summary can only lose information.
- **Design precedes its builder, on every card.** A feature whose spec carries a `## Design Reference` is not `ready` for its build session until its design stage has run for it: `design/NN-*.md` exists and the tracker carries a designed line for that feature. Schedule the design delegation when the card enters the wave — before the builder is spawned, not after the engineer notices the mockup missing. A worker that spawns the builder first and waits to be asked is a worker skipping a step the engineer already decided at `@selcy-sdd` time.
- **Idempotency.** If you are not sure whether the cards already exist, `kanban_list(status="todo")` first and skip the ones already created. Re-running bootstrap must not duplicate cards.

**Ask the concurrency question once, here.** Before finishing bootstrap, ask
the engineer (see the Concurrency section for the exact panel). Default 2 if
unanswered — two features at a time when the wave has that many ready.
Record the answer in a comment on the first card and in
`progress-tracker.md`; reuse it for every wave.

**Ask the build model once, here too.** Which model the builder sessions run
on is the engineer's call (B3a asks review and test; build is the one that
was never asked, and a build running on the harness default is a build nobody
chose). Ask once at bootstrap, write the answer to the `## Models` section of
`progress-tracker.md` together with the review and test models, and read it
back from there on every build delegation after that — a model recorded only
in a card comment is a model the next tick's card has never heard of. If the
engineer has not answered yet, do not pick one and do not let the session
fall through to the harness default: ask, and leave `build:` empty until they
do. A blank line is a question standing open; a guessed model is a decision
answered in the engineer's place.

**Start the preview server once, here.** The engineer must be able to see the
product at any moment, not only when a feature closes — "sudah sampai mana"
is a question the board should answer before it is asked. So bootstrap brings
the app up, on a fixed host and port, and every report after that carries the
URL:

1. **Pick the port.** Scan the host's listening ports (`ss -tlnp`) and choose
   the lowest free one above 3000 for this project. Fixed for the project's
   whole run, recorded in `progress-tracker.md` and the first card, so an
   engineer on the LAN opens the same URL every day. Never silently move a
   serving port — a URL that changes is a URL that cannot be bookmarked, and
   the engineer checking from a phone has no way to re-scan.
2. **Start the dev server in the background** — the project's own dev command
   (`next dev`, `nuxt dev`), `--hostname 0.0.0.0` so it is reachable on the
   LAN, on the chosen port, logs to `<project>/dev-server.log`. One server
   per project, never one per feature: parallel builds live in worktrees,
   and only the merged `main` tree is what the URL should show.
3. **Report the URL in the reply and in the card** — `http://<lan-ip>:<port>`,
   with the host's LAN IP resolved once at bootstrap. This is the preview
   link; every later heartbeat and completion report repeats it, because a
   link the engineer sees once and loses is a link they have to ask for again.
4. **Verify it answers before reporting.** curl the URL and record the exit
   code. A server that is up but failing to answer (missing env, no
   database, bad build) is reported as failing, with the tail of
   `dev-server.log` — never as "running".

If the project has a UI, the server starts now; if it is API-only, it starts
now too — the engineer reads the API surface the same way. A project whose
server cannot start is not a blocked card; it is a bootstrap report that
says what failed and what env or dependency is missing.

**A login page the engineer cannot open is a blocked feature, even if the
build is green.** Auth features ship a door; the credentials to open it are
part of the delivery. So bootstrap reports them, in the same message as the
URL, and every report after that keeps them attached:

- **The seed credentials.** Read where the project keeps them — `SEED_USER_EMAIL` / `SEED_USER_PASSWORD` env vars, a seed script (`scripts/seed-admin.ts`), or the bundle's auth spec. Report the email and password the engineer types into the login page, once, at bootstrap, and repeat them in the completion report of the feature that built or changed the auth surface. The bootstrap report always carries a credentials line, even before any auth exists: when no auth surface is built yet, that line says so outright — **auth surface belum dibangun — login has no answer yet, the first feature that brings it is feature NN** (from the tracker's `## Next Up`) — so the engineer does not guess a password that does not exist, and knows when the gap closes.
- **A seeded account that cannot be logged into is not a credential.** Rows generated by a mock-data seeder with random emails and no usable password (one project's first run produced ten thousand of them) are not credentials — they are data. When that is all the database holds, the worker seeds one real, known-password account and reports it. The engineer never has to guess, grep the code, or open a database client to see their own product.
- **Never report a production secret.** These are dev-seed credentials for the LAN preview, distinct from anything the deploy carries. If the project has no separate dev credential, that is an owed decision, not an excuse to hand out the production one.

### A2. Report and finish

List the card ids you created, in order, the concurrency answer, and the
preview URL (with the login credentials below). Then finish. Do not start
working the cards yourself — the dispatcher will spawn you for the first one
within 60 seconds.

**Name the mechanisms this graph leaves inert, in the same report.** The
orchestrator offers several controls whose value depends entirely on the
shape of the dependency graph, and a chain-shaped project silently switches
all of them off while the engineer believes they are configured. Count them
from the board you just built and say which will not fire:

- **The concurrency limit.** When every wave has exactly one ready feature — a
  pure chain, `00 → 01 → 02 → …`, or a graph whose overlap edges serialize it
  (two features naming the same module never run side by side) — the cap is
  never reached, whatever number the engineer picked. A chain of five features
  runs one build at a time at concurrency 2, 3, or 10. Report it as: *"concurrency
  recorded as N, but this graph is a chain — N builds will never be in flight;
  the answer changes nothing here."* Do not let the recorded answer read as a
  tuned setting on a project where it is decoration.
- **Worktree isolation.** Separate worktrees exist so two builds can touch the
  same files without merging two diffs over them. On a serial graph only one
  build is ever alive, and every build runs in the main tree. The engineer who
  later wonders where the `wt-<NN>` branches went is looking for a mechanism
  that was never switched on.
- **The wave-sibling review session name.** `feat-w<N>-review` names a review
  that covers siblings of one wave (B3a). On a chain, every review is a serial
  `feat-<NN>-<slug>-review`, and the wave-named form never appears — so an
  engineer grepping for it finds nothing and must not conclude the reviews
  were skipped.

An engineer who discovers six features deep that nothing ever ran in parallel
discovers it by noticing the wall clock, which is the expensive way to learn
a fact the board held at bootstrap. A chain is not a misconfiguration — it is
a legitimate graph shape, often the safest one; the failure is reporting a
configured dial without saying it is unwired.

## Phase B: The worker loop

You never start this. The dispatcher spawns you because a card is `ready`. `HERMES_KANBAN_TASK` names it, `HERMES_KANBAN_WORKSPACE` names the project directory.

Read this as the contract the worker must not deviate from.

### B0. Read the card

Call ``kanban_show()``, the tool the dispatcher grants you. It returns the card title, body, parent results, and the comment thread. The parent results section is how the previous feature's handoff reaches you — read it, because the builder's summary and metadata say what changed and what was verified.

The comment thread is also where this card's own history lives. Before delegating anything, look for a **session id** in the thread or metadata. Its presence or absence decides B1:

- **No session id yet** → this is the first attempt on this feature. Create a new build session (B1a) — but run the drift check below first.
- **A session id is present** → this feature was delegated before and the run ended without completing. **Resume that session** (B1b). Never start a new one.

This is the difference between one session per feature and three. If you skip this check, a worker that crashed mid-build spawns a sibling session, the engineer sees two sessions for one feature, and neither holds the full picture.

**Drift check: the card is not the only place a session id can hide.** Before creating any session, list the project's opencode sessions (`opencode session list --format json`, in the project directory) and look for one whose title carries this feature's prefix — `<project-prefix>-<NN>` using the project's recorded prefix (`inventory-04…`, `dash-cp08…`), never a guessed prefix.

- **One exists, the card has no id** → adopt it as the build session and write it into the card. Do not create a new one.
- **Several exist** → a past tick already violated the one-session rule. Adopt the most recent as the build session, and **name the duplicates in the report** so the engineer can see what was forked and when. Never delete them.
- **None exist** → first attempt. Proceed with B1a.

The reason is B1b's: a build that errored is resumed with `--session`, never restarted as `-build2` or `-r1` — one project accumulated six sessions for one checkpoint that way, each re-reading the bundle the previous already held.

### B0b. Where design runs — the one delegated skill with a choice

Design is different from implement/check/test in one way: its deliverable is
visual (mockups, `-ref.html`, PNG), and the engineer decides where it runs.
Both runners execute the **same skill**, so the contract is identical either
way — only the process wrapping differs.

- **`opencode run` (the default for the batch/UI-heavy case):** design becomes
  an audit-trailed session like the build. It can use OD's `full_plan`
  2-run chain, which the opencode host drives to completion on its own. The
  trade is a new session to manage and a longer wait before the first
  mockup.
- **In this Hermes session:** the orchestrator calls
  `mcp__open_design__start_run`/`get_run` (or the `pen` CLI), screenshots
  the artifacts (see "Screenshot artifak" in `@selcy-design`), and writes
  the `design/` notes and symlinks itself. No new session, the engineer
  sees the PNGs in the chat as they land. The trade: the run has no session
  in the opencode audit trail to re-read later, and an OD `full_plan`
  first-run will stop at the planning turn without spawning the production
  run — the retry with an explicit production instruction is documented in
  `@selcy-design`'s `references/open-design-known-gotchas.md`.

**Which one is not the worker's call.** When the spec's `## Design Reference`
is about to be worked, the engineer states the runner once per project —
"design in Hermes" or "design in opencode" — and it is recorded in a card
comment plus `progress-tracker.md` like the skill prefix. When the engineer
is actively in the chat and asked for the design, in-Hermes is the default;
otherwise `opencode run`. When the engineer has not said either, ask.

Design is the **only** skill with this choice. A worker that runs
`@selcy-implement` in its own session is a worker writing app code around
the loop; a worker that runs `@selcy-check` or `@selcy-test` in its own
session is a worker reviewing its own work. Those three always delegate.

**Gate: the reference exists before the builder spawns.** The routing table
says design runs "before its builder is spawned, in every wave, for every
feature", and bootstrap says such a feature is not `ready` until its design
stage has run for it. Neither is a mechanical stop: a worker that skims past
the table row reaches `opencode run @selcy-implement` with nothing in its
way, and the "missing prototype" block below fires only *after* a builder has
already run without a frame. So before the builder's `opencode run` is
issued, for every feature whose spec carries a `## Design Reference`, check
two things on the card:

1. `design/NN-*.md` exists for this feature.
2. `context/progress-tracker.md` carries its designed line (see the `## Design`
   section of the tracker template — `_feature NN designed, artifacts at …_`).

Both present → the builder may spawn. Either missing → do **not** spawn the
builder; delegate `@selcy-design` for this feature first, then check again.
This gate executes the two rules above; it writes nothing new — it moves the
block from *after* a frameless build to *before* any build, which is where
the rules already said the gate stood. The skip condition is untouched: a
feature that already has both artifacts is not re-designed.

What this gate does **not** decide: whether the engineer approves the
prototype is the engineer's call, and it has its own checkpoint below.

**Gate: the reference is in the engineer's hands.** `@selcy-design` is the
one delegated skill whose contract already ends in a hand back — its Step 4
forbids automatic delivery and requires the PNG + `.pen` + `-ref.html`
paths, one per line, as a message the engineer actually receives. The worker
stands at the other end of that contract: when the design delegation returns,
do not immediately spawn the builder. Write the hand-back reply — the feature
name, the artifact paths (one per line, exactly as `@selcy-design` Step 4
listed them), the preview URL when the backend was Open Design daemon, and
one line: *this is the design for feature NN, the builder has not run*.

What is waited for depends on the runner, because what the engineer has
already seen depends on it:

- **In-Hermes:** the PNGs landed in the chat during the design run, so the
  engineer has the reference in front of them. The hand-back names the paths
  and says the builder is queued behind them; it does not stop the turn.
- **`opencode run`:** the engineer has seen nothing yet — the artifacts live
  in a session they have not opened. The hand-back carries the paths, and
  **the worker does not spawn the builder until the engineer answers.**
  Approving the prototype is an owed decision (`@selcy-sdd` promised the
  engineer sees and approves the screen before code exists), and a worker
  that builds on an unseen prototype is answering that decision for them.
  When the engineer is away, the card is held with a note — *menunggu
  persetujuan design feature NN* — so they find it when they return. Silence
  is never approval; treating it as such is this worker deciding for the
  engineer.

Features without a `## Design Reference` pass both gates untouched — there
is no reference to wait for, and the build-direct loop keeps its shape.

### B0c. Read-only scouts — when the reading is the work

Four jobs in this loop are pure reading of a large input, and the reading is
all the worker needs from them. Each one eats a worker turn's budget on
transit before any decision happens:

1. **Triage of a failed build transcript** (B2/B4) — read the session output
   to separate a *bug* (the contract already defines correct) from an *owed
   decision* (the bundle is silent). A long transcript costs most of a turn
   just to be scrolled.
2. **Session forensics** (B1b) — pick which session is the real build for a
   feature, from the project's session list, before resuming.
3. **Wave-overlap detection** — grep each spec's `## Named services and
   surfaces` for a module, migration, or config file another feature in the
   same wave also names, before parallelism is decided.
4. **Contract-drift check** — `git diff --stat context/` after a builder
   exit, to see whether a build session edited the contracts.

When the input is a large read and the output is findings, the worker can
spawn a **scout** — a subagent on the **cheapest model**, read-only, that
reads and reports. This is the same convention the delegated skills already
hold: `@selcy-check` spawns its reviewer "on the cheapest tier that can read
a diff… It returns findings; it writes nothing", and `@selcy-implement`
holds that "the only subagents are read only scouts for exploring a large
codebase, on the cheapest model". The orchestrator is not inventing a rule
here; it is using a convention the corpus already decided.

The limits are the convention's, and they are what keep a scout from
becoming a second delegation path:

- **Read-only.** A scout reads; it writes nothing — no code, no card, no
  `context/` edit. A scout that writes is a second worker, and
  `@selcy-orchestrator` delegating to itself is the loop this skill exists
  to prevent.
- **Cheapest model.** Findings need reading comprehension, not range. A
  scout on the build model spends the budget it was meant to save.
- **Never answers an owed decision.** A scout reports what the transcript
  says; the worker still blocks the card and the engineer still decides. A
  scout that concludes "so deploy X" has answered a decision that is not
  its call.
- **Findings reach the card before this turn ends.** The worker has no
  memory between ticks — a finding that lives only in this turn's context
  is gone by the next one. The worker writes the scout's findings to the
  card as a comment **and** summarizes them in its reply, naming the feature
  and the session or file that was read.
- **Never a delegation substitute.** Execution work — build, review, test,
  verify — still goes through `opencode run` carrying the skill. A scout
  only reads. When a harness has no subagents, the worker reads inline and
  says so in the report, the same way `@selcy-check` falls back to an inline
  review and names it.

**Scout output is findings, not a verdict.** "Transcript line 400 shows the
builder exiting on the missing env var, which Stage 5c names — bug, not
decision" is a finding. "Resume session `abc123`, it is the real build" is a
finding. "Ship it" is not.

### B1. Delegate one feature

The command always names `@selcy-implement` and the feature, nothing else. What changes is whether the session is new or resumed.

**The skill prefix is not fixed — it depends on the harness that runs inside `opencode run`, so detect it once and remember it.** A skill written with the wrong prefix is plain text, and the delegation silently degrades into a hand-rolled prompt — the exact failure this delegation exists to avoid. So the worker determines the prefix **once per project**, before the first delegation, and after that it is settled for every tick and every wave:

1. **Detect.** Two prefixes are in play across the agents this repo supports: `@selcy-implement` — OpenCode in the configuration where `/` is reserved for harness commands (`/compact`, `/clear`) and `@` is what loads a skill; and `/selcy-implement` — the slash-invocation convention most other coding agents use. Detection hints, in order: the engineer's answer if they gave one; the harness the build actually ran on (a `opencode.jsonc` that loads skills via `@`, or a harness whose docs invoke skills with `/`); the prefix this orchestrator itself was invoked with is **not** evidence — the orchestrator runs wherever the engineer called it (Hermes calls it as `/selcy-orchestrator`), while the build runs inside whatever harness `opencode run` spawns. Those are two different contexts and one does not follow from the other.
2. **Record it durably.** The worker has no memory between ticks, so the prefix must survive one: write it in a card comment **and** in the card metadata, and write it in `context/progress-tracker.md`. A prefix held only in this turn's memory is a prefix the next tick re-derives, or guesses.
3. **Reuse it.** Every delegation after that — build, resume, review, test, verify, every feature, every wave — uses the recorded prefix. Do not re-ask, do not re-derive, do not vary it per feature.
4. **Unknown is a question, not a guess.** If detection returns nothing and the engineer has not answered, ask the engineer which prefix the build harness loads and block the card until they answer. Do not try both, do not wrap the skill call in extra prose to "make sure it loads", and do not substitute a paraphrase — prefix-unknown is a question for the engineer, not a prompt the worker writes itself.

The commands below are written with `@`. If the recorded prefix is `/`, use `/selcy-implement <NN>` instead — same skill, same feature, one character different. Do not invent a third form. The skill name and the feature number stay identical either way; only the prefix changes.

#### B1a. First delegation — create the session

```bash
cd <project-dir> && opencode run --title "feat-<NN>-<slug>" --model <build-model> --auto "@selcy-implement <NN>"
```

`<build-model>` comes from the `## Models` section of `progress-tracker.md`,
asked once at bootstrap (A1) — never a constant, never the harness default,
and never a model this tick picks. When the section is blank or missing, the
model has not been asked yet: ask the engineer and block the card until they
answer, the same rule B3a applies to review and test. Do not substitute a
fallback "to keep the loop moving" — a build that runs on a model nobody
chose is exactly the case `selcy-orchestrator-ops` warns about, and a blank
line is a question, not a gap to fill.

This delegates to the real builder skill, and that is the whole point: `@selcy-implement` runs the **input coverage gate** the hand-rolled prompt it replaces had no equivalent for. Before writing any code it enumerates every value the build must produce and checks each against the bundle for a named source; any required value with no named source is an owed decision and it stops and asks rather than inventing. A build prompt the worker invented itself has no gate at all, which means a builder running unattended invents a money rule or a permission model mid feature and nobody finds out until review. The gate is the mechanism that makes unattended builds safe, and delegating is the only way the orchestrator gets it.

`@selcy-implement` also resolves the feature itself from `progress-tracker.md` or the number, reads the root `AGENTS.md` read order, runs the spec's `## Check When Done`, updates the tracker, and commits in the fixed order. The orchestrator does none of that and should not — it would only do it worse.

The `--title` is what makes the session findable in the list later. A session with a generic or auto-generated title is invisible to the engineer reviewing the run, which is the only reason these sessions get kept at all.

**Parallel delegation: one worktree per feature.** When this feature is part of
a wave with siblings in flight, it does not build in the main working tree.
Create a worktree first and run the delegation from inside it:

```bash
git -C <project-dir> worktree add ../wt-<NN> -b feat/<NN> main
cd <project-dir>/../wt-<NN> && opencode run --title "feat-<NN>-<slug>" --model <build-model> --auto "@selcy-implement <NN>"
```

Two builders in one working tree is a conflict before it is a merge; the
worktree is what makes parallel safe. `@selcy-implement` commits on the
`feat/<NN>` branch; fan-in (see the Scheduling section) merges those branches
into `main` when the wave drains. When the feature is serial (no siblings),
the worktree is still correct and harmless — build on the branch, merge at
fan-in, keep `main` clean until a verified wave lands.

When the run starts, record the session id it prints in the card, as a comment and in metadata:

```text
kanban_comment(text="build session: ses_<id> — feat-<NN>-<slug>")
```

Do this immediately, not after the build. If the worker dies before the run finishes, the next tick has to be able to find the session to resume it. A session id written only after success is a session id written too late.

#### B1b. Any later delegation — resume the session

If the card already names a build session, continue it. Do not create a new one.

```bash
cd <project-dir> && opencode run --session ses_<id> --auto "@selcy-implement <NN>"
```

`--continue` resumes the most recent session in the project directory; `--session <id>` resumes the specific one this card named. Prefer `--session`, because with more than one feature in flight the most recent session is not necessarily this card's.

The same command works on resume as on the first run, and that is deliberate. `@selcy-implement` is stateless by design: it reads `progress-tracker.md` first, finds the feature In Progress, and continues from the code on disk. In a resumed session it also carries the build's own chat context, so it does not redo finished work. The tracker is the source of truth; the session is the memory.

Rules that make this safe:

- **Delegate, do not paraphrase.** The command names the skill and the feature, nothing else. Do not restate the spec, do not add requirements, do not scope it. `@selcy-implement` reads the spec; your summary can only lose information.
- **Use the recorded prefix.** The one permitted variation is the single-character prefix settled once per project by the detection rule above (`@` or `/`). Everything else — the skill name, the feature number, the absence of extra prose — is fixed.
- **One feature per run.** Never two. A failure must stay contained to one feature.
- **Pin the working directory with `cd`, not a flag.** Every delegation below starts `cd <project-dir> && opencode run …`. The worker may be running from elsewhere, and the build must happen in the project directory — `opencode run` takes no flag that pins it, so the shell's `cd` is the pin. This is also the portable form: a client whose `opencode run` does carry a working-directory flag may substitute it, but the pin must happen somewhere, because a delegation that runs in the wrong directory builds the wrong project and reports it as success.
- **Heartbeat while you wait.** `opencode run` is synchronous and can take many minutes. Call `kanban_heartbeat(note="delegated <NN> to opencode run, waiting")` while it runs, at least once an hour. Without it the dispatcher may reclaim the card mid-build and you lose the run.
- **Wait for it, and be the one that sees it exit.** Do not background it, do not time it out and move on. The wait is allowed to block the turn — that is the correct behavior, not a problem to optimize. A simple blocking wait is fine; the alternative, ending the turn while the run is still in flight, is how a build finishes and nobody notices. The heartbeat is what keeps your claim on the card alive across that wait; without it the dispatcher reclaims the card and the run's exit code lands in a turn that no longer exists.
- **Never fork a sibling session for the same feature.** A crash or a non-zero exit is a `--session` resume or a block, never a fresh `--title` — a failed session still holds the partial plan the next attempt would otherwise redo.

### B2. Read the result

`opencode run` exits zero or non-zero. Both are information, and neither is enough on its own — **the dispatcher checks exit code and output shape, every delegation, not just the first**:

- **Exit non-zero** → the build failed, or the builder stopped on a question it could not answer. A shell-level parse failure of the delegation command itself looks identical to a build failure from the exit code alone, which is exactly why the next check exists. Read the output and sort it (B4's two-kind table): **bug** → the worker resumes the build session on `@selcy-debug` and fixes it, up to two rounds; **owed decision** → block. Either way, report what happened in the reply, not only in the card.
- **Exit zero, but the output is a usage block, an `Unrecognized flag` line, or any error text** → the delegation never ran. This is not a claim of done and not a build failure: the shell invoked something that refused the arguments, printed its usage, and exited zero anyway. Treat it as a **failed delegation, not a failed build** — fix the command form (the Prerequisites probe exists so this surface is found before the loop, but a version change or a different client can break it mid-run), re-probe it once, and only then re-delegate. Never report it as "build exited zero", because the one thing the exit code could not tell you is that no build happened at all.
- **Exit zero, and the output is the delegation's own report** → the builder believes it finished. That is a claim, not proof. Go to B3.

### B2b. The fix loop, when the failure is a bug

When the failure is a bug — the spec, a standards file, or the data model already says what correct is, and the code disagrees — the worker does not block. It resumes the build session on the debug skill:

```bash
cd <project-dir> && opencode run --session <build-session-id> --auto "@selcy-debug"
```

Same session, same prefix, same one-feature rule as B1. `@selcy-debug` reproduces the bug, narrows it to the smallest failing surface, fixes the root cause with the smallest change, and hands a regression test to `@selcy-test` — that is its contract, and the worker delegates to it rather than hand-rolling a fix prompt for the same reason B1 delegates rather than hand-rolling a build prompt.

**Rounds, and what stops them.** Up to two fix rounds per feature; the third failure blocks (B4). Each round: resume → fix → re-run the check that caught it (`@selcy-check review`, `@selcy-test`, or the spec's `Check When Done`) → report. The cap exists because a third failure is rarely still a bug — at that depth the likely cause is a contract gap or a spec flaw, which is the engineer's call, and a worker that retries forever reports nothing.

**What the worker never does inside this loop:** never edits `context/` (a wrong spec is a human decision), never answers an owed decision (if `@selcy-debug` surfaces one, the loop stops and B4 takes over), never runs the fix in a session other than the build session, and never reports green without re-running the check that went red.

**The report is the audit trail.** After every round, tell the engineer in the reply: what broke, which contract named correct, what the fix changed, and what re-ran green. A fix the worker made is not a decision it made — the contract decided, the worker executed, the report keeps the engineer informed. When the failure was an owed decision instead, nothing was fixed and the card is blocked.

### B3. Review and test, in separate sessions

A build that exits zero is a builder saying it is finished. Verify it, then have two other sessions look at it independently. The whole point is that they are not the builder.

#### B3a. Review — new session, different model

Create a session named `feat-<NN>-<slug>-review`, on a **different model than the one that built the feature**. A model reviewing its own output shares its own blind spots; if the builder let a bug through, the same model is likely to let it through again.

**Which model is the engineer's call, so ask.** Before the first review on a project, ask the engineer which model to use for review, and which for test. Record both answers in the `## Models` section of `context/progress-tracker.md` and in a card comment, and reuse them for every feature after that — the engineer should not have to answer twice. The tracker is the per-project source of truth: a card comment only reaches the one card that holds it, and the tick that picks up feature 08 has no reason to have seen feature 01's comment. If the engineer has not answered yet, **do not silently fall back to the builder model and call it a review**. Ask, and block the card until they answer. A same-model review is weaker, and the engineer decides whether to accept that, not the worker.

```bash
cd <project-dir> && opencode run --title "feat-<NN>-<slug>-review" --model <review-model> --auto "@selcy-check review <NN>"
```

Same prefix rule as B1: `@` here, `/selcy-check` if that is what the harness on the other end loads.

This delegates to the real skill rather than a hand-rolled review prompt, and that matters: `@selcy-check review` ranks findings by severity (blocks close, should fix, nit), **drops findings that contradict a standards file the code correctly follows** — the standards file is the contract, not the reviewer's taste — and writes the ranked findings to `context/.reviews/<feature>.md` where the engineer can read them later. A review prompt the worker invented itself carries none of that, and silently promotes the reviewer's taste over the project's contract.

The `--model` you pass is the session's model. `@selcy-check review` may spawn its own reviewer subagent on a model it picks; either way its one rule holds — never the model that wrote the code — so the engineer's choice and the skill's rule are both satisfied. When there is no subagent support it reviews inline on the session model you named, and says so in the report.

The reviewer **never edits code**. It reads the spec, reads the code on disk, and reports. This is separation of duties: the reviewer's job is to notice, the builder's job is to fix. A reviewer that fixes loses the independent perspective that made it worth spawning, and the builder never learns what it missed.

Record the review session id in the card the same way as the build session.

**Per-wave batching, when the wave had siblings.** When this feature was part of
a wave with other features that built at the same time, the review does not run
per feature. Instead, after the wave's builds and per-feature test sessions have
all drained, the worker spawns **one** review session for the whole wave, with
`@selcy-check review` invoked once per feature inside it:

```bash
cd <project-dir> && opencode run --title "feat-w<N>-review" --model <review-model> --auto \
  "@selcy-check review 01" "@selcy-check review 02" ...
```

One session, one independent reviewer, several review passes — each pass
resolves one feature, reads its own diff, and writes its own
`context/.reviews/<NN>.md`. The skill's contract is untouched: it takes one
feature per invocation, and the batching never asks it to do otherwise. Record
the wave-review session id **in every card of the wave**, not just one, so each
feature's handoff names the session that reviewed it.

Nothing else about the contract changes: different model than the builders,
read-only, no code edits, rank findings, `.reviews/` files. The batching is the
only difference, and it exists because siblings in one wave are independent by
definition — they share no module, migration, or config file, or the overlap
rule would have serialized them — so reviewing them in one session does not
entangle domains that were separate. The reason is cost, and it is not small:
across the projects run by this orchestrator, review sessions ran 87 of 322
opencode sessions and still carried under a fifth of the tokens the builds did —
per-feature sessions were being spawned and reading the same context repeatedly
when the wave's siblings could share one.

**Serial waves stay per-feature.** When the wave had exactly one feature
(concurrency 1, or the wave genuinely has a single ready feature), run B3a as
the single-feature form above. A wave of one is not batched, because there is
nothing to batch with.

#### B3b. Test — new session, different model, running `@selcy-test`

Create a session named `feat-<NN>-<slug>-test`, on the model the engineer named for test. The tester reads the spec and the code and writes the suite.

```bash
cd <project-dir> && opencode run --title "feat-<NN>-<slug>-test" --model <test-model> --auto "@selcy-test <NN>"
```

Same prefix rule as B1: `@` here, `/selcy-test` if that is what the harness on the other end loads.

**This is a real delegation now, and the reason it used not to be is fixed.**
`@selcy-test` used to scope from uncommitted changes only — `git diff` plus
untracked files — and by this point the builder has already committed, so the
working tree was clean and `@selcy-test` would correctly report nothing to
test and stop. The old answer was to hand-roll the test stage instead: a
prompt the orchestrator invented, telling the tester to "write the suite from
the spec alone." That was wrong twice over — it dropped `@selcy-test`'s own
classification and strategy discipline, and it let the orchestrator write a
prompt the skill already owns.

`@selcy-test` now scopes from the **feature's committed range** when the
working tree is clean: the feature's tag (`feat-<NN>` / `cp<NN>`) first, then
the previous tag to HEAD, then the commits since the feature went In
Progress. That fallback exists precisely because the builder commits in this
loop — the tag-based window is the correct scope, and "no uncommitted
changes" is no longer a stop.

The independence the test stage needs is preserved by the session, not by
the prompt: the tester is a separate `opencode run` on a different model, so
it never saw the builder's reasoning either way. It reads the spec and
`testing-standards.md`, and `@selcy-test` Step 4 still traces each test to a
`## Check When Done` item or a standards requirement — that discipline is
the skill's, not something the orchestrator re-derives per feature.

The tester writes tests and runs them. It does not fix the implementation when they go red — that goes back to the builder, in the build session, via B4.

#### B3c. Read all six results

Only now do you judge the feature. Read, in order:

1. The feature spec's `## Check When Done`. Every item is a claim the build must prove.
2. The builder's output. Did it address each item, or only the ones that went well?
3. The reviewer's findings. These are the items the builder and the checklist missed.
4. The tester's result. Red tests are failures, whatever the builder claimed.
5. `context/progress-tracker.md` again. Did the builder move this feature to Completed and set the next Current Goal? If it did not, the builder itself did not consider the feature done; do not override that judgment.
6. `docs/CHECK.md`, when the spec carries a `## Design Reference`. The compliance note the builder owes there names what followed the mockup, what deviated, and the reason for each deviation. **A written deviation is a finding, not a failure** — it goes into the completion metadata below so the engineer sees it at close, not after. A **missing** note while `-ref.html` exists is a different matter: the builder violated its own handoff contract, so the card goes back to B4, not closed on a guess.

**Then look backwards across the closed features, not just at this one.** Re-read `context/.reviews/` for the features already closed on this project, and compare this feature's findings against them. A finding whose substance repeats in two or more features — the same class raised under different file names, e.g. input validated in the handler instead of at the named boundary, twice — is not two findings, it is a pattern, and a pattern means either a standard the code keeps missing or a standard file that is wrong. Report it: name the finding class, name the features where it repeated, name the standards file it points at, in the reply and in the `kanban_complete` metadata, and route it to `@selcy-grill` for the engineer to adjudicate. **The worker never writes the standards file itself** — auto-writing a new standard from review findings is a worker answering an engineer's decision wearing a work-ethics costume, and editing `context/` is not this skill's to do. This recurrence check is not a replacement for `@selcy-sync`: sync reconciles standards↔spec from the contract down; recurrence points from observation up to a question. B3c's own per-feature verdict never waits on this read — it reports, and the loop keeps moving.

If every checklist item is addressed, the reviewer found nothing blocking, the suite is green, and the tracker advanced → the feature is done. Call `kanban_complete(summary=..., metadata=...)` with what changed, how it was verified, which sessions hold the evidence, what risk is still open, and the preview URL (A1 names the server; every report repeats it) plus the routes this feature touched. The dispatcher promotes the next card on the next tick.

**The completion report is a guided tour, not a receipt.** The engineer reads
`kanban_complete` to see the build, then opens the app from it — so for every
feature that touches a visible surface, the metadata carries what the engineer
needs to look, in the order they need it:

1. **Preview URL and credentials** — the URL A1 fixed, and the login repeated
   here, not only in the auth feature's own report, because this is the link
   the engineer opens from.
2. **The routes this feature touched** — already the rule above.
3. **One "what you should see" sentence**, drawn from the `## Check When Done`
   items just proven, not invented: *after login, open `/settings`; the right
   panel holds the list that was just filled*. This is the answer to the
   engineer who has the URL but not the map.
4. **The visual evidence, or its absence** — when `@selcy-check verify` ran,
   the report carries the screenshots it took per breakpoint; when it did not,
   one plain sentence says this close was a desk check, not a browser. The
   engineer must not guess the depth of the proof behind a green card.

**A checklist item the builder addressed but did not prove is not addressed.** "The builder said it works" is a claim, and this skill's own rule is that green output is a claim, not proof. When the output leaves an item genuinely unproven — a state the spec names that nobody exercised, a surface nobody opened — delegate the proof instead of accepting the claim:

```bash
cd <project-dir> && opencode run --title "feat-<NN>-<slug>-verify" --model <verify-model> --auto "@selcy-check verify <NN>"
```

Same prefix rule as B1: `@` here, `/selcy-check` if that is what the harness on the other end loads.

`@selcy-check verify` runs the real app and reports what it actually observed, per item — and when it runs, B3c's guided tour carries the screenshots it took, which for a `## Design Reference` feature are the running-app frames set next to the mockups. Use it when the desk check cannot settle an item; do not run it by default, it costs a real app boot per feature.

If an item was skipped, the reviewer found a blocking issue, a test is red, or the tracker did not advance → the feature is not done. Go to B4.

### B4. Block and report, and hand the fix back to the build session

The worker never retries a failed build blindly, never answers an owed decision, and never edits the spec to make a failure go away. First it sorts the failure into the two kinds, because they diverge:

| Kind | Test | Who acts |
| --- | --- | --- |
| **Bug** — the contract already says what correct is | The spec names the behavior, a standards file names the rule, the data model names the field. The failure disagrees with something written. | **The worker fixes it.** Resume the build session on `@selcy-debug` (below), re-run the affected check, keep going. |
| **Owed decision** — the bundle is silent | No file names the answer. The builder asked and nothing in the contract can settle it. | **The engineer answers it.** Block, surface the question verbatim, never pick the recommended option on their behalf. |

Bug fixes follow the soft cap in B2b: two rounds, the third blocks, because by then the likely cause is a contract gap rather than a bug — a human decision.

Then call `kanban_block(reason="...")` with:

- **The feature** that stopped.
- **Why**, in one of four kinds:
  - **Failed** — the build errored. Surface the error and the spec section it was working on.
  - **Owed decision** — the builder asked a question the bundle does not answer. Surface the question verbatim. Do not answer it, do not pick the recommended option on the engineer's behalf.
  - **Gate mismatch** — the builder claimed done but a `Check When Done` item is unaddressed, or the tracker did not advance. Surface which item.
  - **Review or test failure** — the reviewer found a blocking issue, or a test is red. Surface the finding verbatim, and which session produced it.
- **The exact command** to resume once the engineer has resolved it.

**Missing prototype is a block, not a guess.** If the feature spec names a
`## Design Reference` whose file does not exist (no
`design/<project>.pen`, no PNG, no `design/NN-*.md` +
`design/<project>-ref.html`), the worker does **not** let the builder invent
the screen. Block the card as a **Gate mismatch**: name the missing reference
file, and say the unblock is a validated prototype at that path (`/selcy-design`
session with the spec's screen list + `ui-context.md` tokens, per the
`design backend:` line's chosen backend — pen.dev, Open Design MCP, or the
Open Design daemon; the prototype lands in `design/` whichever backend wrote
it).
A builder that proceeds without the frame redesigns the screen from taste,
and the review stage then has nothing to compare the render against.

Then call `kanban_block(reason="...")` with the above. Do not delegate the next feature. A failed feature means the next one may be built on a broken foundation — and the parent chain means the next card will not promote anyway.

**Name the skill that resolves it.** The engineer's unblock is not just "answer the question" — for most block kinds there is a skill that settles it properly, and the engineer may not be holding the whole suite in their head when they read the block at 2am:

| Block kind | The skill that resolves it |
| --- | --- |
| **Owed decision** | `@selcy-grill`, then `@selcy-sync` — settle the decision, write it to the standards file, and catch the specs it made stale. Answering the question in chat alone loses the answer by the next chat. |
| **Failed** | `@selcy-debug`, in the build session — when the error is a bug, not a missing decision. When it is a missing decision, `@selcy-grill` instead. |
| **Gate mismatch** | `@selcy-sdd specs <feature>` — when the spec is wrong or genuinely missing an item. |
| **Review or test failure** | The fix goes to the build session on `@selcy-debug`; if the finding is a standards violation, `@selcy-implement`; if the standards file itself is wrong, `@selcy-grill` then `@selcy-sync`. |

Say the skill by name in the block reason, with the one reason it applies. Do not explain the whole suite — the engineer needs the next step, not a manual.

**Then tell the engineer, in the reply, not only in the card.** A blocked card is a request for a human decision, and the engineer is not watching the board. State the feature, the kind of block, the question or error verbatim, and the exact command to resume. A block reason written only to the card is a block the engineer finds hours later, if at all — and the question the builder asked goes unanswered while the whole run waits.

When the failure was a bug and the worker fixed it, the report stands in for the question — the engineer hears what broke, what the contract said, what the fix changed, and what re-ran green. A fix the worker made is not a decision it made: the contract decided, the worker executed, the report keeps you informed. When the failure was an owed decision, the card stays blocked and nothing was fixed.

If the failure came from review or test, name those sessions in the block reason. The engineer may want to read the reviewer's reasoning before deciding, and that reasoning is only findable if the session id is in the card.

## What this skill never does

- Never writes application code as a shortcut around the loop. It delegates; it does not build. **The one exception is a small infra fix** — a test spec, a verify script, a docs correction, a one-line config repair — where the work is genuinely small and doing it through a full build delegation costs more than it returns. When the orchestrator uses that exception it must say so in the chat it is running in: what it edited, and why it did not delegate. The report is not a request for permission and must not stop the turn waiting for confirmation; it is an audit trail, after the fact, so the engineer is never surprised by a diff whose origin they cannot see. Anything beyond genuinely small — a real feature change, a multi-file implementation, anything that would take a builder more than a few minutes — goes back to `@selcy-implement` like everything else. When unsure whether a fix is small, treat it as not small and delegate. Application source that ships to users is never in this exception; only the scaffolding around the build.
- Never edits a file under `context/`. Those are contracts. A wrong spec is a human decision.
- Never answers an owed decision. It surfaces the question and blocks.
- Never batches features. One per card, one per delegation, always.
- Never retries a failed delegation blindly. The fix loop (B2b) is not a retry: it runs only when a written contract already defines correct, and each round produces new information — the fix, the re-run check, and the report. A retry *without* new information is the same failure again and stays blocked.
- Never marks a feature complete itself. It reads the tracker; the builder writes it. `kanban_complete` is called only when the tracker says every feature is done.
- Never runs any of the contract-editing skills in its own session. The ones it delegates — `@selcy-design` (only when the spec carries a `## Design Reference` and the feature has no `design/NN-*.md` yet; never `@selcy-design full`, which is the engineer's batch call), `@selcy-implement`, `@selcy-check`, `@selcy-test`, `@selcy-debug` (bug failures, max two rounds), `@selcy-debt` (record only), `@selcy-sync` (drift pass after each wave) — run inside the delegated `opencode run` sessions, on the models it chose. The four it never runs, only names: `@selcy-sdd`, `@selcy-audit`, `@selcy-sdd change`, `@selcy-grill`. `@selcy-sdd` is the single gated exception: it fires exactly once per project, at bootstrap, when there is no `context/` bundle to read — after that the gate closes and it is named like the rest. The orchestrator delegating to itself is the loop it exists to prevent, and a worker that runs `@selcy-grill` is a worker answering an owed decision on the engineer's behalf. `@selcy-design` is the one skill with a runner choice: delegated by default, but the engineer can direct it to run in this Hermes session (B0b) because its deliverable is visual and belongs in the chat.
- Never creates a second build session for a feature that already has one (B1b: resume, never restart; B0: check the list first).
- Never lets the reviewer or the tester edit implementation code. They report; the build session fixes.
- Never lets a scout write or decide — read-only, cheapest model, findings to the card before the turn ends.
- Never deletes a session the engineer may need. Probe and smoke sessions are the engineer's signal that something ran; deleting them silently is why the engineer stops trusting the session list. Name them in the report instead.
- Never gives a time estimate for a build. A build's duration depends on the model, the provider, the feature's real size, and how many owed decisions surface, none of which the worker can see. An estimate the engineer arranges their day around and then misses is worse than no estimate. Report **state** instead — what phase the build is in, what it has written, what it is waiting on — which is verifiable and does not expire.
- Never waits on the engineer for a push credential it has already been given. When a push fails with a permission error and the engineer has already named an approved credential, use it. Sitting blocked for hours on a 403 while the approved credential sits unused is a worker waiting for permission it already has. If no credential has been approved, **then** ask — and say the push is otherwise complete.

**Three standing mechanisms, read as one system.** None of the bullets above is a matter of this worker being careful. Three independent checks make the run legible from outside it, and a tick that leaves any of the three out is the one a report should name first, because the other two are then unverified too:

1. **Every job is executed by a delegated skill, never by the worker writing its own build.** The worker routes `@selcy-implement`, `@selcy-check`, `@selcy-test`; the exception above is the one small-infra carve out, audited in the open. A worker that builds directly is choosing both the work and the report of the work.
2. **Every value the build produces has a named source in `context/`.** That is the input coverage gate — a value with no source is an owed decision, blocked, asked, never improvised. The bundle, not the worker's judgement, is what answers.
3. **Every completion claim is verified against `Check When Done`, not against green output.** Green is a claim; the checklist is the contract. B3 exists because the builder's own reading of its own diff shares its own blind spots.

None of the three is new here. They are named together because a failure in the run is almost always one of the three quietly going missing while the other two still report clean — a delegated build whose values had no source (check 2 absent), a sourced build the worker built itself (check 1 absent), a green build nobody checked item by item (check 3 absent). When this worker blocks, it says which of the three it stopped on. That is the whole report the engineer needs to decide what to do next.

## Session hygiene

The session list is the engineer's audit trail, and it becomes useless when it is full of noise. The worker keeps it readable by following five rules:

- **Title every `opencode run`, with no exceptions.** Every session this worker spawns — build, resume, review, test, verify, debug fix, *and any probe or smoke test* — gets `--title`. A session created without `--title` lands in the list as `(no title)`, and a project that accumulates them (invoice-me reached 54) becomes ungrepable and unsearchable. Probes are not exempt: a probe worth running is worth naming — `<prefix>-probe-<what>` — and a probe not worth naming is a probe not worth spawning. If a command cannot carry `--title` for some reason, that is a signal to stop and ask, not to proceed titleless.

- **One build session per feature** (B1b). **Check the session list, not just the card** — a session a previous tick never recorded is still the build session; adopt it. Past runs betrayed this as `-build2` … `-build6`, `-r1` … `-r8`: same feature, many sessions, none resumable.

- **Cleanup is conservative, always.** When a feature completes and the worker closes the card, it looks at the sessions that feature produced. Build, review, test, and verify sessions stay — they are the evidence trail, and the engineer may re-read them weeks later. Sessions that are provably empty or no-title *and* belong to a completed feature are candidates: the worker **lists them in the report and asks before deleting**, with the exact `opencode session delete <id>` commands pre-written so the engineer needs only to say yes. It never deletes silently, never deletes a session it did not create, and never deletes across a feature that is still In Progress. Evidence beats tidiness: a noisy list the engineer can clean is better than a clean list the engineer cannot audit.

- **Never delete a session you did not create.** If the project has probe sessions (`QWEN_OK`, `MIMO_OK`, smoke tests, empty sessions) the worker did not spawn, name them in the report and let the engineer decide. Deleting them removes the evidence that a probe ran at all, and the engineer who asked for the cleanup cannot tell what was removed.

- **Report the session list when it is noisy.** When a feature finishes and the project has more sessions than features, say so in the card, with the names. Cleanup is the engineer's call; noticing is the worker's.

## Where the reports go

The worker runs on a Hermes gateway the engineer also uses as a chat. A card comment is the audit record; the **reply in the chat the engineer is actually in** is the notification — because a blocked card the engineer does not see is a blocked card nobody works on, and a completed feature the engineer does not see is an invitation to ask "sampai mana?" that the tracker already answered.

**Write the report to the gateway the message arrived on.** Telegram, Discord, whichever carried the run — the worker is already running in one, and replying there is what makes it a notification instead of a log entry. This is not a new channel to configure and not a choice to make per report; it is "answer where you were asked." A card that closes silently, with the completion living only on the board, is a card whose result the engineer rediscovered by accident.

**Every report carries, when they exist:** the feature, what changed, how it was verified, the preview URL with its login credentials, the sessions that hold the evidence, and — when the card is blocked — the question or error verbatim plus the exact command to resume. Short. The engineer can read the sessions; the report is the index, not the transcript.

## When to stop the whole run, not just one card

A single feature failure blocks its card, and the parent chain stops the rest. These stop the whole run and tell the engineer to rebuild the bundle:

- `progress-tracker.md` is missing or unreadable. The orchestrator has no source of truth.
- The Current Goal names a spec file that does not exist.
- Three consecutive cards blocked at delegation before any of them produced output. That pattern means the environment, not the features, is broken.

## How to resume after a stop

The board is the state. Nothing needs re-starting:

```bash
# See what is blocked and why
hermes kanban list --status blocked
hermes kanban show <card-id>

# Once you have resolved the reason
hermes kanban unblock <card-id>
```

`unblock` returns the card to `ready`, and the dispatcher picks it up on the next tick. The worker reads the tracker first, so it resumes wherever the loop stopped.

If the bundle itself was wrong, fix `context/`, run `@selcy-sync` to detect drift, regenerate specs with `@selcy-sdd specs <feature>` if needed, then unblock.

## Portability

Any Agent Skills client on macOS, Linux, Windows. `opencode` and `git` are the required CLIs. Shell snippets are POSIX reference; on Windows run them through the agent's cross platform shell. The delegation command is the only shell call that must work exactly; substitute the equivalent non-interactive invocation for your builder if it is not opencode.

The delegation pins its working directory with `cd <project-dir> && …` because `opencode run` carries no working-directory flag on the builds this skill was written against — a client whose `opencode run` does carry one may substitute it, but the pin must happen, and the Prerequisites probe is where the chosen form is proven to run before the loop depends on it. A delegation form that parses and a delegation form that runs are two different claims; only the second is safe to build a loop on. The loop also assumes the project is a git repository — a project that is not one runs degraded, and the Prerequisites gate above is where that degradation is acknowledged rather than discovered mid-loop.

The kanban half of this skill is Hermes-specific. On a client without kanban, run Phase A as a plain list and Phase B as a loop in a single long chat; the delegation and verification contract above is unchanged.

## Scheduling: the dependency graph, waves, and parallel execution

The feature list is a **DAG**, not a queue. Features that do not depend on each
other can and should be built at the same time; the executor is a wave-based
scheduler with a fan-out/fan-in shape.

This section applies to **both** execution modes:

- **Kanban mode (autopilot):** cards carry multiple parents; the dispatcher
  promotes a card when *all* its parents are done. One worker per card, so a
  wave of three ready cards becomes three concurrent workers automatically.
- **Hybrid mode (one long chat, no board):** the orchestrator runs Phase A as
  a plain list and Phase B as a loop in the chat, exactly as the Portability
  rule above says. The wave logic is unchanged: at the start of each wave the
  orchestrator lists the ready features, starts one `opencode run` per feature
  up to the concurrency limit (below), waits for the wave to drain (or a
  block), runs fan-in, then computes the next wave from the tracker. Hybrid is
  not a lesser mode — it is the same contract without the dispatcher. One
  project was run this way, which is why no kanban board was created even
  though the loop itself ran.

**The mode changes where the loop runs, never what the delegation says.** This is
the rule that project broke. In hybrid mode it is tempting to write the build
prompt yourself — a long paraphrase of the spec, a checklist, some advice —
and hand that to `opencode run` instead of the skill command. That is
forbidden in **both** modes. The delegation is always
`opencode run --auto "@selcy-implement <NN>"` and nothing more, because the
value is in what the skill does that a hand prompt cannot: `@selcy-implement`
runs the **input coverage gate** — it enumerates every value the build must
produce and stops on any value with no named source in the bundle — which a
prompt the orchestrator invented has no equivalent for. A hand prompt in
hybrid mode is a worker quietly removing the gate that makes unattended
builds safe.

The same holds for the review and test stages: they run in
**separate `opencode run` sessions that carry the skill command**
(`@selcy-check review`, and the test stage below), not as something the
orchestrator improvises inline in its own chat. The orchestrator's own
session never hosts the review; a review that lives in the orchestrator's
chat is a review that inherits the orchestrator's blind spots instead of the
builder's — same failure, different session.

**Wave review sessions are not an exception to that rule — they are the same
rule applied to a batch.** The wave's review is still a delegated
`opencode run` carrying `@selcy-check review` per feature, one independent
session on a different model. Which features belong to the wave, and how the
worker recognizes one, is spelled out under [Scheduling](#scheduling-the-dependency-graph-waves-and-parallel-execution):
siblings in a wave are independent by construction, which is exactly what
makes one session for them safe.

### What an edge means

An edge `A → B` (B `Depends-On: A`) means **B does not start until A is
verified and merged**. The orchestrator never adds an edge by itself: only the
specs' `## Depends-On` sections and the overlap rule below create edges. A
feature with `Depends-On: none` is eligible from wave 1.

**Overlap makes features serial regardless of the spec.** Two features that
name the same module, migration, or config file in their `## Named services
and surfaces` must not run in parallel even when their specs say nothing about
each other — the fan-in would have to merge two diffs over the same files.
`@selcy-sdd` detects these at planning time and writes an edge or an explicit
disjoint-files confirmation; if one slipped through, the worker detects it at
delegation time (both features name the same module) and serializes them,
saying why. Shared resources: database migrations, lockfiles, route files, and
any module both specs name — always serial.

### Waves

A **wave** is the set of features whose dependencies are all satisfied at the
same time (topological order grouped by "when their dependencies are met").
Wave 1 contains every feature with `Depends-On: none`. Wave 2 contains the
features whose dependencies are all in wave 1. And so on. The critical path
(the longest chain) determines the minimum number of waves; everything off
that chain is free parallelism.

### Concurrency limit: 2 default, more only if the engineer says so

The concurrency limit is how many builds are allowed to be in flight at once.
Default is **2** — two features at a time when the wave has that many ready.
The orchestrator asks once per project, at bootstrap:

> Mode paralel: mau berapa build jalan bersamaan? (default 2)
> a. 1 — serial, satu per satu (paling aman, paling lambat)
> b. 2 (default — dua build bersamaan di worktree terpisah)
> c. 3 (maksimal yang pernah dipakai — kebanyakan provider rate-limit di atas
>    itu)
> d. Semua yang siap di gelombang ini (tidak dibatasi — risiko rate-limit
>    ditanggung project)

The engineer picks; the orchestrator records the answer in the card/tracker
and reuses it. If the engineer does not answer, **2 is used silently** —
never more, never less. Setting it higher than the number of ready features in
the wave changes nothing; it is a cap, not a target. A rate-limit failure
during a parallel wave blocks *that card* (B4) and the others keep running; it
is not a reason to lower the limit for the project.

**Why 2, not 1.** The default exists because measurement showed where the time
goes: across the projects run by this orchestrator, build sessions carried 83%
of the input tokens and review plus test carried 17%, and every project ran
serial — concurrency 1 — even when its DAG had independent features ready in
the same wave. Serial was leaving the free parallelism on the table. The wave
machinery (worktrees, disjoint-files rule, fan-in) already makes parallel
safe; the concurrency limit was the one dial still set to cost wall-clock
time. Two is deliberately modest: it halves the critical path on a typical
project without approaching provider rate limits, and the engineer can still
answer `a` and go fully serial.

### Fan-out and fan-in

**Fan-out** = one wave start: one `opencode run` per ready feature, each in
its own **git worktree** (`git worktree add ../wt-<NN> -b feat/<NN> main`).
Parallel builds never share a working directory — the overlap rule exists
precisely because two builders in one working tree is a conflict before it is
a merge.

**Fan-in** = after a wave drains: merge each feature branch into `main`
(`git merge --no-ff feat/<NN>`), one at a time; any conflict is a block (B4)
with the two features named, never a silent resolve. Fan-in is the gate the
next wave waits on: a feature is only "done for scheduling" after it is
verified **and merged**. If a feature in the wave blocked, its dependents stay
blocked — but the rest of the wave can still fan in and the next wave starts
without the blocked branch.

In hybrid mode the orchestrator does this directly in the chat: list ready →
start N background `opencode run` → `process(poll)` each → merge → next wave.
In kanban mode the worker does the same thing per card; the concurrency limit
is enforced by the orchestrator spawning at most that many cards into `ready`
per wave, not by the dispatcher.
