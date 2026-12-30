"""All fixtures are synthetic and subprocesses get an empty HOME."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "plugin/inventory.py"
ALMA = "Library/Application Support/alma/"
STATE = ".codex/state_5.sqlite"
ORIGIN = "@agentclientprotocol/codex-acp"


def header(thread):
    return ("[Context: <reminder>Authoritative Local DateTime: 2025</reminder>\n\n"
            f"THREAD ID - Your current thread ID is: {thread}.\nBODY_CANARY")


class InventoryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.db(ALMA + "chat_threads.db", """
            create table chat_threads(id,title,metadata,is_incognito,workspace_id,parent_thread_id,created_at,updated_at);
            create table workspaces(id,name,path,parent_workspace_id,remote_host_id,is_session);
            create table thread_trash(thread_id);
            create table chat_messages(thread_id,timestamp,message);
            insert into workspaces values ('work','Workspace','/demo',null,null,0);
            insert into chat_threads values ('parentCode','Root','{}',0,'work',null,1000,1100),
            ('childCode','Branch','{}',0,'work','parentCode',1040,1070),
            ('hiddenCode','PRIVATE','{}',1,null,null,1000,1001);
        """)
        self.db(STATE, """
            create table threads(id,name,title,cwd,project_id,originator,source,thread_source,
                                 first_user_message,created_at,updated_at,archived,rollout_path);
        """)

    def db(self, path, sql, rows=()):
        file = self.home / path
        file.parent.mkdir(exist_ok=True, parents=True)
        db = sqlite3.connect(file)
        if rows:
            db.executemany(sql, rows)
        else:
            db.executescript(sql)
        db.commit()
        db.close()

    def write(self, name, data):
        p = self.home / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data) + "\n")

    def get(self, **filters):
        out = subprocess.check_output([sys.executable, "-B", str(SCRIPT)], text=True,
                                      input=json.dumps(filters), env={"HOME": str(self.home)})
        for secret in ("BODY_CANARY", "PRIVATE", "HIDDEN_TOKEN"):
            self.assertNotIn(secret, out)
        return json.loads(out)

    def test_ownership_and_private(self):
        parent = header("parentCode")
        self.db(ALMA + "chat_threads.db", "insert into chat_messages values (?,?,?)",
                [("childCode", "1970-01-01T00:17:20Z", json.dumps({
                    "role": "user", "parts": [{"type": "text", "text": "branch text"}]}))])
        child = (parent + "\n" + header("childCode")
                 + "\n[Message sent-at: local (= 1970-01-01T00:17:20Z)]\nbranch text")
        self.db(STATE, "insert into threads values (?,?,?,?,?,?,?,?,?,?,?,?,?)", [
            (sid, "Root", body, "/demo", None, ORIGIN, "vscode", kind, body, start, 1200, old, "")
            for sid, kind, body, start, old in [
                ("seg1", None, parent, 1001, 1), ("seg2", "user", parent, 1010, 0),
                ("seg3", None, child, 1120, 0), ("sub", "subagent", parent, 1010, 0),
                ("seg4", None, child, 1020, 0),
                ("badTime", None, child.replace("17:20Z", "17:22Z"), 1045, 0),
                ("badText", None, child.replace("branch text", "other text"), 1045, 0), ("private", None, header("hiddenCode"), 1010, 0),
                ("herdr", None, parent, 1010, 0)]])
        self.write(ALMA + "herdr/agents-seen.json", {"panes": {"a": {"agent_session": {
            "agent": "codex", "kind": "id", "value": "herdr"}}}})
        result = self.get()
        self.assertEqual(result["total"], 3)
        root = self.get(id="seg2", agent="codex")["items"][0]
        self.assertEqual(root["id"], "parentCode")
        self.assertEqual([s["id"] for s in root["segments"]], ["seg1", "seg2"])
        self.assertTrue(root["segments"][0]["archived"])
        self.assertEqual(root["segments"][1]["previousId"],"seg1")
        self.assertTrue(root["segments"][1]["latest"])
        self.assertFalse(root["segments"][0]["latest"])
        self.assertEqual(self.get(id="seg3", agent="codex")["items"][0]["id"], "childCode")
        for sid in ("badTime", "badText", "seg4"):
            self.assertEqual(self.get(id=sid)["total"], 0)
        self.assertEqual(self.get(id="herdr")["items"][0]["agent"], "codex")
        self.assertEqual(self.get(id="seg2", agent="agy")["total"], 0)

    def test_project_and_limit(self):
        self.write(".config/alma-session-hub/projects.json", {"projects": [
            {"id": "one", "name": "Mixed", "roots": ["/demo", "/other"]},
            {"id": "two", "name": "Bound", "bindings": {"codex": ["native"]}}]})
        self.db(STATE, "insert into threads values (?,?,?,?,?,?,?,?,?,?,?,?,?)", [
            ("nativeCode", "password=HIDDEN_TOKEN", "BODY_CANARY", "/other", "native",
             "", "cli", "user", "BODY_CANARY", 1000, 1200, 0, "")])
        self.assertEqual(self.get(query="mixed", limit=1)["total"], 2)
        self.assertEqual(len(self.get(query="mixed", limit=1)["items"]), 1)
        self.assertEqual(self.get(agent="codex")["items"][0]["project"], "Bound")

    def test_detached_workspace_and_cli_delegation(self):
        self.db(ALMA + "chat_threads.db", "update workspaces set is_session=1;")
        self.db(".gemini/antigravity-cli/conversation_summaries.db", """
            create table conversation_summaries(conversation_id,title,workspace_uris,
                project_id,app_data_dir,source,nesting_depth,parent_conversation_id,last_modified_time);
            insert into conversation_summaries values
                ('root','Main','[]','','antigravity-cli','',0,'',1100),
                ('child','Delegated','[]','','antigravity-cli','',0,'',1100),
                ('summary','Generate Conversation Summary','[]','','antigravity-cli','',0,'',1100);
        """)
        for sid, body in [('root', '<context_summary>old</context_summary>\nreplayed\n' + header("parentCode")),
                          ('child', '委派任务，调用子代理')]:
            self.write(".gemini/antigravity-cli/brain/" + sid + "/.system_generated/logs/transcript_full.jsonl",
                       {"type": "USER_INPUT", "source": "USER_EXPLICIT", "status": "DONE", "created_at": 1040,
                        "content": "<USER_REQUEST>" + body + "</USER_REQUEST>"})
        result = self.get(agent="agy")
        self.assertEqual(result["total"], 2)
        self.assertEqual({item["id"] for item in result["items"]}, {"parentCode", "child"})
        self.assertEqual(result["items"][0]["projectId"], "none")

    def test_other_clients(self):
        sid = "00000000-0000-4000-8000-000000000001"
        self.write(".claude/projects/demo/" + sid + ".jsonl", {
            "type": "user", "sessionId": sid, "timestamp": 1060, "cwd": "/demo",
            "message": {"content": header("parentCode")}})
        self.db(".gemini/antigravity/conversation_summaries.db", """
            create table conversation_summaries(conversation_id,title,workspace_uris,
                project_id,app_data_dir,source,nesting_depth,parent_conversation_id,last_modified_time);
            insert into conversation_summaries values ('desktop','Title','["file:///demo"]',
                'id','antigravity','',0,'',1100), ('side','PRIVATE','[]','','antigravity','',1,'desktop',1200);
        """)
        self.write("Library/Application Support/Claude-3p/local-agent-mode-sessions/p/q/info.json",
                   {"sessionId": "local_gateway", "createdAt": 1050, "title": "Gateway",
                    "initialMessage": "BODY_CANARY"})
        self.assertEqual(self.get(agent="claude", id=sid)["items"][0]["agent"], "alma")
        self.assertEqual(self.get(agent="agy")["total"], 1)
        self.assertEqual(self.get(id="local_gateway")["items"][0]["mode"], "gateway")

    def test_conflicting_bindings(self):
        self.write(".config/alma-session-hub/projects.json", {"projects":[
            {"id":"aa","name":"A","bindings":{"alma":["work"]}},
            {"id":"bb","name":"B","bindings":{"alma":["work"]}}]})
        result=self.get()
        self.assertTrue(result["warnings"])
        self.assertTrue(all(i["projectId"]=="none" for i in result["items"]))

    def test_shared_workspace(self):
        self.write(".config/alma-session-hub/projects.json", {"projects":[
            {"id":"aa","name":"A","roots":["/demo"]},
            {"id":"bb","name":"B","roots":["/demo"]}]})
        result=self.get()
        self.assertFalse(any(i["projectId"] in ("aa","bb") for i in result["items"]))

    def test_title_privacy(self):
        names = ["联系 test@example.invalid", "周会 00000000000", "电话 +1 202 555 0131",
                 "示例: /home/demo/private", "Cookie: placeholder", "授权 Authorization: placeholder",
                 "客户 C:\\home\\demo", "示例 ftp://example.invalid", "文档 ~/demo",
                 "隐私 /tmp/demo", "正文\n第二行"]
        self.db(STATE, "insert into threads values (?,?,?,?,?,?,?,?,?,?,?,?,?)", [
            ("demo"+str(i), name, "", "/demo", None, "", "cli", "user", "test", 1000, 1200, 0, "")
            for i, name in enumerate(names)])
        out=self.get(agent="codex")
        self.assertEqual(len(out['items']),len(names))
        self.assertTrue(all(r['title'].startswith('未命名') for r in out['items']))

    def test_hidden_mirrors_and_prompt_prefix(self):
        private=header("hiddenCode")
        self.db(STATE,"insert into threads values (?,?,?,?,?,?,?,?,?,?,?,?,?)",[
            (sid, "hidden title", "", "/demo", None, ORIGIN, source, "user", private, 1001,1020,0,"")
            for sid,source in [("herdrHidden","vscode"),("cliHidden","cli")]]+[
            ("safe", "first words…", "", "/demo", None, "default", "cli","user",
             "first words followed by a personal message",1001,1020,0,"")])
        self.write(ALMA+"herdr/agents-seen.json",{"panes":{"x":{"agent_session":{
            "kind":"id","agent":"codex","value":"herdrHidden"}}}})
        items=self.get(agent="codex")["items"]
        self.assertEqual([r["id"] for r in items],["safe"])
        self.assertTrue(items[0]["title"].startswith("未命名"))
