# Final submission and presentation checklist (graduate track)

Source of truth: the [project page and graduate rubric](https://codd.cs.gsu.edu/~lhenry23/mad/Projects/Project2/fa/v2/index.html), [final submission instructions](https://codd.cs.gsu.edu/~lhenry23/mad/Projects/Project2/fa/v2/Additional_Requirements.html), [demo guidelines](https://codd.cs.gsu.edu/~lhenry23/mad/Projects/Project2/fa/v2/mustRead.html), [required questions](https://codd.cs.gsu.edu/~lhenry23/mad/Projects/Project2/fa/v2/Presentation_Questions.html), and [team instructions](https://codd.cs.gsu.edu/~lhenry23/mad/Projects/Project2/fa/v2/Special_Project_Instructions.html). Checked against those pages on December 6, 2026. This is an evidence checklist, not a claim of completion. See [READINESS.md](READINESS.md) and [REQUIREMENTS.md](REQUIREMENTS.md) for the code and live-verification status.

## Deadline and four accessible artifacts

**December 13, 2026, 11:59 PM** is the final deadline stated by the course. Submit **two separate iCollege entries**: (1) the GitHub repository URL and (2) the direct presentation video URL. The repository must contain the PowerPoint deck and tested APK, or its README must link directly to them. All four artifacts must open for the grader; files uploaded without both URL entries do not complete the submission.

| Item | Exact acceptance check | Current evidence / action |
| --- | --- | --- |
| GitHub repository | Grader can open the app, case-study README, architecture/security notes, run/test instructions, AI transparency log, and attributable team history. | Repository and documentation exist. Verify signed-out access and final commit/PR history. |
| Video | Direct YouTube or Google Drive link; 20–25 minutes; playable without permission request. | **Missing.** Record both presenters and verify signed-out playback. |
| PowerPoint deck | In repository or directly linked in README; question IDs, names, evidence, code excerpts, diagrams, tests, and limitations. | **Missing.** Create and check access. |
| Tested APK | Installable APK in GitHub Release, identified repository location, or directly linked in README; Android/Flutter environment, install steps, permitted demo-account instructions. | [Emulator-only prerelease APK](https://github.com/SwamireddyA/focusnflow/releases/download/emulator-demo-2026-12-08/app-release.apk) from `02f69d0` passed all five CI jobs and signature verification. A signed-out command-line download matched its expected hash on December 8. A copy re-signed to match the existing Android API 37 AVD installed without data loss, and authenticated local workflows were observed. The raw CI-signed asset needs a clean AVD or matching certificate and all four local emulators with Firestore on port 8082. The raw asset was clean-installed and launched to sign-in on emulator-5556; its authenticated walkthrough remains unverified. It does not operate as a live Firebase build. |

Test all four links from a signed-out browser or approved grader account. Use synthetic/permitted demo data, never credentials or private records. Do not present local build output as a published downloadable APK.

## Recording plan: 20–25 minutes, both presenters

The official section times are guides and overlap at their maximums; rehearse to fit the total. Every member presents and explains personal work.

| Section | Guide | Required content |
| --- | --- | --- |
| Opening | 1–2 min | FocusNFlow, graduate track, Swamireddy Ailuri and Gowtham Revanur, intended users/problem, proposal commitments, each person's ownership and question IDs. |
| Requirements/design | 3–5 min | Initial wireframe versus final screens, navigation, architecture/UML, data model, design decisions. |
| Working app | 7–10 min | Actual complete normal workflow, edge/failure case, Must-Solve Challenges and required Firebase services. Static screenshots alone do not suffice. |
| Featured AI | 3–5 min | Inputs/outputs, deadline-first or other credible baseline, fixed evaluation/reproducible scenarios, named metrics/results, unfavorable case, privacy and fallback; Master's feature and challenge. |
| Code/testing | 4–5 min | Short readable excerpts, data flow/trust boundary, normal/boundary/failure evidence, unverified claims. |
| Individual evidence/reflection | 2–3 min | Each person's owned contribution and lifecycle question, limitations, lessons, next concrete check. |

Capture presenters, slides, and working app with clear audio and readable code/diagrams. The prescribed video title pattern is `[Selected Project]_[Team Name]_[Final Demo]`. Setup pauses may be edited, but live explanation and personal contribution must remain. Give deck/APK consistent team names. Check that the recording length, audio, and all links work before submitting.

## Mandatory FocusNFlow graduate questions

Display each ID on a slide, name one primary presenter, and answer during the relevant live demo. Show the working behavior, code or diagram, attributable GitHub link, reproducible result, conclusion, and limitation. Record the eventual slide and video timestamp in the table. The assigned presenter explains it personally. Both members must additionally answer **at least one distinct owned graduate lifecycle question (GR-01–GR-09)**; a teammate's answer does not count.

| ID | Official question / evidence to prepare | Presenter / slide / timestamp |
| --- | --- | --- |
| **FOC-G1** | Evaluate personalized scheduling against a heuristic baseline on **feasibility, deadline risk, workload balance, and missing or conflicting constraints**. Show fixed inputs, metric definitions, actual results, poor cases, and fallback. | Swamireddy (subject to personal review); slide: ___; timestamp: ___. |
| **FOC-G2** | Defend difficulty and recovery assumptions as **non-medical estimates**, then show the optimizer's response to conflicting deadlines and recovery needs. | Swamireddy (subject to personal review); slide: ___; timestamp: ___. |
| GR-07 testing | Trace an issue/commit/PR, behavior, test, and limitation. | Swamireddy (subject to personal review); slide: ___; timestamp: ___. |
| GR-03 Firebase/reliability | Explain Firebase architecture, deployment boundary, reliability and evidence. | Gowtham (subject to personal review); slide: ___; timestamp: ___. |

The [question bank](https://codd.cs.gsu.edu/~lhenry23/mad/Projects/Project2/fa/v2/Presentation_Questions.html#graduate) lists GR-01 research/scope, GR-02 architecture/scale, GR-03 Firebase/reliability, GR-04 AI evaluation, GR-05 critical AI-tool use, GR-06 innovation, GR-07 testing, GR-08 collaboration/review, and GR-09 final demo/reflection. Name the actual primary presenter, owned evidence, slide, and timestamp before recording. Allow roughly 3–5 minutes per FOC question and 1–3 minutes per owned GR question within the total. Do not substitute an undergraduate FOC-U answer for FOC-G1 or FOC-G2.

## What the graduate rubric awards (100 points)

The rubric's **90–100% full-credit band** requires complete and accurate work, independent explanation, linked reproducible evidence, and the category-specific depth below. Scores are assessed by the grader, not guaranteed by this checklist. The other bands are 75–89% proficient, 50–74% developing, and 0–49% insufficient. Bonus up to 10 points can reward verified extra work, but cannot replace requirements.

| Category | Points | Full-credit evidence to prepare |
| --- | ---: | --- |
| Research and problem framing | 10 | Evidence-backed prior art, explicit student problem, justified scope, measurable research/application questions and exclusions. |
| Advanced conceptual understanding | 10 | Each member independently defends architecture, state, trust boundaries, algorithm, alternatives and trade-offs, separating observed measurements from assumptions. |
| Architecture, Firebase and scalability | 15 | Layered use of all required services, least-privilege rules, idempotent server logic, offline/concurrency recovery tested, latency/cost measured or bounded. |
| Featured AI plus Master's AI feature | 20 | End-to-end in app, input/output contract, credible baseline, fixed reproducible evaluation, named metrics, error analysis, uncertainty/fallback, privacy and graduate extension. |
| Creativity and Master's challenge | 15 | Substantial topic-specific solution with justified approach, simpler comparison, stress/edge cases, explicit limitations and ethical/safety assumptions. |
| Application, testing and reliability | 15 | Unit/widget/integration/adversarial evidence, reproducible CI, honest performance, crash and failure reporting. |
| AI ethics, transparency and ownership | 5 | Complete dated AI usage log, tool/model or non-AI comparison, licensing/privacy/bias/failure analysis; both members verify and defend decisions. |
| Engagement and collaboration | 5 | Balanced sustained work, attributable issues/commits/reviews/decisions and visible improvements from review. |
| Presentation, communication and reflection | 5 | Professional evidence-led demo connected to problem/research; each member owns a section, states precise limitations and next experiment. |

## Required technical evidence during the demo

The [project page](https://codd.cs.gsu.edu/~lhenry23/mad/Projects/Project2/fa/v2/index.html#firebase) requires all eight core Firebase services and Featured AI Logic to work in the demonstration. App Check is optional stretch. The course allows real application or simulated service state, and accepts console/emulator evidence where appropriate; disclose what is simulated and what has not been deployed. Do not equate passing unit tests with service behavior.

| Service | Evidence called for by the assignment | Current live evidence gap |
| --- | --- | --- |
| Authentication | Email/password, at least one social provider, roles, password reset. | Email/Password and Google enabled; Android signing fingerprints registered. Disposable local Auth accounts completed an Android workflow; live providers and password reset not observed. |
| Firestore | Realtime documented schema, composite indexes, least-privilege security rules. | Default `nam5` database created, rules/indexes deployed, composite indexes READY; sequential two-account local-emulator flow observed, live multi-account flow not verified. |
| Storage | Image/media upload and download, rules, upload progress UI. | Emulator rules tests and one Android local-emulator PNG upload/download with matching hashes and second-account denial observed; progress and live service not observed. |
| Messaging | FCM push topics, deep links, in-app alerts. | Actual push/deep link and retry behavior not verified. |
| Functions | At least two Firestore-triggered serverless functions. | Python and emulator group transaction tests exist; Functions require Blaze, which the owner declined for now. No deployed trigger effects observed. |
| Remote Config | Runtime flag/seasonal theme and live toggle. | Published template version 1 has `planner_mode=optimizer`; client fetch and changed live toggle not demonstrated. |
| Analytics | Custom events and funnel **visible on Analytics dashboard during demo**. | No dashboard evidence. |
| Crashlytics | Forced test crash **captured and symbolicated/deobfuscated in console**. | No console evidence. |
| Featured AI | Bounded explainable study plan, baseline, reproducible named metrics, changed live input, failure/privacy/fallback. | Synthetic evaluation documented; demonstrate actual app behavior and state limits. |

For the FocusNFlow core, demonstrate campus authentication and permissions, room capacity/amenities/fresh versus stale or unknown occupancy, group join/leave/capacity/owner removal, member-only ordered messages including offline/deleted states, session propose/accept/revise/conflict and affected alerts, and a server-authoritative shared timer across reconnect. The Master's feature personalizes scheduling/resources using syllabi, deadlines and learning patterns; the challenge handles deadlines, prerequisites, availability, difficulty and recovery, comparing against a heuristic baseline on feasibility, workload balance and deadline risk. Treat difficulty/recovery as non-medical assumptions. Current implementation and gaps are tracked in [REQUIREMENTS.md](REQUIREMENTS.md).

For each Must-Solve Challenge, link a measurable acceptance criterion, a decision record comparing two approaches, normal and failure/boundary behavior (plus concurrency/permission/network/restoration when relevant), automated or repeatable test, code/commit/PR, console or emulator evidence, and demo timestamp. Each member must defend work personally and handle a changed input or what-if case. Keep the AI log dated with tool, prompt/material, attribution, accepted/changed/rejected output, verification and learning; use synthetic or de-identified records and disclose mocks. The repository's case-study README should state audience, constraints, scope, one measured outcome, architecture/feature map, setup, limitations, team contributions and a post-release backlog.

## Final gate before declaring submission ready

- [ ] Authenticated app workflows and required Firebase behaviors observed in the documented environment; failures and unknowns disclosed.
- [ ] FOC-G1 and FOC-G2 shown with fixed reproducible evidence and truthful adverse results.
- [ ] Swamireddy and Gowtham each assigned and personally explain an owned GR question with attributable evidence.
- [ ] Slide deck and video recorded, checked for length and quality, linked in README, and accessible to grader.
- [ ] Exact tested APK downloadable, installable, and workflow verified in the documented environment; signing and demo account limitations stated.
- [ ] Both iCollege URL entries submitted; repo, deck, APK and video opened from signed-out or approved grader context.

As of December 8, these gates are **not all met**. Five CI jobs passed on `d8c8ff6` (run `48045880910`); a later commit needs its own CI. The public 8082 APK was clean-installed and opened to sign-in; its authenticated workflow is unverified. Selected two-device behavior was observed in local emulators; races on devices, timer drift, and live Analytics/Remote Config/FCM/Crashlytics remain open. See the [evidence handoff](evidence/HANDOFF.md). The deck, video and both iCollege URL entries remain open. Spark blocks live Functions and Storage under the owner’s no-paid decision.

**December 9 code update:** bounded notification reconciliation was added and locally tested; it is not deployed or proven to deliver FCM. The local integrated account-deletion case, previously reported as a worker connection reset, now passes: all three full-stack cases pass through `scripts/run_local_fullstack_macos.sh`. The reset was a macOS Objective-C `fork()` abort in the gunicorn worker that functions-framework starts, not a Python 3.14 fault and not a product defect; it reproduces on Python 3.11 and 3.14 alike and disappears on a non-forking server. Do not present this as live Functions or FCM evidence. Verify exact-head CI and review [the evidence handoff](evidence/HANDOFF.md) before presenting. Slides, video timestamps and both iCollege entries remain open.
