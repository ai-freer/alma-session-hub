"""On-demand, metadata-only session inventory. No archive or CLI required."""
from collections import defaultdict
from contextlib import closing, contextmanager
from datetime import datetime
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from urllib.parse import unquote, urlsplit

HOME = Path.home()
SUPPORT = HOME / "Library/Application Support"
ALMA = SUPPORT / "alma"
CODEX = Path(os.getenv("CODEX_HOME") or HOME / ".codex").expanduser()
GEMINI = HOME / ".gemini"
CLAUDE = Path(os.getenv("CLAUDE_CONFIG_DIR") or HOME / ".claude").expanduser()
SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
SECRET = re.compile(r"(?i)password|passwd|token\b|secret|api[_ -]?key|bearer |private key|"
                    r"sk-[\w-]{8}|gh[pousr]_|github_pat_|AKIA[A-Z0-9]{16}|[\w-]{40,}|"
                    r"[\w.+-]+@[\w.-]+\.|://|[/\\]Users[/\\]|THREAD ID|<reminder>|\[Context:|"
                    r"密码|密钥|令牌|口令|\.env\b")
THREAD = r"THREAD ID - Your current thread ID is: ([a-zA-Z0-9_-]{8,64})\."
HEADER = re.compile(r"\[Context: <reminder>Authoritative Local DateTime:[^\n]{1,512}</reminder>\n\n" + THREAD)
ERRORS = (OSError, sqlite3.Error, ValueError, TypeError, AttributeError, KeyError, OverflowError, RecursionError)


PRIVATE = re.compile(r"(?i)authorization\s*:|cookie\s*:|\b(?:access|auth)[_-]?key\b|"
                     r"[a-z]:[\\/]|(?:^|[\s:：(（])(?:~[/\\]|/\S)|"
                     r"(?<!\d)\+?\d(?:[\s().-]*\d){9,}(?!\d)|[\x00-\x1f\x7f]")

def label(value, default="未命名"):
    if not isinstance(value, str) or SECRET.search(value) or PRIVATE.search(value) or "\n" in value or re.search(r"(?:^|\s)[~/]/?[^ ]+/", value):
        return default
    return " ".join(value.split())[:120] or default


def stamp(value):
    if not value:
        return 0
    if isinstance(value, str) and not value.isdigit():
        # Python 3.9 only accepts three or six fractional digits.
        value = re.sub(r"\.(\d+)", lambda m: "." + m[1][:6].ljust(6, "0"), value)
        value = datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    value = int(value)
    return value // 1000 if value >= 10**12 else value


def when(value):
    return datetime.fromtimestamp(value).strftime("%Y-%m-%d %H:%M") if value else ""


def read(path):
    if path.is_symlink() or not path.is_file():
        return {}
    with path.open(encoding="utf8") as f:
        return json.load(f)


def rows(path, sql, parameters=()):
    if not path.is_file() or path.is_symlink():
        return []
    # Clean WAL databases with no sidecar need immutable to avoid creating one.
    uri = path.absolute().as_uri() + "?mode=ro"
    if not Path(str(path) + "-wal").exists():
        uri += "&immutable=1"
    with closing(sqlite3.connect(uri, uri=True, timeout=0.35)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        return db.execute(sql, parameters).fetchall()


def local(path):
    if not isinstance(path, str):
        return ""
    if path.startswith("file:"):
        uri = urlsplit(path)
        if uri.netloc:
            return ""
        path = unquote(uri.path)
    if path.startswith("~/"):
        path = str(HOME / path[2:])
    return os.path.normpath(path) if os.path.isabs(path) and "\0" not in path else ""


class Projects:
    def __init__(self):
        self.names = {}
        self.bindings = {}
        self.roots = defaultdict(set)
        self.assignments = {}
        self.conflicts = set()

    def register(self, pid, name, roots, bindings):
        self.names[pid] = label(name)
        for root in map(local, roots):
            if root and root not in ("/", str(HOME)):
                self.roots[root].add(pid)
        for agent, ids in bindings.items():
            for key in ids:
                if key:
                    self.bindings.setdefault((agent, key), pid)

    def configured(self):
        for p in read(HOME / ".config/alma-session-hub/projects.json").get("projects", []):
            if SAFE_ID.fullmatch(p["id"]):
                bindings = p.get("bindings", {})
                for agent, keys in bindings.items():
                    for key in keys:
                        if self.bindings.get((agent, key), p["id"]) != p["id"]:
                            self.conflicts.add((agent, key))
                self.register(p["id"], p["name"], p.get("roots", []), bindings)

    def codex(self):
        settings = {k: json.loads(v) for k, v in rows(CODEX / ".codex-global-state.sqlite",
            """SELECT key,value FROM settings WHERE scope='global' AND key IN
            ('local-projects','app-server-project-id-by-legacy-project-id-by-host','thread-project-assignments')""")}
        self.assignments = settings.get("thread-project-assignments", {})
        aliases = settings.get("app-server-project-id-by-legacy-project-id-by-host", {}).get("local:" + str(CODEX), {})
        for key, p in settings.get("local-projects", {}).items():
            if key.startswith("g-p-") or not SAFE_ID.fullmatch(key):
                continue
            ids = [key, aliases.get(key), (p.get("chatGptBacking") or {}).get("projectId")]
            bound = next((self.bindings["codex", i] for i in ids if ("codex", i) in self.bindings), None)
            if bound:
                for i in filter(None, ids):
                    self.bindings.setdefault(("codex", i), bound)
            else:
                self.register("codex:" + key, p.get("name"), p.get("rootPaths", []), {"codex": ids})

    def match(self, agent, key, paths):
        if (agent, key) in self.conflicts:
            return "none", "未归属"
        pid = self.bindings.get((agent, key))
        if not pid:
            found = set()
            for path in filter(None, map(local, paths)):
                for folder in (Path(path), *Path(path).parents):
                    candidates = self.roots.get(str(folder))
                    if candidates:
                        manual = {p for p in candidates if ":" not in p}
                        found.update(manual or candidates)
                        break
            if len(found) == 1:
                pid = found.pop()
        return pid or "none", self.names.get(pid, "未归属")

    def spaces(self):
        for app in ("Claude-3p", "Claude"):
            for file in (SUPPORT / app / "local-agent-mode-sessions").glob("*/*/spaces.json"):
                for space in read(file).get("spaces", []):
                    key = space["id"]
                    if not SAFE_ID.fullmatch(key):
                        continue
                    roots = [folder.get("path") for folder in space.get("folders", [])]
                    pid, _ = self.match("claude", key, roots)
                    if pid == "none":
                        self.register("claude:" + key, space.get("name"), roots, {"claude": [key]})
                    else:
                        self.bindings["claude", key] = pid

    def agy(self):
        for path in (GEMINI / "config/projects").glob("*.json"):
            p = read(path)
            if p.get("sidecar") or p.get("isWorkspaceOnly") or not SAFE_ID.fullmatch(path.stem):
                continue
            roots = [(r.get("gitFolder") or r).get("folderUri")
                     for r in p.get("projectResources", {}).get("resources", [])]
            pid, _ = self.match("agy", path.stem, roots)
            if pid != "none":
                self.bindings["agy", path.stem] = pid
            else:
                self.register("agy:" + path.stem, p.get("name"), roots, {"agy": [path.stem]})


def first(path, agent, sid):
    """Read only through the first explicit user envelope. Never return it to the UI."""
    if path.is_symlink() or not path.is_file():
        return "", None, ""
    with path.open(encoding="utf8") as stream:
        for line in stream:
            row = json.loads(line)
            if agent == "agy":
                if row.get("type") != "USER_INPUT" or row.get("source") != "USER_EXPLICIT":
                    continue
                text = row["content"]
                if text.startswith("<USER_REQUEST>") and row.get("status") == "DONE":
                    return text[14:].partition("</USER_REQUEST>")[0], row.get("created_at"), ""
                break
            if row.get("type") != "user" or row.get("isMeta"):
                continue
            if row.get("sessionId") != sid or row.get("isSidechain") or row.get("agentId"):
                break
            text = row["message"]["content"]
            if isinstance(text, list):
                if not text or text[0].get("type") != "text":
                    break
                text = text[0]["text"]
            return text, row.get("timestamp"), row.get("cwd")
    return "", None, ""


class Inventory:
    def __init__(self):
        self.projects = Projects()
        self.items = {}
        self.parents = {}
        self.herdr = set()
        self.warnings = set()
        self.gateway_ids = set()

    @contextmanager
    def guard(self, source):
        try:
            yield
        except ERRORS:
            self.warnings.add(source + " 部分数据无法读取")

    def owner(self, body, start):
        text = body.strip()
        if text.startswith("<context_summary>"):
            text = text.partition("</context_summary>")[2].strip()
            # Compaction can insert replayed messages before the live envelope.
            reminder = HEADER.search(text)
            if not reminder:
                return None
            text = text[reminder.start():]
        if not HEADER.match(text) and not re.match(r"^\[The \d+ earliest messages of this conversation ", text):
            return None
        ids = HEADER.findall(text)
        if not ids or ids != re.findall("(?m)^" + THREAD, text):
            return None
        aid = ids[-1]
        thread = self.items.get(("alma", aid))
        if not thread or start < thread["created_at"]:
            return None
        if len(set(ids)) > 1 and not self.branch_matches(text, ids):
            return None
        return thread

    def branch_matches(self, text, ids):
        # A fork can replay its parent's old headers long after creation.
        # Verify the final live envelope against a unique local user message.
        child = ids[-1]
        parent = self.parents.get(child)
        if ids[0] != parent or set(ids) != {parent, child} or ("alma", parent) not in self.items:
            return False
        tail = text.rsplit("THREAD ID - Your current thread ID is: ", 1)[-1]
        if not tail.startswith(child + "."):
            return False
        sent = re.search(r"\[Message sent-at: [^\]\n]*?\(= ([0-9T:.Z+-]+)\)[^\]]*\]", tail)
        if not sent:
            return False
        matches = rows(ALMA / "chat_threads.db",
                       "SELECT message FROM chat_messages WHERE thread_id=? AND timestamp=? LIMIT 2",
                       (child, sent[1]))
        if len(matches) != 1:
            return False
        message = json.loads(matches[0][0])
        content = next((p.get("text", "") for p in message.get("parts", [])
                        if p.get("type") == "text"), "").strip()
        return message.get("role") == "user" and bool(content) and tail[sent.end():].lstrip().startswith(content)

    def add(self, agent, sid, title, created, updated, mode, cwd="", key=None,
            archived=False, body="", paths=()):
        if not isinstance(sid, str) or not SAFE_ID.fullmatch(sid):
            return
        created, updated = stamp(created), stamp(updated)
        entry = dict(agent=agent, id=sid, mode=mode, created_at=created, updated_at=updated,
                     when=when(updated), archived=bool(archived))
        if body:
            thread = self.owner(body, created)
            if thread and (agent, sid) not in self.herdr:
                thread["segments"].append(entry)
                if updated > thread["updated_at"]:
                    thread.update(updated_at=updated, when=entry["when"])
                return
            if not thread and ("THREAD ID - Your current thread ID is:" in body or "<reminder>Authoritative Local DateTime:" in body):
                # Hidden, trashed, remote or ambiguous Alma owner. Never expose as standalone.
                return
        pid, project = self.projects.match(agent, key, paths or [cwd])
        self.items[agent, sid] = dict(entry, projectId=pid, project=project, title=label(title, "未命名 · " + sid[:8]),
                                      segments=[])

    def alma(self):
        for row in rows(ALMA / "chat_threads.db", """
            SELECT t.id,t.title,t.created_at,t.updated_at,t.parent_thread_id,t.metadata,
                   coalesce(p.id,w.id),coalesce(p.path,w.path),coalesce(p.name,w.name),
                   w.is_session AND p.id IS NULL
            FROM chat_threads t LEFT JOIN workspaces w ON w.id=t.workspace_id
            LEFT JOIN workspaces p ON p.id=w.parent_workspace_id
            WHERE coalesce(t.is_incognito,0)=0 AND w.remote_host_id IS NULL AND p.remote_host_id IS NULL
                AND (t.workspace_id IS NULL OR w.id IS NOT NULL)
                AND (w.parent_workspace_id IS NULL OR p.id IS NOT NULL)
                AND NOT EXISTS(SELECT 1 FROM thread_trash WHERE thread_id=t.id)"""):
            sid, title, start, end, parent, meta, workspace, path, name, detached = row
            with self.guard("Alma"):
                data = json.loads(meta or "{}")
                if data.get("isCron") or data.get("cronFor") or (title or "").startswith("⏰ Cron:"):
                    continue
                if (not detached and workspace and SAFE_ID.fullmatch(workspace) and name
                        and self.projects.match("alma", workspace, [path])[0] == "none"):
                    self.projects.register("alma:" + workspace, name, [path], {"alma": [workspace]})
                self.parents[sid] = parent
                self.add("alma", sid, title, start, end, "alma", path, workspace)

    def codex(self):
        for row in rows(CODEX / "state_5.sqlite", """
            SELECT id,name,created_at,updated_at,cwd,project_id,archived,rollout_path,
                originator='@agentclientprotocol/codex-acp' AS acp,
                CASE WHEN originator='@agentclientprotocol/codex-acp' THEN first_user_message
                     WHEN length(name)>0 THEN substr(first_user_message,1,1024) END AS message
            FROM threads WHERE coalesce(thread_source,'user') IN ('user','chatgpt_handoff','voice_chat','realtime_voice')
                AND source IN ('vscode','cli','unknown')"""):
            sid, name, start, end, cwd, key, archived, rollout, acp, text = row
            with self.guard("Codex"):
                if acp and not text:
                    continue
                key = key or self.projects.assignments.get(sid, {}).get("projectId")
                file = Path(rollout or "")
                ok = (file.is_relative_to(CODEX / "sessions") and sid in file.name
                      and (file.is_file() or Path(str(file) + ".zst").is_file()))
                prefix = " ".join((name or "").split()).rstrip(".… ")[:120]
                if prefix and " ".join((text or "")[:1024].split()).startswith(prefix):
                    name = ""
                self.add("codex", sid, name, start, end,
                         "cli" if ok else "desktop", cwd, key, archived, text if acp else "")

    def agy(self):
        records = {}
        for app in ("antigravity", "antigravity-cli"):
            with self.guard("Antigravity"):
                for row in rows(GEMINI / app / "conversation_summaries.db", """
                    SELECT conversation_id,title,workspace_uris,project_id,app_data_dir,last_modified_time
                    FROM conversation_summaries WHERE nesting_depth=0 AND parent_conversation_id=''
                    AND last_modified_time NOT LIKE '0001-%'
                    AND app_data_dir IN ('antigravity','antigravity-cli')
                    AND coalesce(source,'') IN ('','CORTEX_TRAJECTORY_SOURCE_CLI')"""):
                    sid = row[0]
                    if SAFE_ID.fullmatch(sid) and (sid not in records or row[-1] > records[sid][-1]):
                        records[sid] = row
        for sid, title, uris, key, app, end in records.values():
            with self.guard("Antigravity"):
                paths = list(filter(None, map(local, json.loads(uris or "[]"))))
                root = GEMINI / app
                cli = app == "antigravity-cli"
                log = root / "brain" / sid / ".system_generated/logs/transcript_full.jsonl"
                body, start, _ = first(log, "agy", sid) if cli else ("", None, "")
                if cli and ("agy", sid) not in self.herdr:
                    if re.fullmatch(r"(?i).{0,16}Conversation Summary", title or ""):
                        continue
                mode = "cli" if cli and (root / "conversations" / (sid + ".db")).is_file() else "desktop"
                self.add("agy", sid, title, start, end, mode, next(iter(paths), ""),
                         key, body=body, paths=paths)

    def gateway(self):
        for app in ("Claude-3p", "Claude"):
            for kind in ("local-agent-mode-sessions", "claude-code-sessions"):
                for path in (SUPPORT / app / kind).glob("*/*/*.json"):
                    with self.guard("Claude Gateway"):
                        m = read(path)
                        if not isinstance(m, dict) or not m.get("sessionId"):
                            continue
                        ids = [*(m.get("previousCliSessionIds") or []), m.get("cliSessionId")]
                        self.gateway_ids.update(ids)
                        if any(m.get(k) for k in ("isIncognito", "isPrivate", "isDeleted", "parentSessionId", "isSidechain")):
                            continue
                        cwd = m.get("originCwd") or m.get("cwd")
                        self.add("claude", m["sessionId"], m.get("title"), m.get("createdAt"),
                                 m.get("lastActivityAt") or m.get("createdAt"), "gateway", cwd,
                                 m.get("spaceId"), m.get("isArchived"), paths=m.get("userSelectedFolders"))

    def claude(self):
        files = defaultdict(list)
        for path in (CLAUDE / "projects").glob("*/*.jsonl"):
            if path.stem not in self.gateway_ids:
                files[path.stem].append(path)
        for sid, paths in files.items():
            with self.guard("Claude Code"):
                if len(paths) != 1:
                    continue
                path = paths[0]
                body, start, cwd = first(path, "claude", sid)
                if start:
                    self.add("claude", sid, "Claude Code", start, path.stat().st_mtime, "cli", cwd, body=body)

    def collect(self, request):
        with self.guard("Herdr"):
            for pane in read(ALMA / "herdr/agents-seen.json").get("panes", {}).values():
                ref = pane.get("agent_session") or {}
                if ref.get("kind") == "id":
                    self.herdr.add((ref.get("agent"), ref.get("value")))
        for load in (self.projects.configured, self.projects.codex, self.projects.agy, self.projects.spaces,
                     self.alma, self.codex, self.agy, self.gateway, self.claude):
            with self.guard(load.__name__):
                load()
        if self.projects.conflicts:
            self.warnings.add("同一原生项目绑定了不同项目，已保留未归属")
        query = (request.get("query") or "").strip().casefold()
        agent, sid = request.get("agent"), request.get("id")
        limit = max(1, min(2000, int(request.get("limit", 100))))
        projects = {}
        items = []
        for item in self.items.values():
            projects[item["projectId"]] = item["project"]
            if request.get("projectId") and item["projectId"] != request["projectId"]:
                continue
            refs = [item] + item["segments"]
            if not any((not agent or agent == r["agent"]) and (not sid or sid == r["id"]) for r in refs):
                continue
            if query and not any(query in v.casefold() for v in
                                 [item["project"], item["title"], item["projectId"], *(r["id"] for r in refs)]):
                continue
            item["segments"].sort(key=lambda r: (r["created_at"], r["id"]))
            # Relative order, not a claim that the agent can resume the session.
            previous = {}
            for ref in item["segments"]:
                prior = previous.get(ref["agent"])
                if prior:
                    ref["previousId"] = prior["id"]
                    prior["latest"] = False
                ref["latest"] = True
                previous[ref["agent"]] = ref
            items.append(item)
        items.sort(key=lambda r: (-r["updated_at"], r["id"]))
        return dict(items=items[:limit], total=len(items), warnings=sorted(self.warnings),
                    projects=sorted([dict(projectId=k, project=v) for k, v in projects.items()],
                                    key=lambda p: p["project"]))


if __name__ == "__main__":
    try:
        response = Inventory().collect(json.load(sys.stdin))
    except ERRORS:
        response = dict(items=[], total=0, projects=[], warnings=["无法读取请求或本地索引"])
    print(json.dumps(response, ensure_ascii=False))
