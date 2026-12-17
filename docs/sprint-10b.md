# Sprint 10B · Visual profile editor

Run `lts-research ui` or `python -m lts_research ui` from the [installed environment](sprint-10a.md). Open the private address printed by the command in a modern browser. Keep the link private. The server stops with Ctrl+C. A restart needs the new link. To use disposable settings run `python -m lts_research --config-dir .cache/demo ui`. Local preferences follow the CLI's settings directory. The light or dark theme is specific to the browser origin. A fixed --port allows the browser to reuse that preference.

## Configure a profile

1. Open Profiles. Select Quick research, Deep research or Formalization. New profile starts without grants.
2. Select sources and the online access switch. Order compatible providers under Provider order. Move a provider with its arrow buttons or remove its route. A selected service can remain ineligible.
3. Enable only the operations and method guides required under Roles & skills. Removing a role clears its grants. Expand Role permissions to see each primary route. Eligibility is a permission preview. No service is contacted.
4. Choose storage, output and performance under Preferences. Read-only or disabled history stops learning. Local Lean is off in every template. A saved request needs an assigned role and remains blocked in this build.
5. Save as a named personal copy. Save changes updates a personal revision. Concurrent edits are rejected. Reload and compare before retrying. Editing is separate from selecting settings for a run. Use `lts-research profile list` and `lts-research profile show ID` to confirm.

## Scope and evidence

[Local browser decision](decisions/0003-local-editor.md). A failed authorization must never open the settings store. HTTP tests cover rejected origins, host, session, oversized input and stale edits. The installed package smoke test fetches every static asset. A fresh Edge session tested provider priority, network denial, skills, history, blocked Lean, empty profiles, three templates and a personal copy after a server restart. The browser test checks for requests outside the private origin. No model or provider requests, added schema tokens or agent prompt tokens.

On Windows 11 ARM64 with Edge 159 the first 100-entry run took 148 ms median and 186 ms p95 including automated locator polling and two animation frames. The reproducible test in [browser_check.py](../tools/browser_check.py) starts at selection and stops two frames after the corresponding access preview is ready. This removes driver polling time. It took 57.2 ms median and 63.5 ms p95 with five warmups and 100 measured selections. Both passed the 200 ms target. The CLI has no equivalent rendering step.

Run `python tools/browser_check.py --channel msedge --measure` with Playwright 1.58.0 in a separate test environment. Use --channel chrome on Linux. Add --screenshots .cache/ui-shots for local synthetic captures. Browser tests never load an existing browser profile. Uninstall or revert the editor without changing the existing CLI data format.

During review a delayed selection could lose edits made against the previous screen. The editor now locks its controls until the load finishes and restores the picker on failure. A browser test deliberately holds the response while clicking the old switch. The corrected build measured 63.8 ms p95 with the same 100-entry population.
