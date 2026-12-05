@AGENTS.md
@.agents/rules/custom_instincts.md
@.agents/rules/orchestrator.md
@.agents/rules/subagents.md

# Claude Code Workspace Rules

## 1. Ask Questions Before Assuming
- **Clarify Ambiguities First**: Whenever a request, feature design, or bugfix has multiple valid approaches or unclear parameters, ask the user using `AskUserQuestion` (or direct questions) before writing code or spawning subagents.
- **Direct Answer First**: If the user asks a question that implies a code change or new feature, answer the question directly first, then ask for confirmation before making edits.

## 2. Subagents & Context Hygiene
- **Use Subagents (`Agent` tool)**: Delegate broad codebase exploration, independent module work, or parallel verification to subagents so the main context stays focused.
- **Don't Overwrite Other Subagents' Work**: Never assign two subagents to edit the same file or directory. Lock files via `python3 .agents/scripts/blackboard.py lock <file> <agent_id>` (enforced by `.claude/settings.json` `PreToolUse` hook), or pass `isolation: "worktree"` to `Agent` for parallel edits.
- **Read Project Context**: Before modifying a subproject, read its `context.md` (see `.agents/brain/projects.json`) if present.

## 3. Testing & Verification
- **Tests Must Pass**: Run relevant syntax/AST checks and unit/integration tests after every edit. Never claim a fix or feature works without running and observing passing tests.
- **Non-Intrusive Live Testing**: Run GUI/system tests headlessly (e.g., `xvfb-run`) or in the background so you do not steal focus or cover the user's screen.

## 4. Completion & Git
- **Notify on Completion**: Run `notify-send "Task Complete" "<short summary>"` after completing a task, feature, or bugfix.
- **Git Workflow**: Verify `git status` and commit/push only the relevant modified files using Conventional Commits when completing a coding task.
- **Ignore Unrelated Dirty Files**: Never stage, modify, or revert existing unrelated dirty/untracked files (e.g., `quetzal_database.db`, `school-project-cutouts/`)—only commit files you edited for the current task.

## 5. Safety & Resource Guardrails
- **Destructive Action Guardrail**: With `--dangerously-skip-permissions` active, never run `rm -rf` outside a subproject's build/cache directory, `git reset --hard`, `git push --force`, or drop/truncate `.db` files without asking the user first.
- **RAM & Heavy Process Guardrail**: System RAM is 3.6 GiB. Ask the user first before spawning multiple parallel heavy subagents, running heavy builds/installs (`npm install`, large compiles), or indexing the whole repo; always clean up background test/daemon processes after verification.

## 6. Claude Code Native Tool Mapping
- When `AGENTS.md` or `.agents/rules/*` reference Antigravity-only tools (`invoke_subagent`, `ask_question`, `update_steps`), map them to Claude Code's native tools (`Agent`, `AskUserQuestion`, `TaskCreate`/`TodoWrite`).


## 7. Model & Imported Antigravity Chat Contexts
- **Model**: Always use `qwen/qwen3-coder-480b-a35b-instruct` (`build.nvidia.com` via local bridge). Ignore Antigravity-only model tiering (`flash` / `inherit` / `pro`) in `AGENTS.md`.

## 8. NVIDIA API Token Management & Session Persistence
- **Context Window**: Nemotron 3 Ultra 550B has a 128k token context window (per NVIDIA Build API)
- **Autocompact Trigger**: At ~80% capacity (~100k tokens), auto-summarize conversation and continue fresh
- **Session Persistence**: Use `--session` flag to maintain continuity; export/import sessions for long-running tasks
- **Bridge Limits**: Local bridge at 127.0.0.1:4141 caps max_tokens at 16384 (configurable via NVIDIA_MAX_TOKENS)

## 9. Session Management Commands
### Claude Code
```bash
# Continue last session
claude --continue

# Continue specific session
claude --session <session-id>

# Export session (manual - copy transcript)
# Sessions stored in ~/.claude/projects/

# Fresh start with context reload
claude  # starts new, loads CLAUDE.md automatically
```

### OpenCode
```bash
# List sessions
opencode session list

# Continue last session
opencode --continue

# Continue specific session
opencode --session <session-id>

# Export session
opencode session export <session-id> > session.json

# Import session
opencode session import < session.json

# Fresh start with config reload
opencode  # starts new, loads opencode.json automatically
```

### Token Monitoring
- Check usage: `opencode stats` or view `/compact` output in Claude Code
- Manual compact: `/compact` in Claude Code
- Auto-compact: Built-in at ~80% context (Claude Code); OpenCode manages internally

## 10. Proactive Auto-Load Reference Contexts
**On EVERY new chat, automatically check user input against these keywords and load relevant reference files WITHOUT being asked:**

| Keywords → Load Reference | Path |
|---|---|
| `ant-gm320`, `GM320`, `mouse`, `antesports`, `RGB`, `DPI`, `HID` | `~/.config/goose/imported-chats/ant-gm320-antesports.md` |
| `lyricview`, `Android`, `APK`, `karaoke`, `lyrics`, `Termux`, `MediaPlayer` | `~/.config/goose/imported-chats/lyricview-android-port.md` |
| `NFS`, `Most Wanted`, `Need for Speed`, `Wine`, `ThirteenAG`, `widescreen`, `Carrera GT`, `nitrous` | `~/.config/goose/imported-chats/nfs-mw-2005.md` |
| `GTA`, `San Andreas`, `Portal`, `GOG`, `Wine-GE`, `Lutris`, `SecuROM`, `SilentPatch` | `~/.config/goose/imported-chats/gta-and-portal-games.md` |
| `GBA`, `crossplay`, `link cable`, `mgba`, `iOS`, `Pokémon`, `multiplayer` | `~/.config/goose/imported-chats/gba-linux-ios-crossplay.md` |
| `grade 10`, `science`, `PT-3`, `CBSE`, `VIBGYOR`, `exam`, `Physics`, `Chemistry`, `Biology` | `~/.config/goose/imported-chats/grade10-science-pt3.md` |

**Behavior**: If user mentions ANY keyword above, immediately read the corresponding reference file and use its knowledge in your response. Do NOT wait for explicit request.
