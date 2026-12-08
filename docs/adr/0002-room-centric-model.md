# ADR 0002 · The room is the unit: three agents by size, capabilities and SEAL on the room

| | |
|---|---|
| **Status** | Proposed, 8 Dec 2026. It becomes *Accepted* when the owner approves the pull request that adds it. |
| **Repository** | [r-clodia/clodia-personal](https://github.com/r-clodia/clodia-personal), the successor of clodia-app (which stays the archive of the container generation). Issues live in this repository. |
| **Amends** | [ADR 0001](0001-standalone-desktop.md): Q9 (seed memory), Q6/Q7 (tokens bound to a spawn), Q13 (egress per seed), §8 (data ownership of `seeds/`, `spawns/`, the topics store) and §14 (migration). Everything else in ADR 0001 stands. |
| **Decided** | With the owner, navbar item by navbar item, on 8 Dec 2026, after phase 1 had reached #758; the repository, first start, packs, terra data, folder and executable the same evening (§10–§13). |

> **On the Italian in this page.** As in ADR 0001: everything is in English, except the
> owner's own words between «guillemets».

---

## 1 · Context

Clodia models its agents as **people**: each seed has a role, its own skills, its own rules, its
own model and provider, a SEAL clearance, its memory and numbered spawns. A room (topic) brings
together the seeds that participate in it, and work moves between them through `@` handoffs.

Two observations led the owner to change this.

- **In practice the same agents get used.** «Alla fine tendo a usare sempre gli stessi.»
- **Handoffs are where rooms break.** «Quando in topic dove i task sono assegnati ad agenti
  diversi ci sono sempre intoppi.» On 8 Dec 2026 in `SEAL-0/tomato-blogging` the record shows the
  failure family:
  - orders that never reached their agent;
  - agents waking on orders closed five days earlier;
  - a coordinator unaware that a phase was already done;
  - every reply posted twice.

  The immediate cause was a channel read around each turn that failed silently (fixed in 0.8.9
  and 0.23.1). But the cost of the model is structural. Every handoff is a new session that
  rebuilds context from the channel, and every specialist is a separate place where state can go
  stale.

At the same time, everything that decides *what may happen* already lives, partly, on the room:
- data imports per scope (#653);
- the room's rules;
- the per-room tool switches;
- the room's provider check;
- the room's orchestrator choice (#667).

This ADR finishes that move and removes the person-agent layer.

## 2 · Decisions at a glance

| # | Topic | Decision |
|---|---|---|
| R1 | Agents | No seeds. **Three fixed agents by size**: **clodia** (large), **ophelia** (medium), **elia** (small). |
| R2 | Models | Each agent maps to the large / medium / small model of the room's provider (Anthropic: Opus / Sonnet / Haiku; another provider has its own three, the owner's example being Sol / Terra / Luna). |
| R3 | Who works | **ophelia** reads a room's input and assigns it to herself, clodia or elia. A room can name a different orchestrator. |
| R4 | Capabilities | Skills, rules, MCP tools and connectors belong to the **room**. A pack is installed once and **activated per room as a whole**; single skills can be switched off in a room. |
| R5 | Room templates | A pack can ship **room templates** (from today's playbooks). A new room starts from a template or from scratch. |
| R6 | SEAL | Only the **room** has a SEAL. Inference in a room runs on **one provider** whose SEAL ≥ the room's: the first in the provider order, or one pinned on the room. No clearance per agent. |
| R7 | Provider failure | If the room's provider is down or paused, the room **falls back automatically** to the next provider with SEAL ≥, and says so in the channel. |
| R8 | Files | A room's files are a **real folder on the computer**, chosen at creation (an existing folder is allowed). The default proposed is `~/Clodia/<room code name>`. There is no internal topic file store and no spawn scratch. |
| R9 | Memory | A room's memory is its **scope rules**. **Cross-topic memories** and **shared instructions** (today's "global rules") are personal and apply in every room. |
| R10 | Authorisation | **No delegations.** A verb on a resource is either authorised in the room, and passes, or it raises the gate. |
| R11 | Network | Global destinations and sources apply in every room; a room can **add** its own. |
| R12 | Accounts | Accounts and credentials are global, in the vault. A room sees **no account** until it is enabled there or an active pack brings it. |
| R13 | Jobs | Agentic jobs are defined **inside rooms** and listed in JOBS. The courier, the indexer and backup are **three global processes that work per room**. |
| R14 | DMs | **Direct messages with agents are removed.** Everything happens in a room. |
| R15 | People | **Access requests and other people's certificates are removed.** The app is for one person (ADR 0001 Q6b). |
| R16 | Data | DATABASES stays a global catalogue with per-room imports. Data can also be created from a room. Deleting a room leaves data used only there as orphans, with a warning. |
| R17 | First start | A fresh install has **no rooms and no packs**. |
| R18 | Old packs | A pack in today's format can be installed: the app **keeps what fits this model and drops the rest** (seeds first of all), and says what it dropped. |
| R19 | Pack v2 | A **new pack format** native to this model. clodia-packs moves to it. |
| R20 | terra | **Selective import**: rooms (messages and files), datastores and RAG collections. Seeds, spawns, delegations and credentials are not imported. |
| R21 | Executable | **Clodia.app and a .dmg for macOS arm64**, self-contained (Python and Node bundled, gateway signed with a local certificate), built by one script and by CI. Windows later. |

## 3 · Agents (R1–R3)

### 3.1 Three sizes, not three people

The three agents are **capability levels**. In a given room they have the same skills, rules,
tools and data, because all of these come from the room (§4). What differs is the model, and
therefore depth, speed and cost.

| Agent | Size | Anthropic | Example of another provider |
|---|---|---|---|
| clodia | large | Opus | Sol |
| ophelia | medium | Sonnet | Terra |
| elia | small | Haiku | Luna |

The **mapping table** (provider → model for each size) lives on the AGENTS page. A provider
that has no model of a size maps it to the nearest size it has, and the page says so.

### 3.2 Triage and orchestration

By default **ophelia** is the room's orchestrator. She reads each input:
- she answers it herself;
- or she hands it to **clodia** when it needs depth (analysis, long writing, code);
- or she hands it to **elia** when it is routine (formatting, lookups, short replies).

The room setting *orchestrator* can name clodia, for a demanding room, or elia, for a cheap one.

A handoff between sizes **is not a handoff between people**. All three read the same room and
the same scope rules, so the target does not have to rebuild a different persona's context.
`@clodia`, `@ophelia` and `@elia` still address a size directly, and the person can always pick
one.

### 3.3 What goes away

- the seed registry, `agent.yaml` per seed, multi-spawn, and spawn numbers in chat (the author of a message is the agent's size);
- per-seed models, providers and clearances;
- `seeds/` and `spawns/<seed>-<n>/`;
- seed memory (ADR 0001 Q9).

A turn still has a session and a process. What disappears is the identity layer above them.

## 4 · Capabilities on the room (R4, R5, R9)

### 4.1 Packs

A pack is **installed** once. Installing it builds its code, its per-pack environment (#753)
and its connectors. It is then **activated per room**, as a whole. While the pack is active in a
room, that room has:

- the pack's **skills**, each of which can be switched off in that room;
- the pack's **rules**;
- the pack's **MCP tools and connectors**. They are invisible in rooms where the pack is not active, so a room's tool surface is the union of its active packs, its manual MCP servers and its enabled accounts. That is the room's security perimeter;
- the pack's **datastore structures**. The instances are data (§8) and outlive deactivation.

The **agents** a pack ships today are removed. Their prompts become rules or skills of the pack.

### 4.2 Room templates

Today's per-topic-type playbooks become **room templates**. Creating a room from a template
(«New topic → editorial blog») sets in one step:
- the active packs and switched-off skills;
- the rules;
- the jobs;
- the orchestrator;
- the suggested SEAL.

### 4.3 Memory

- **In the room:** the scope rules are the room's memory, as today's room rules.
- **Across rooms:** **cross-topic memories** and **shared instructions** are personal, apply in
  every room, and live on the AGENTS page. Their design (what writes them, how they are
  reviewed) is an open point (§13.1).

## 5 · SEAL and providers (R6, R7)

The room's SEAL is the only SEAL.

- **Selection.** A room of SEAL-N uses the first provider, in the order of the PROVIDERS page,
  whose effective SEAL is ≥ N. The page shows the outcome per level, for example «SEAL-2 rooms
  use Bedrock EU».
- **Pinning.** A room can pin another provider with SEAL ≥ N.
- **Failure (R7).** If the room's provider is down or paused, the room switches to the next
  provider with SEAL ≥ N and posts one line in the channel. The SEAL constraint is never relaxed.
  Only the model family may change mid-conversation, which the owner accepted.
- **Re-tiering.** Changing a room's SEAL is a gated action. If the pinned provider no longer
  qualifies, the room returns to automatic selection and says so.
- **What goes away:** per-agent clearance and the spawn clearance (#580). The model proxy of
  ADR 0001 §9 enforces *room SEAL → provider*, not *agent clearance → provider*.

## 6 · Files: a folder on the computer (R8)

A room's files are a **folder the person can open in Finder** and use from any app, as
`~/ClodiaShared` already is.

- **Choosing the folder.** The person chooses it when creating the room, and an existing folder
  is allowed (for example `~/Documents/Tomato/blog`). The default proposed is
  `~/Clodia/<room code name>`, visible in Finder and separate from `~/.clodia/`, which holds
  clodia-cli's session.
- **What the app keeps.** The app's data directory keeps only:
  - the room's **metadata** and **messages**, in the gateway's store;
  - the **artifacts** the app renders;
  - the **index** of the folder (§8).
- **What goes away:**
  - the topics store's `files/` tree;
  - `topic.local_folder_add` (every room *is* a folder now);
  - the spawn scratch.
- **Agent access.** Each room's folder is the root its agents may read and write, through the
  sandbox of ADR 0001 §7. A room never sees another room's folder.
- **SEAL.** The folder is plain files under the person's account. A room's SEAL governs where
  inference and egress may go, not encryption at rest. Encryption at rest of a high-SEAL folder
  is an open point (§13.2).

## 7 · Authorisation and network (R10–R12)

**Gate.** The rule is binary:
- a verb on a resource that the room authorises passes;
- anything else raises the gate.

The room's *Tools and permissions* section holds, per verb, *allowed / asks / off*. Permanent
delegations (signed with the masterkey, per agent and verb) are removed, and nothing replaces
them. The gate itself, the gateway's PDP and the audit trail stay as they are.

**Network.**
- Global destinations and sources apply in every room.
- A room's own destinations are added to them.
- Adding one is a gated change, because it widens that room's egress.
- Egress policy is per room, which replaces "per seed" in ADR 0001 Q13.

**Accounts.** Connecting an account (Google, GitHub, mailboxes, Telegram, WhatsApp) is global.
**Visibility is per room and off by default:** a room uses an account only if a pack active
there brings it, or if the person enables it in the room's *Connectors* section. An external
chat is bound to one room (channel bindings).

## 8 · Data, jobs and processes (R13, R16)

- **DATABASES** stays the global catalogue of datastores and RAG collections.
  - A room sees what is imported into it, with the existing rule that the data's tier must be ≤ the room's SEAL.
  - Data can also be created from inside a room, creating and importing in one step.
  - Each room's index (`topic-*`) indexes the room's folder.
  - Deleting a room leaves the data used only there in the catalogue, with a warning.
- **Jobs.** A job belongs to a room and runs with that room's capabilities, provider and SEAL. It is created in the room's *Jobs* section (today's ⏰ Trigger tab) and listed in JOBS. Its agent defaults to the room's choice.
- **Processes.** The courier, the indexer and backup are **three global processes that work per room**:

  | Process | Why global | What is per room |
  |---|---|---|
  | courier | mailboxes are the person's, and a mailbox can serve several rooms | the routing rules |
  | indexer | the embedding model is loaded once | the queue, the index and the state |
  | backup | a snapshot must be consistent | which room folders are included |

## 9 · The app, page by page

| Page | After this ADR |
|---|---|
| **AGENTS** | The three agents, the provider → model mapping, shared instructions, cross-topic memories. No access requests. |
| **ACTIVITY** | Who is working where now (with stop), usage per room, per agent and per provider (with the SEAL used), one log of turns filterable by room and agent. |
| **JOBS** | All rooms' jobs, plus the three processes with per-room detail. |
| **PACKS** | Install, update, remove; the skills and rules catalogue shows where each is active. Activation is in the room. |
| **INTEGRATIONS** | Connecting accounts and manual MCP servers. Room visibility is off by default. |
| **PROVIDERS** | Connection, pause, SEAL, order, and the per-level selection outcome. |
| **DATABASES** | Global catalogue with per-room imports. |
| **SETTINGS** | Backup, audit, RAG, channel aliases, global destinations. No delegations, no "tools outside the channels". |
| **TOPICS** | The list (new room from a template or from scratch, with SEAL, provider, activity and cost), and the room (below). |

**The room** has a work view and settings.

- **Work view:**
  - the chat, where agents appear by size;
  - the files panel, which is the room's folder;
  - artifacts and recaps.
- **Settings:**
  - *General*: name, image, SEAL as a gated change, and the folder;
  - *Agents*: the orchestrator, and the sizes the room may use;
  - *Provider*: the effective provider, a pinned provider, and the fallback;
  - *Packs and skills*;
  - *Rules*;
  - *Connectors*;
  - *Tools and permissions*;
  - *Network*;
  - *Data*;
  - *Jobs*;
  - *Mail and channels*.

They replace participants, invitations and the Meta widget.

## 10 · First start and packs (R17–R19)

### 10.1 An empty app

A fresh install opens with **no rooms and no packs**: the three agents, PROVIDERS to connect a
model, and an empty TOPICS with «New room». Nothing first-party is pre-installed. The first
room is either created from scratch or from a template of a pack the person installs.

### 10.2 Old packs (today's format)

An old pack is recognised by its manifest (`pack.yaml` with `agents:` / `plugins:`, plugins in
the Claude or Clodia plugin format). Installing it **converts** it:

| Old element | What the app does |
|---|---|
| `agents:` (seeds, `agent.yaml`, system prompts) | **dropped**. Each seed's system prompt is offered as an optional **rule** of the pack, off by default, so the person can keep the parts that matter. |
| plugins' **skills** | kept, as the pack's skills |
| plugins' **rules** | kept, as the pack's rules |
| **MCP servers** (`.mcp.json`, `mcp_servers`) | kept, as the pack's tools, mounted when the pack is active in a room |
| `requires` (pip, npm, `node_git`) | kept: the per-pack environment of #753 |
| **connectors** | kept |
| **datastore structures**, **rag_collections** | kept, as structures and collection definitions; instances are created per room (§8) |
| **topic_playbooks** | converted into **room templates** |
| `components` (gateway code) | kept for **first-party** packs only, as today |
| `flows` (`ingress`/`egress`) | converted into the network destinations the pack proposes to the room |
| per-seed `allow_*`, clearances, `requires_plugins`, multi-spawn, models | dropped |

The install report lists what was kept, converted and dropped. The original manifest is kept
next to the converted one, so a later app version can convert better.

### 10.3 Pack v2

A v2 pack declares `format: 2` in `pack.yaml` and has no `agents:`. It contains:
- `skills/` and `rules/`;
- `mcp/` and its `requires`;
- `connectors`, `datastores` and `rag_collections`;
- `templates/`, the room templates (packs to activate, rules, jobs, orchestrator, suggested SEAL);
- `network`, the proposed destinations.

The app installs v2 natively and old packs through §10.2. clodia-packs moves its first-party packs to v2. The converter of §10.2 produces the first draft, which is reviewed by hand.

## 11 · terra: selective import (R20, amends ADR 0001 §14)

terra moves **after** this model is implemented, so it moves once. Until then it keeps running
the compose stack on 0.8.9.

The #758 tools stay (export, verify, sha256 and counts, RAG re-embedding), with a **selective**
import into an app that already runs and is empty:

| From terra | Into the new app |
|---|---|
| each topic (meta, messages, recaps, rules) | a room with the same code name, SEAL and rules; messages kept, authors mapped to sizes (clodia → clodia, every other agent → ophelia) and the original author kept in the message |
| the topic's files | the room folder, `~/Clodia/<code name>` |
| datastores | the DATABASES catalogue, imported into the rooms that imported them |
| RAG collections | re-embedded into the built-in engine, imported into their rooms |
| packs | not copied: the person installs them, and the old ones are converted (§10.2). The import report says which packs each room used. |
| seeds, spawns, seed memory, delegations, the DM toolbox, credentials | not imported; listed in the report. Accounts are reconnected by hand. |

The dry run, the one-week rollback and the archive stay as in #758.

## 12 · The executable (R21)

The result of the implementation sprints is **Clodia.app** and a **.dmg** for macOS arm64.
- **Self-contained:** python-build-standalone and Node 24 are bundled (the versions of `versions.toml`), the backends and their locked dependencies too. Nothing at runtime depends on a source checkout.
- **Signed:** the gateway is a separately signed executable, with the local certificate of ADR 0001 Q21.
- **Built** by one script, and by CI on every release tag.

Windows comes after.

## 13 · Open points, with the defaults adopted

So that the implementation runs without further decisions, each point has a default. The owner
can override any of them; until then the default holds.

1. **Cross-topic memories.**
   - The agents **propose** a memory and the person **accepts** it, from AGENTS or from a one-line card in the room.
   - An accepted memory reaches a room's context only if its origin room's SEAL ≤ the room's SEAL.
2. **Encryption at rest of room folders:** **not** in the first release. The vault is encrypted (#772); folders are plain files, as the person's other documents.
3. **A provider without one of the three sizes:**
   - the nearest size stands in, larger before smaller;
   - AGENTS shows it;
   - a per-provider override is possible.
4. **ophelia's triage:**
   - no automatic escalation;
   - an agent that finds a task beyond its size says so in the channel and hands it to the next size, as an ordinary handoff, visible and counted in ACTIVITY.
5. **Room deletion:** the room folder is **never deleted** by the app. Only the room's record goes, and the folder stays on disk.
6. **Converted seed prompts (§10.2)** are offered as rules that are **off** by default.

## 14 · Consequences for the issues

The issues are refined in this repository before any sprint starts. They are proposed, and opened only after the owner reviews this list.

| # | Title (proposed) | Notes |
|---|---|---|
| N1 | Three agents by size and the model mapping | Registry of clodia/ophelia/elia; mapping table; the AGENTS page. Removes the seed registry, multi-spawn and spawn labels in chat. |
| N2 | Room capabilities: per-room pack activation and skill switches | Pack install vs activation; the tool surface per room; the Skills and Rules catalogue shows where each is active. |
| N3 | Room templates | Templates from packs (v2 `templates/`, old playbooks); «New room from template». |
| N4 | Room SEAL → provider selection, pinning and automatic fallback | Replaces per-agent clearance; model proxy enforcement; the PROVIDERS page. |
| N5 | ophelia triage and the room orchestrator | Default triage, the room setting, `@size` addressing, §13.4. |
| N6 | Room folders | Folder per room chosen at creation (default `~/Clodia/<code name>`); the files panel; the sandbox root per room; removal of the topic file store and `local_folder_add`. |
| N7 | Gate without delegations; room permissions | Per-room *allowed / asks / off*; delegations removed. |
| N8 | Room network and connectors | Global + per-room destinations (adding one is gated); accounts off per room by default. |
| N9 | Jobs in rooms; three global processes per room | The JOBS view; courier, indexer and backup per-room detail. |
| N10 | Remove DMs and access requests | The DM toolbox, "tools outside the channels", certificate requests. |
| N11 | Cross-topic memories and shared instructions | §13.1. |
| N12 | Empty first start | No rooms and no packs; the first-run screens. |
| N13 | Old pack conversion | §10.2, with the install report. |
| N14 | Pack v2 format and the clodia-packs migration | §10.3; the converter's draft reviewed by hand. |
| N15 | terra selective import | §11, on the #758 tools. |
| N16 | Self-contained Clodia.app and .dmg (arm64) | §12; replaces #762 for this repository. |
| N17 | The app's pages after this ADR | §9: ACTIVITY, PROVIDERS, DATABASES, SETTINGS, TOPICS and the room settings. |

**Existing clodia-platform issues affected:**
- **#758** becomes N15.
- **#762** becomes N16.
- **#768**, the per-pack sandbox, becomes a per-room sandbox. Its root is the room folder and its tools are the room's.
- **#799**, opening without login, is unchanged.
- **#760** and **#771** are re-read against the removal of seeds and spawn identity.
- **#761**, backup, includes the room folders.
- **#772**, the encrypted vault, is unchanged.
