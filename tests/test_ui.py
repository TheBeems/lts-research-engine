import http.client
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from lts_research.workspace_data import usage
from lts_research.store import Store
from lts_research.ui_cli import create


class LocalEditor(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)/"settings"
        self.server = create(self.directory)
        self.addCleanup(self.server.server_close)
        thread = Thread(target=self.server.serve_forever, args=(.02,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def call(self, action, data=None, headers=None, status=200):
        client = http.client.HTTPConnection(self.server.host, timeout=5)
        try:
            # Denied requests are rejected before the body is read. An unread payload can
            # reset the Windows socket before the status reaches the client.
            body = b"" if status in (403, 413) else json.dumps(dict(action=action, data=data or {}))
            client.request("POST", "/api", body,
                           {"Origin":self.server.origin, "X-Session":self.server.key,
                            "Content-Type":"application/json"} | (headers or {}))
            response = client.getresponse()
            self.assertEqual(response.status, status)
            self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            return json.loads(response.read() or b"null")
        finally:
            client.close()

    def test_denied_before_open(self):
        for headers in [{"Origin":"https://unrelated.example"}, {"Host":"localhost"},
                        {"X-Session":"other"}, {"Content-Type":"text/plain"}]:
            self.call("boot",headers=headers,status=403)
        self.assertFalse(self.directory.exists())
        # Reject the declared length before reading any body. Sending a large unread body
        # can reset the Windows socket before the client receives the 413 status.
        self.call("boot", headers={"Content-Length":"140000"}, status=413)
        self.assertFalse(self.directory.exists())

    def test_settings_share_revisions(self):
        app = self.call("boot")
        self.assertEqual(app["blank"]["providers"], [])
        self.assertFalse(app["blank"]["localLean"]["enabled"])
        for template in app["profiles"]:
            rec = self.call("load", dict(kind="profile", id=template["id"]))
            data = dict(kind="profile", settings=rec["settings"])
            self.assertFalse(self.call("preview",data)["localLean"]["effective"])
            self.call("save",dict(data,id=rec["id"],revision=1),status=400)
        personal = self.call("save",dict(kind="profile",settings=app["blank"]))
        req = dict(kind="profile",id=personal["id"],revision=1,settings=personal["settings"])
        with Store(self.directory) as db:
            db.save("profile", dict(personal["settings"],name="Other editor"),key=personal["id"],expected=1)
        self.assertIn("Stale",self.call("save",req,status=400)["error"])
        self.assertEqual(self.call("load",req)["settings"]["name"],"Other editor")
        self.call("save",dict(req,settings=dict(req["settings"],tokens="secret")),status=400)

    def test_no_read_or_execution_api(self):
        self.call("read", {"kind":"profile","file":"settings.sqlite3"},status=400)
        self.call("start", {"kind":"profile"},status=400)
        self.call("save", {"kind":"unknown","settings":{}},status=400)

    def test_select_requires_current_preview(self):
        new = self.call("save", dict(kind="team", settings=self.call("boot")["solo"] | {"name":"My solo"}))
        choices = dict(teamId=new["id"],profileId="formalization",researchMode="quick",
                       searchStrategy="counterexample")
        preview = self.call("run", dict(choices=choices))
        self.call("save",dict(kind="team",settings=new["settings"] | {"name":"Revised"},
                              id=new["id"],revision=1))
        self.call("select",dict(choices=choices,digest=preview["digest"]),status=400)
        self.assertEqual(self.call("boot")["selected"]["teamId"],"balanced")
        updated = self.call("run", dict(choices=choices))
        self.assertEqual(self.call("select",dict(choices=choices,digest=updated["digest"])), updated)
        self.assertFalse(updated["execution"])

    def test_denial_precedes_private_file_access(self):
        self.server.workspace.vault = self.directory
        self.server.workspace.snapshot = self.directory/"unknown"
        app = self.call("boot")
        key = self.call("save",dict(kind="profile",settings=app["blank"]))["id"]
        with Store(self.directory) as db:
            run = db.bind(dict(profileId=key), action="select")
        request = dict(digest=run["digest"])
        with patch("lts_research.workspace_data.archive") as open_archive, \
                patch("lts_research.workspace_data.read_snapshot") as open_snapshot:
            self.call("history",request,status=400)
            self.call("research",dict(request,action="search"),status=400)
            self.call("dashboard",dict(digest=app["selected"]["digest"]),status=400)
            self.assertIn("catalogueIssue",self.call("dashboard",request))
            open_archive.assert_not_called()
            open_snapshot.assert_not_called()

    def test_exact_pins_required_to_inspect(self):
        """LTS risk: a stale target can replace the inspected assignment."""
        data = dict(digest=self.call("boot")["selected"]["digest"])
        cat = self.call("research",dict(data,action="search"))
        request = dict(data, action="target",
                       target=cat["rows"][0]["id"])
        for bad in (None, "0"*64):
            self.call("research",dict(request,pin=bad),status=400)
        result = self.call("research",dict(request,pin=cat["pin"]))
        self.assertEqual(result["id"], request["target"])
        self.call("research", dict(request, pin=cat["pin"], action="simulate"), status=400)

    def test_usage_excludes_cache_and_missing_counters(self):
        class Records:
            def read(self, ref):
                return dict(actor=dict(role="lead"), facts=dict(level="none",mechanism="test"),
                            usage=dict(input=100,output=8,cached=ref))
        with patch("lts_research.workspace_data.recent",return_value=[None,25]):
            data = usage(Records())
            self.assertEqual((data["known"],data["sample"],data["tokens"]),(1,2,83))

    def test_team_preview_rejects_stale_profile_grants(self):
        boot = self.call("boot")
        req = dict(kind="team",settings=boot["baseTeam"],source=boot["selected"]["profileDigest"])
        self.assertIsNone(self.call("preview",req)["workers"]["proof_reviewer"]["moduleRole"])
        with Store(self.directory) as db:
            db.bind(dict(profileId="deep-research"),action="select")
        self.call("preview",req,status=400)
