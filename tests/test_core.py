import tempfile
import time
import socket
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from sentinel.config import Settings, LIVE_TARGETS, DEMO_TARGETS, Target
from sentinel.probe import public_addresses, validate, probe, Result, RejectedTarget, synthetic
from sentinel.store import Store
from sentinel.app import create_app

def dns_response(ip):
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    return (family, socket.SOCK_STREAM, 6, "", (ip, 443, 0, 0) if family == socket.AF_INET6 else (ip, 443))

class ProbeTests(unittest.TestCase):
    def test_only_exact_operator_catalog(self):
        self.assertEqual(validate(LIVE_TARGETS[0].url).hostname, "nero-commerce.vercel.app")
        for u in ("http://nero-commerce.vercel.app/", "https://127.0.0.1/",
                  "https://nero-commerce.vercel.app/admin", "file:///etc/passwd",
                  "https://nero-commerce.vercel.app/?url=other"):
            with self.subTest(u=u), self.assertRaises(RejectedTarget):
                validate(u)
    def test_nonpublic_dns_rejected(self):
        for ip in ("127.0.0.1","10.0.0.1","169.254.169.254","192.168.0.1","100.64.0.1",
                   "::1","fc00::1","fe80::1","::ffff:127.0.0.1","224.0.0.1"):
            with self.subTest(ip=ip), self.assertRaises(RejectedTarget):
                public_addresses("test", lambda *a, **k: [dns_response(ip)])
    def test_mixed_answers_fail_closed(self):
        with self.assertRaises(RejectedTarget):
            public_addresses("test", lambda *a, **k: [dns_response("93.184.216.34"),dns_response("127.0.0.1")])
    def test_public_address_accepted(self):
        self.assertEqual(public_addresses("test",lambda *a,**k:[dns_response("93.184.216.34")])[0][1][0],"93.184.216.34")
    def test_rejected_never_connects(self):
        with patch("sentinel.probe.PinnedHTTPS") as conn:
            r=probe(Target("bad","Bad","API","https://127.0.0.1/"))
            self.assertFalse(r.ok); conn.assert_not_called()
    def test_redirect_is_not_followed_and_body_not_read(self):
        response=MagicMock(status=302)
        with patch("sentinel.probe.public_addresses",return_value=[(socket.AF_INET,("93.184.216.34",443))]),patch("sentinel.probe.PinnedHTTPS") as cls:
            conn=cls.return_value;conn.getresponse.return_value=response
            result=probe(LIVE_TARGETS[0])
            self.assertFalse(result.ok);self.assertEqual(result.status_code,302)
            conn.request.assert_called_once();response.read.assert_not_called();conn.close.assert_called_once()
            self.assertEqual(cls.call_args.args[0],"nero-commerce.vercel.app")
    def test_ok_response_and_timeout(self):
        with patch("sentinel.probe.public_addresses",return_value=[(socket.AF_INET,("93.184.216.34",443))]),patch("sentinel.probe.PinnedHTTPS") as cls:
            conn=cls.return_value;conn.getresponse.return_value=MagicMock(status=200)
            self.assertTrue(probe(LIVE_TARGETS[0]).ok)
            conn.getresponse.side_effect=TimeoutError
            self.assertIsNone(probe(LIVE_TARGETS[0]).latency_ms)
    def test_demo_is_deterministic_and_offline(self):
        with patch("sentinel.probe.PinnedHTTPS") as conn:
            self.assertEqual(synthetic(DEMO_TARGETS[0],100),synthetic(DEMO_TARGETS[0],100))
            conn.assert_not_called()

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.s=Store(Path(self.tmp.name)/"test.db")
        self.target=DEMO_TARGETS[0];self.now=1_800_000_000
        self.good=Result(True,100,200,"OK");self.bad=Result(False,None,None,"Error")
    def tearDown(self):
        self.s.engine.dispose();self.tmp.cleanup()
    def snap(self,t=None,hours=24):
        return self.s.snapshot((self.target,),t or self.now,hours,300,"demo")
    def test_empty_and_missing_data_are_null(self):
        m=self.snap()["monitors"][0]
        self.assertEqual(m["status"],"unknown")
        self.assertIsNone(m["availability"]);self.assertIsNone(m["latency_ms"])
        self.assertTrue(all(b["count"]==0 and b["latency_ms"] is None for b in m["series"]))
    def test_two_failures_two_recoveries_idempotent(self):
        at=self.now-900
        self.s.record(self.target.id,at,self.bad)
        self.assertEqual(self.snap(at)["incidents"],[])
        self.assertEqual(self.snap(at)["monitors"][0]["status"],"degraded")
        self.s.record(self.target.id,at+300,self.bad)
        self.assertFalse(self.s.record(self.target.id,at+300,self.bad))
        self.assertEqual(len(self.snap(at+300)["incidents"]),1)
        self.assertEqual(self.snap(at+300)["monitors"][0]["status"],"down")
        self.s.record(self.target.id,at+600,self.good)
        self.assertIsNone(self.snap(at+600)["incidents"][0]["resolved_at"])
        self.s.record(self.target.id,at+900,self.good)
        res=self.snap()
        self.assertIsNotNone(res["incidents"][0]["resolved_at"])
        self.assertEqual(res["monitors"][0]["availability"],50)
        self.assertEqual(res["monitors"][0]["latency_ms"],100)
        self.assertEqual(res["monitors"][0]["samples"],4)
    def test_stale_and_retention(self):
        self.s.record(self.target.id,self.now-1000,self.good)
        self.assertEqual(self.snap()["monitors"][0]["status"],"unknown")
        self.s.prune(self.now+31*86400)
        self.assertIsNone(self.s.last_timestamp(self.target.id))
    def test_persistence_and_separation(self):
        self.s.record(self.target.id,self.now,self.good)
        self.assertEqual(self.s.last_timestamp(self.target.id),self.now)
        second=Store(Path(self.tmp.name)/"test.db")
        self.assertEqual(second.last_timestamp(self.target.id),self.now)
        second.engine.dispose()
        self.assertNotEqual(Settings("demo",300,Path(self.tmp.name)).db_path,Settings("live",300,Path(self.tmp.name)).db_path)
    def test_seed_once_and_buckets(self):
        self.s.seed_demo((self.target,),self.now,300)
        n=self.snap()["monitors"][0]["samples"]
        self.s.seed_demo((self.target,),self.now,300)
        self.assertEqual(self.snap()["monitors"][0]["samples"],n)
        self.assertEqual(len(self.snap()["monitors"][0]["series"]),48)
        self.assertEqual(len(self.snap(hours=168)["monitors"][0]["series"]),56)

class ApiTests(unittest.TestCase):
    def test_live_empty_and_public_routes_read_only(self):
        with tempfile.TemporaryDirectory() as d, patch("sentinel.app.probe") as remote:
            app=create_app(Settings("live",300,Path(d),False))
            with TestClient(app) as client:
                self.assertEqual(client.get("/api/v1/health").json()["mode"],"live")
                r=client.get("/api/v1/overview?hours=24&url=https://127.0.0.1")
                self.assertEqual(r.status_code,200)
                self.assertTrue(all(m["samples"]==0 and m["status"]=="unknown" for m in r.json()["monitors"]))
                self.assertEqual(r.headers["cache-control"],"no-store")
                self.assertEqual(r.headers["x-frame-options"],"DENY")
                self.assertEqual(client.get("/api/v1/overview?hours=10000").status_code,422)
                self.assertEqual(client.post("/api/v1/overview",json={"url":"https://127.0.0.1"}).status_code,405)
                self.assertEqual(client.post("/api/v1/monitors",json={"url":"https://127.0.0.1"}).status_code,404)
                remote.assert_not_called()
    def test_demo_and_rate_limit(self):
        with tempfile.TemporaryDirectory() as d, patch("sentinel.app.probe") as remote:
            app=create_app(Settings("demo",300,Path(d),False))
            with TestClient(app) as client:
                r=client.get("/api/v1/overview")
                self.assertEqual(r.status_code,200)
                data=r.json();self.assertEqual(data["mode"],"demo")
                self.assertEqual(len(data["monitors"]),4)
                self.assertTrue(all(m["samples"]>0 and m["url"] is None for m in data["monitors"]))
                for _ in range(59):
                    self.assertEqual(client.get("/api/v1/overview").status_code,200)
                self.assertEqual(client.get("/api/v1/overview").status_code,429)
                remote.assert_not_called()
    def test_scheduler_uses_only_operator_catalog(self):
        with tempfile.TemporaryDirectory() as d, patch("sentinel.app.probe",return_value=Result(True,123,200,"OK")) as remote:
            app=create_app(Settings("live",300,Path(d),True))
            with TestClient(app) as client:
                for _ in range(100):
                    if all(app.state.store.last_timestamp(t.id) is not None for t in LIVE_TARGETS):
                        break
                    time.sleep(0.02)
                self.assertEqual([c.args[0] for c in remote.call_args_list],list(LIVE_TARGETS))
                snapshot=client.get("/api/v1/overview").json()
                self.assertTrue(all(m["samples"]==1 and m["status"]=="up" for m in snapshot["monitors"]))

    def test_brand_assets(self):
        with tempfile.TemporaryDirectory() as d:
            with TestClient(create_app(Settings("live",300,Path(d),False))) as client:
                for path,mime in (("/favicon.ico","image/x-icon"),("/nero-original.webp","image/webp"),("/nero-signature-mark.svg","image/svg+xml")):
                    response=client.get(path)
                    self.assertEqual(response.status_code,200)
                    self.assertTrue(response.headers["content-type"].startswith(mime))
                    self.assertTrue(response.content)

    def test_invalid_settings(self):
        for mode,interval in (("other",300),("demo",1),("live",3601)):
            with self.assertRaises(ValueError): Settings(mode,interval,Path("data"))

if __name__=="__main__": unittest.main()
