# Local Android emulator screenshots

For a slide/demo author, start with the [self-contained handoff](HANDOFF.md) and [requirement-to-evidence matrix](ACCEPTANCE_MATRIX.md). Small copied evaluation CSVs are in [data](data/); the complete reproducible dataset and method remain under `eval/results/` and [evaluation.md](../evaluation.md).

These images show disposable data in the isolated `demo-focusnflow` Firebase Local Emulator Suite on Android `emulator-5554` and, for the two-device captures, `emulator-5556`. The orange **EMULATOR DEMO** banner identifies this mode. They are not live Firebase deployment, verified GSU room inventory, push delivery, or simultaneous physical-device evidence. No account passwords, tokens or private documents are included.

| Image | Observed state |
| --- | --- |
| [room-availability-emulator.png](room-availability-emulator.png) | Student check-in changed the illustrative lounge to Available with one occupant; an older report is Stale. Captured from the `02f69d0` APK. |
| [group-session-message-emulator.png](group-session-message-emulator.png) | Second member's accepted session and the soft-deleted message placeholder; the long group title fits above its action toolbar. Captured from the `02f69d0` APK. |
| [common-availability-emulator.png](common-availability-emulator.png) | Three recurring one-hour windows after both members selected Monday afternoon. Captured from the `02f69d0` APK. |
| [smart-plan-emulator.png](smart-plan-emulator.png) | The planner scheduled the demo task after future availability was added; the screen showed zero unscheduled work. The earlier past-only availability case left the task unscheduled. Captured from the `02f69d0` APK with the corrected callable running locally. |
| [private-file-emulator.png](private-file-emulator.png) | A disposable account uploaded and downloaded a public demo PNG through the Android UI using the integrated local Storage emulator. Captured from the `b9a579a` port-8083 APK; the file contains no private study material. |
| [offline-message-emulator.png](offline-message-emulator.png) | The queued message remained visible after an offline app restart and was visible after reconnection. Captured from the `b9a579a` port-8083 APK. The image alone does not prove offline persistence; [READINESS.md](../READINESS.md) records the network and server checks. |

The group screenshot uses a deliberately long demo group name to check the revised two-row header. See [READINESS.md](../READINESS.md) for exact code, test and service limitations.

Two-device captures and the fresh public APK clean-install screenshot are linked from [HANDOFF.md](HANDOFF.md#two-device-local-emulator-observation-december-8). They show local emulation, not physical-device or live deployment behavior.
