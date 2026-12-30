# Alma Session Hub

[简体中文](README.md) · **English**　｜　[Ask Alma to install](#install-with-alma) · [Download v0.1.1](https://github.com/ai-freer/alma-session-hub/releases/download/v0.1.1/Alma-Session-Hub-0.1.1.zip) · [Privacy](#privacy-and-limits)

Remember the project but forgot where you left off? Open **会话中心** (Session Hub) in Alma to search conversations from **Alma, Codex, Antigravity and Claude** on your Mac.

One Alma chat can span several agents or leave multiple sessions in the same client. Session Hub groups the sessions it can trace back to that chat. Tasks you started separately keep their own entries, even if they share a working directory.

![Trail Atlas sessions across four clients on the left. Searching for “offline” on the right reveals one Alma chat with three linked sessions and a separate Codex task.](docs/images/trail-atlas-en.png)

*Rendered with the v0.1.1 panel and fictional records. The current interface is in Chinese. The guide below pairs button labels with their English meanings.*

## Install with Alma

You need **Alma Desktop on macOS** with its default configuration directories and a working Python 3.9 or later at `/usr/bin/python3`. Paste this into Alma or another local agent that can work on your Mac.

```text
Install the Alma Session Hub v0.1.1 plugin and Skill for the current user on this Mac.
Check that Alma Desktop uses the default configuration directories.
Verify that /usr/bin/python3 is version 3.9 or later.
Download this ZIP into a fresh temporary directory. Verify its SHA-256 before extracting it.
https://github.com/ai-freer/alma-session-hub/releases/download/v0.1.1/Alma-Session-Hub-0.1.1.zip
SHA-256  533aefd3aaef287a506bab77178a2b90fd49a362ea49de597755f8f16db7fcfe
Review PRIVACY.md and install.py in the package.
Stop and explain if a check fails, a different version exists, or local files have changed.
In the extracted alma-session-hub directory, run /usr/bin/python3 -B install.py install.
Compare the installed plugin and Skill files with the package.
Report the paths, version and how to enable the plugin.
Keep the ZIP for uninstalling.
Do not use sudo, overwrite files, restart Alma, read my chat history or launch other agents.
```

**After installation**, wait for active tasks to finish, then restart Alma. Check that **Alma Session Hub** is enabled in Settings → Plugins. Click **会话中心** below the message box and search for a known title or full session ID.

## Pick up a conversation

In the example above, select Trail Atlas, enter `offline` and click **搜索** (Search). The two results lead to different parts of the project.

- **Continue planning the route.** Click **回到聊天** (Return to chat) on “Offline maps for the ridge trail.” The plugin checks that the original chat still exists on this Mac. Expand **3 个分段** (3 linked sessions) to see the Codex and AGY records, including one marked **已归档** (Archived).
- **Work on download retries.** On the separate Codex task, click **复制恢复指令** (Copy resume command). Check your account and Git worktree, then run the command yourself in the original directory. Only recognized, unarchived CLI sessions offer a command. For other records, use **复制 ID** (Copy ID).

You can also ask Alma directly. Substitute your own project name for Trail Atlas.

```text
Use Alma Session Hub to find conversations involving Codex in Trail Atlas.
List the titles and last update times. Link to the original Alma chat when available.
Search only. Do not launch an agent.
```

Each chat search requires confirmation. If you approve, the `find` tool returns the match count and metadata for up to eight results to the current model. **Use the panel to keep results local.**

### Search and linked sessions

- Search for part of a title, project name or ID, or paste a full native session ID. Search matches consecutive characters and excludes message bodies. An agent filter also matches Alma chats linked to that agent.
- The panel lists the 60 most recently updated matches first. Use **显示更多** (Show more) to load up to 2,000. Narrow the search for larger result sets.
- Hover over a shortened ID to see the full ID and the preceding session ID when available. **最近创建** (Newest) refers to creation order within one agent. The native client determines whether a session can resume.

## Group directories under one project

Session Hub can use existing project registrations. If your source, notes and worktrees live in different directories, add a project to `~/.config/alma-session-hub/projects.json`. Keep any existing entries, then click **刷新** (Refresh). See the [full example](projects.example.json) for optional client IDs.

```json
{
  "projects": [
    {
      "id": "trail-atlas",
      "name": "Trail Atlas",
      "roots": ["~/Projects/trail-atlas", "~/Worktrees/atlas-offline"]
    }
  ]
}
```

Choose a stable ID. If projects share a folder, use `bindings` to specify a project's native project or workspace IDs. Explicit bindings take priority, followed by the most specific matching directory. Ambiguous records stay in their native workspace or appear under **未归属** (Unassigned). Folder matching only groups records by project. It never merges conversations, moves files or changes Git branches.

## Manual installation, upgrades and removal

Download `Alma-Session-Hub-0.1.1.zip` from the [v0.1.1 release](https://github.com/ai-freer/alma-session-hub/releases/tag/v0.1.1). Verify the SHA-256 above, extract the ZIP and run this from the extracted `alma-session-hub` directory.

```sh
/usr/bin/python3 -B install.py install
```

The installer writes to two directories. It leaves plugin activation and restarting Alma to you.

- Plugin　`~/.config/alma/plugins/alma-session-hub/`
- Skill　`~/.config/alma/skills/alma-session-hub/`

You can rerun the installer if the files match. To upgrade from v0.1.0, uninstall with the old installer first. To remove a version, run the following from that version’s extracted directory, then restart Alma. The installer stops if it detects local edits.

```sh
/usr/bin/python3 -B install.py uninstall
```

## Privacy and limits

The panel reads local records on demand from Alma, Codex, Antigravity Desktop / CLI and Claude Code / Gateway. The plugin may inspect initial user messages or branch messages in memory to establish which chat owns a session. Only metadata reaches the panel or tool results. Titles, project names and IDs can still contain private information.

The chat tool shows the query and scope before searching. If you decline, dismiss the dialog or use a host without a confirmation dialog, the tool stops. Your chat input and any approved results are handled by your configured model provider. Copied text goes to the system clipboard, which may sync across devices. See the [privacy and permissions notes in Chinese](PRIVACY.md) for the local data locations.

The plugin contacts Alma’s loopback service only when you click **回到聊天**. It makes no model calls of its own, uploads no records and never imports external chats into Alma memory. It does not archive sessions, run resume commands or send messages for you. There is no telemetry, background polling or dependency download.

This preview can miss records when client formats change, directories differ from the defaults, logs are unreadable or a link cannot be verified. Incognito, trashed, remote and scheduled Alma chats are excluded from the main list. Subtask counts can differ from conversation counts. Other session plugins may add their own entries.

## Tests

Run the offline tests from the project root with Python and Node.js. They use synthetic records and a mock Alma interface.

```sh
/usr/bin/python3 -B -m unittest discover -s tests
node --test tests/*.mjs
```

## License

Starting with v0.1.1, this project uses the source-available [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE), identified by `LicenseRef-MITNC-1.0`. See Section 2 for exclusions involving Anthropic and related parties and Section 2(c) for independent users’ choice of tools. The plugin still supports Claude sessions. Include the full license when redistributing. Version 0.1.0 was released under MIT.
