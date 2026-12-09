# Install Clodia on macOS

Clodia is built from source on your Mac. No Apple Developer account is
involved: a locally built app carries no quarantine attribute, so Gatekeeper
opens it without warnings (clodia-platform#756, ADR 0001 §13). A turnkey
install is available as a professional service.

## From the .dmg (recommended)

Each release of clodia-personal carries `ClodiaPersonal-<version>-arm64.dmg`, for Apple
silicon (ADR 0002 §12). It is self-contained: the backends, their Python, uv and
Node are inside the app, and nothing else needs to be installed.

1. Open the .dmg and drag **Clodia Personal** to **Applications**.
2. The first time, macOS says it cannot verify the developer: the app is signed
   ad hoc (or with your local certificate when built by you), not by Apple. Open
   **System Settings → Privacy & Security** and click **Open Anyway**, or run
   `xattr -dr com.apple.quarantine "/Applications/Clodia Personal.app"` once.
3. Clodia Personal starts empty, with no rooms and no packs. It keeps its data in
   `~/Library/Application Support/Clodia Personal` and each room's files in
   `~/Clodia/<room>`. Its front door is `127.0.0.1:7952`.

Clodia Personal is a separate app from the old Clodia.app. Each has its own bundle
identifier (`io.github.r-clodia.clodia-personal`), data and log folders, port and
single-instance lock. The two run side by side, so the old app does not need to be closed.

To build the .dmg yourself:

```sh
bash packaging/macos/build-dmg.sh --smoke     # → dist/ClodiaPersonal-<version>-arm64.dmg
```

It needs the tools below plus `uv`. `CLODIA_SIGN_IDENTITY` selects a local
signing certificate; without it the app is signed ad hoc. `--smoke` starts the
bundled gateway and orchestrator and checks their `/health`.

The source install below is for development.

## Requirements

| Tool | Check | Install |
|---|---|---|
| macOS 14 or later | `sw_vers -productVersion` | |
| Xcode Command Line Tools | `xcode-select -p` | `xcode-select --install` |
| Rust (rustup) | `rustup --version` | `curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs \| sh` |
| Node 24 | `node --version` | `brew install node@24`, or `fnm install 24` |

The installer checks each one before building and tells you the exact command
if something is missing. The Rust version itself comes from
`rust-toolchain.toml`; rustup installs it.

## Install

```sh
curl -fsSL https://raw.githubusercontent.com/r-clodia/clodia-personal/main/packaging/macos/install.sh \
  | bash -s -- --backend-ssh-host terra
```

Options:
- `--backend-ssh-host <host>`: the machine that runs the Clodia backend, reached
  over SSH. Omit it when the backend runs on this Mac.
- `--orchestrator-port N`, `--gateway-port N`: the backend's ports (7842, 7849).
- `--native`: the app runs the gateway and the orchestrator itself, with no Docker
  stack (phase 1 of ADR 0001, clodia-platform#749). It needs `uv`
  (`brew install uv`). See "Native backends" below.
- `--ref <tag|branch|sha>`: build this version instead of the latest release.
- `--repo <url|path>`: build from another clone of clodia-personal.

What it does:
1. keeps the source in `~/Library/Caches/Clodia Personal/src`;
2. builds the web and the app;
3. installs `Clodia Personal.app` in `/Applications`, or in `~/Applications` if you
   cannot write to `/Applications`;
4. writes `~/Library/Application Support/Clodia Personal/app.toml` the first time only;
5. installs the `clodia-personal` command in `~/.local/bin`.

Every run is logged in `~/Library/Logs/Clodia Personal/`.

## Backend on this Mac

If the Clodia Docker stack runs on the same Mac, its ingress already uses port
7842. Either move the ingress (`AGENT_SERVER_PORT=7852` in the stack's `.env`,
then `docker compose up -d ingress`, and `orchestrator_port = 7852` in
`app.toml`), or give the app another port under `[frontdoor]` in `app.toml`.

## Native backends

With `mode = "native"` under `[backend]` in `app.toml` (written by `--native`), the app does not talk to containers. It starts the gateway and the orchestrator from the source checkout itself.

**Where they come from**
- The source checkout is `[native] source_dir`, by default `~/Library/Caches/Clodia Personal/src`.
- Each backend runs with its own `uv` environment.
- Updates sync those environments again.

**How they run**
- They listen on free ports on 127.0.0.1 only. The gateway starts first, and the orchestrator starts once the gateway answers `/health`.
- A crash restarts the backend after 1, 2, 4… seconds, up to a minute.
- After 5 crashes in 5 minutes it stays down, and the window shows the error with the last lines of its log.
- When you quit the app, both backends stop, together with the agents they started.

**Logs:** `~/Library/Application Support/Clodia Personal/logs/{gateway,orchestrator,app}.log`.

**App menu**
- **Restart Backends** waits for the running turns to finish, then restarts both backends.
- **Open at Login** starts Clodia when you log in.

Until clodia-platform#750, the native backends keep their data in `~/Library/Application Support/Clodia Personal/backend/`, and a native install starts empty. Moving an existing instance into it is clodia-platform#758.

## Update and remove

```sh
clodia-personal update            # the latest release, if newer than the installed one
clodia-personal update --ref main # a specific branch, tag or commit
clodia-personal version
clodia-personal uninstall         # keeps your data
clodia-personal uninstall --purge # also deletes the data, after typing DELETE
```

"Check for Updates…" in the Clodia menu runs `clodia-personal update`: the app
closes, is replaced and reopens. Updates never change `app.toml` or your data.
