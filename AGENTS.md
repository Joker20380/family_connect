# Family Connect — session entry point

Before starting work, read `docs/STATUS.md` and the **current-priority section** of
`docs/PLAN.md`, then the selected task ID, its dependencies and completion gate.
Use `docs/README.md` to locate only the relevant runbook/source/evidence. STATUS and
PLAN are the current state and queue; `*.history-*.md`, implementation logs and
dated release checkpoints are historical evidence, not simultaneous active NEXTs.
A queued task is not permission to start it automatically after the selected task.

## Documentation routing

Always read:

- `docs/STATUS.md`
- current-priority section of `docs/PLAN.md` (`Current engineering priority / Текущий critical path`)
- the selected PLAN task and its applicable gates; read history only to resolve a
  specific question or contradiction, not the entire checkpoint feed

Additional documents only for the area being touched:

- restricted WebRTC / 5N: `docs/architecture.md`, relevant current sections of
  `docs/reticulum/HOME_GATEWAY_DESIGN.md`; read `docs/legal/DEPENDENCY_LICENSE_AUDIT.md`
  only for dependency/source reuse.
- Android transport: relevant Android code-map and client docs.
- fleet: fleet docs.
- release: release runbook.

Do not require reading historical release reports, implementation logs, or unrelated
platform docs for every task.

Work in this repository, not the neighbouring microtrader project. Open new sessions
with this directory as the project root so these instructions are loaded.
User instructions take precedence. Continue authorized work; do not ask again merely
because a runbook describes a deployment step. Respect actual sandbox permissions.

## Development storage and cleanup

Owner instruction,2026-12-13: every Family Connect task must record free bytes/inodes
before and after work on the actual root/LinuxData filesystems, remove its own verified
reproducible temporary files, and reuse shared SDK/base images instead of full per-task
copies. Report storage growth exceeding1GiB, with retained-object reasons and explicit
retirement conditions. Preserve UNKNOWN, pins and required recovery chains; never delete
them just to pass capacity admission. `scripts/development_storage_audit.py` is read-only
inventory, not cleanup authorization. No automatic cleanup daemon or age-only deletion.

Owner instruction,2026-12-04: minimize local storage and keep large Family Connect
development data on LinuxData, not the system filesystem. Use
`/mnt/data/family-connect-work` for new scratch/build/test storage and the existing
LinuxData repository for source. See `docs/development-storage.md`.

- Check free bytes/inodes and budget peak copy/build/reservation space before large work.
- Confirm LinuxData is actually mounted before creating large files; never fall back to the
  underlying system-disk mountpoint when the data filesystem is unavailable.
- Reuse a maintained SDK/toolchain and bounded caches; do not clone them for every experiment.
- When a replacement is verified, remove superseded regenerable intermediates and unused
  temporary copies. Finish each task with a cleanup/retention summary, not another full archive.
- Keep an emulator/VM only for a named active need, with a retirement condition. Retain compact
  reports, source/artifact hashes and required original failures instead of every old machine.
- Never infer that Git backs up keys, vaults, databases, uncommitted changes or ignored state.
  Preserve these, current release/rollback artifacts, active backing chains and unresolved evidence.
- Check process/mount/backing references before removal. Do not blanket-prune Docker, worktrees,
  `.cache`, `state-client-build`, private evidence or another project's files.
- Relocation is copy, content/metadata verification, path switch, then removal of the old copy;
  preserve effective paths or explicitly repair their bindings. Do not move a live database blindly.
- No automatic age-only deletion of state, or unbounded background cleanup job, is authorized.

## Commit and push policy

Owner instruction,2026-10-24: commit and push every completed logical change
immediately, including its source, tests and documentation. Do not accumulate
finished work locally until the end of a long session. This is standing permission
to commit and push; do not ask again for each step. A later explicit local-only or
no-push instruction takes precedence. A development pause still allows a separately
requested source checkpoint; it does not resume implementation.

Before committing, inspect the staged diff and check for secrets, private user data
and accidental build output. Keep state directories, source capsules, raw private
evidence, keys/profiles, product databases, backups and release-signing secrets out
of Git. Preserve them locally; never force-add ignored files to satisfy "everything".
Commit safe sources/tests/docs and sanitized manifests/checksums, not private state.

Use the existing agreed branch/upstream and ordinary non-force pushes. Preserve
other work; never reset/clean or rewrite published history to make a push succeed.
Label incomplete work as a checkpoint, not a release or acceptance PASS. A source
push does not authorize deployment, release tags, public installers/catalog changes
or server policy changes. Verify the remote branch SHA after pushing and report the
commit and outcome. If authentication/network or a divergent remote blocks pushing,
retain the local commit and report the exact blocker; do not claim it was pushed.

After every version change, update documentation in the same task: STATUS, PLAN,
the dated release report, and applicable RU/EN guides/download links/checksums.
Distinguish built, installed, publicly distributed and invitation-page versions;
verify public artifacts before documenting rollout as complete.

At the start, check git status and the latest deployment/release result. Preserve
uncommitted work. Do not assume a build is installed or a commit is deployed. Before
ending, update STATUS (including any unfinished work), PLAN and the dated release
report with exact versions, tests, rollout/rollback paths and remaining checks.

Authorized Family Connect gateway host: `185.251.89.19:/opt/apps/family_connect`.
Owner confirmation, 2026-11-24: current NL1 `185.10.158.212:/opt/apps/family_connect`
and NL2 `185.10.158.196:/opt/apps/family_connect` are authorized for HA-02 checks and
isolated recovery without changes to working services. Use existing strict SSH pins.
`186.246.45.246` is retired; do not contact it. `186.246.51.201` remains excluded.
Owner continuation, 2026-11-25: "делай все что надо. все разрешения у тебя есть" authorizes
the selected HA-02 participant installation and bounded operational work on OWNER/RU/NL1/NL2,
with checked prestate, rollback and documentation. This supersedes the earlier read-only NL
scope for this task, not missing technical access, key custody or acceptance requirements.
Do not expand to HA-03 production database cutover, disable paid-watch/deny enforcement, erase
uncertain operations or treat this as independent approval of a checkpoint not yet captured.
Never operate neighbouring MicroTrader services. Client
private keys/profiles, product DB, backups and release signing secrets stay out of Git,
CI and command output. Public anchors and signed catalogs may be committed.

Release key: local `state-client-build/update-signing/ed25519.key`, never CI/server.
Use `scripts/sign_update.py` only after release assets have passed platform CI and
have been downloaded and checked. Update sequence must increase; never replace an
already published version/tag with different binaries.

Choose checks by the changed risk and mandatory gate, starting with relevant tests.
Do not rerun the entire historical suite after every small change without a concrete
reason. Keep full/release gates where required; this rule does not authorize hiding
mandatory tests. For documentation-only tasks, verify content, links and whitespace.

Python checks: `python -m pytest -q` using control and identity lockfiles and the
relevant test selection. TestClient
may stall in the local sandbox; request the normal outside-sandbox test execution if
that known restriction recurs. Linux layout check needs a display/Xvfb. Windows UI
must pass Windows CI; a Linux cross-build alone is not a runtime validation.

Do not enable subagents unless the user explicitly requests delegation.

Android emulators on the owner's laptop must use NVIDIA hardware rendering
(`-gpu host`, PRIME offload) and KVM (`-accel on`), never SwiftShader/software or
automatic renderer fallback. Verify the guest's actual GLES renderer before tests;
stop on a missing/non-NVIDIA renderer. Run only one emulator at a time, including
across containers, using the shared qualification lock. Do not launch parallel AVDs
to shorten wall-clock qualification; GPU rendering does not eliminate guest CPU load.

Linux frontend is GTK 4/libadwaita from 0.2.7, not Tk. System Python must provide GI
and Gtk 4.8+/Adw 1.2+. Run GUI checks with dbus-run-session and Xvfb; headless CI uses
GSK_RENDERER=cairo, GTK_A11Y=none only in CI. Never set those for the installed app.
Keep the six-file Linux archive compatible with existing updaters. Never publish before
rendering and interaction checks; preserve immutable releases and offline signing.

Windows0.2.13+ releases use the independent signed `updates/windows.json` catalog.
After accepted native CI and artifact verification, publish the immutable Windows
installer and sign this catalog offline with `scripts/sign_update.py --platform windows`
and an increasing sequence. Update the Windows catalog with every Windows version;
do not leave a newer public installer invisible to Check for updates. Preserve the
legacy Linux/shared `updates/pilot.json`; Windows0.2.12 and earlier need one manual transition.
