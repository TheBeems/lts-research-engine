import http.client
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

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
            client.request("POST", "/api", json.dumps(dict(action=action, data=data or {})),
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
        self.call("boot", {"junk":"x"*140000}, status=413)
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
