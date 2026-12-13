# AI Usage Log

FocusNFlow used OpenAI Codex and Anthropic Claude as development assistants. Their contributions were substantial and spanned implementation, debugging, tests, documentation, and demo preparation. The team is responsible for reviewing and explaining the final work.

- **Proposal and foundation:** Claude assisted Swamireddy with the proposal, wireframes, and implementation of authentication, the planner, timer, security rules, and evaluation. Codex assisted Gowtham with the Flutter foundation and Firebase campus integration.
- **Implementation:** Codex assisted with campus groups, rooms, sessions, private files, account cleanup, notifications, and planner boundary cases. Claude assisted with notification cutover safeguards and a concurrent-join test.
- **Review and corrections:** Testing identified incorrect AI-generated assumptions and tests, including a prerequisite assertion and an initial explanation for a macOS emulator failure. These were investigated and corrected; unfavorable synthetic evaluation results were retained.
- **Verification and demo:** The team used automated tests, CI, Firebase emulators, and Android emulator walkthroughs as recorded in project evidence. Codex also assisted with the local group-dialog fix and rehearsal. That fix passed 24 local Flutter tests and six consecutive group-creation attempts, but is not committed or tested in GitHub CI.

Emulator and synthetic results do not establish live Firebase Functions, Storage, notification delivery, or production performance. Individual team members should review and explain their own contributions and the evidence before submission.
