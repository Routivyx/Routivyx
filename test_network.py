"""Offline tests. No changes to the host network or user settings."""
import os
import tempfile
import unittest
from unittest.mock import patch

import dns_backend as db
from resolver_lab import measure
from netkit import dnsq


class NetworkTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ,APPDATA=folder))
        for field in ("CUSTOM_DNS_PATH","SETTINGS_PATH","PING_HISTORY_PATH","STATS_DB_PATH"):
            self.enterContext(patch.object(db,field,os.path.join(folder,field)))
        self.enterContext(patch.object(db,"is_admin",return_value=True))
        self.enterContext(patch.object(db,"IS_WINDOWS",True))
        self.enterContext(patch.object(db,"log_and_report_error"))
        self.run_cmd=self.enterContext(patch.object(db,"run_cmd",return_value=(0,"")))

    def test_custom_dns_name_survives_translation(self):
        from i18n import tr
        self.assertTrue(db.save_custom_dns([dict(name="تنظیمات", primary="192.0.2.1",
                                                category="Custom", location="User defined")]))
        entry = db.load_custom_dns()[0]
        self.assertEqual(entry["name"], "تنظیمات")
        self.assertEqual(entry["category"], tr("سفارشی"))
        self.assertEqual(entry["location"], tr("تعریف‌شده توسط کاربر"))

    def test_dns_invalid(self):
        self.assertFalse(db.set_dns("2001:db8::1",adapter="Mock")[0])
        self.assertFalse(db.set_dns("1.1.1.1","300.0.0.1","Mock")[0])
        self.run_cmd.assert_not_called()

    def test_queued_change_requires_same_active_adapter(self):
        from workers import DNSChangeWorker
        with patch.object(db, "get_active_adapter_override", return_value="LAN") as selected, \
             patch.object(db, "list_active_adapters", return_value=[{"name": "LAN"}]) as active:
            change = DNSChangeWorker()
            self.assertTrue(change.target_is_active())
            selected.return_value = "VPN"
            self.assertFalse(change.target_is_active())
            selected.return_value = "LAN"
            active.return_value = []
            self.assertFalse(change.target_is_active())

    def test_no_access(self):
        with patch.object(db,"is_admin",return_value=False):
            self.assertFalse(db.set_dns("1.1.1.1",adapter="Mock")[0])
        self.run_cmd.assert_not_called()

    def test_backup_and_restore(self):
        with patch.object(db,"get_dns_mode_and_ips",side_effect=[("dhcp",["10.0.0.1"]), ("static",["1.1.1.1","1.0.0.1"])]):
            self.assertTrue(db.set_dns("1.1.1.1","1.0.0.1","Mock")[0])
        self.assertEqual(db.previous_dns("Mock"),[])
        self.assertIsNone(db.previous_dns("Other"))
        with patch.object(db,"get_dns_mode_and_ips",side_effect=[("static",["1.1.1.1","1.0.0.1"]), ("dhcp",["10.0.0.1"])]):
            self.assertTrue(db.restore_dns("Mock",[])[0])
        self.assertEqual(self.run_cmd.call_args.args[0][-1],"dhcp")
        self.assertFalse(db.restore_dns("Mock",[])[0])

    def test_wrong_readback_rolls_back(self):
        states = [("dhcp", []), ("static", ["1.0.0.1", "1.1.1.1"]), ("dhcp", [])]
        with patch.object(db, "get_dns_mode_and_ips", side_effect=states):
            self.assertFalse(db.set_dns("1.1.1.1", "1.0.0.1", "Mock")[0])
        self.assertEqual(self.run_cmd.call_args.args[0][-1], "dhcp")
        self.assertIsNone(db.previous_dns("Mock"))

    def test_unverified_rollback_keeps_recovery(self):
        states = [("static", ["9.9.9.9"]), ("static", ["9.9.9.9"]), ("none", [])]
        with patch.object(db, "get_dns_mode_and_ips", side_effect=states):
            self.assertFalse(db.reset_dns("Mock"))
        self.assertEqual(db.previous_dns("Mock"), ["9.9.9.9"])

    def test_bad_snapshot_blocks_change(self):
        self.run_cmd.return_value = (0, 'Interface "Mock"\nStatic DNS Servers: 999.0.0.1\n')
        self.assertFalse(db.reset_dns("Mock"))
        self.run_cmd.assert_called_once()

    def test_secondary_failure_rolls_back(self):
        self.run_cmd.side_effect=[(0,""),(1,"failure"),(0,"")]
        with patch.object(db,"get_dns_mode_and_ips",return_value=("static",["10.0.0.1"])):
            self.assertFalse(db.set_dns("1.1.1.1","1.0.0.1","Mock")[0])
        self.assertIn("10.0.0.1",self.run_cmd.call_args.args[0])

    def test_rollback_preserves_undo(self):
        db.store.save_json(db._BACKUP, {"Mock": ["9.9.9.9"]})
        self.run_cmd.side_effect = [(1,"failure"),(0,"")]
        with patch.object(db,"get_dns_mode_and_ips",return_value=("dhcp",[])):
            self.assertFalse(db.set_dns("1.1.1.1",adapter="Mock")[0])
        self.assertEqual(db.previous_dns("Mock"), ["9.9.9.9"])

    def test_unreadable_data_is_preserved(self):
        from pathlib import Path
        backup = Path(db.store.path_for(db._BACKUP))
        for content in ("{", "null", '{"Mock":[123]}'):
            backup.write_text(content)
            Path(db.CUSTOM_DNS_PATH).write_text(content)
            with patch.object(db,"get_dns_mode_and_ips",return_value=("dhcp",[])):
                self.assertFalse(db.set_dns("1.1.1.1",adapter="Mock")[0])
            self.assertIsNone(db.add_custom_dns("A","1.1.1.1",""))
            self.assertEqual(Path(db.CUSTOM_DNS_PATH).read_text(),content)
            self.assertEqual(backup.read_text(),content)
        self.run_cmd.assert_not_called()

    def test_custom_write_failure(self):
        with patch.object(db.os,"replace",side_effect=PermissionError):
            self.assertIsNone(db.add_custom_dns("A","1.1.1.1",""))
        self.assertEqual(db.load_custom_dns(),[])

    def test_unknown_mode(self):
        with patch.object(db,"get_dns_mode_and_ips",return_value=("none",[])):
            self.assertFalse(db.reset_dns("Mock"))
        self.run_cmd.assert_not_called()

    def test_adapter_specific_dns(self):
        self.run_cmd.return_value = (0, "Ethernet adapter LAN 2:\n  DNS Servers : 9.9.9.9\n"
                                       "Ethernet adapter LAN:\n  DNS Servers : 1.1.1.1\n")
        self.assertEqual(db.get_current_dns_ips("LAN"), ["1.1.1.1"])
        self.assertEqual(db.get_current_dns_ips("Missing"), [])

    def test_local_dns(self):
        self.run_cmd.return_value=(0,'Interface "Mock 1.2.3.4"\nStatic DNS Servers: 10.0.0.1\n')
        info=db.get_active_dns_info("Mock")
        self.assertTrue(info["connected"])
        self.assertEqual(info["item"]["primary"],"10.0.0.1")

    def test_save_only(self):
        db.add_custom_dns("Test","192.168.1.1","")
        db.add_custom_dns("Test","192.168.1.1","1.1.1.1")
        db.save_settings(last_connected="Test")
        db.save_settings(last_connected=None)
        self.assertIsNone(db.load_settings()["last_connected"])
        db.reset_settings()
        self.assertEqual(len(db.load_custom_dns()),1)
        self.run_cmd.assert_not_called()

    def test_settings_recovery(self):
        from pathlib import Path
        path = Path(db.SETTINGS_PATH)
        path.write_text("[]")
        self.assertIsNone(db.save_settings(auto_mode=True))
        self.assertEqual(path.read_text(), "[]")
        path.write_text('{"auto_mode":"false","auto_seconds":0,"retention_days":-1,"favorites":[]}')
        settings = db.load_settings()
        self.assertFalse(settings["auto_mode"])
        self.assertEqual(settings["auto_seconds"], 60)
        self.assertEqual(settings["retention_days"], 7)
        self.assertEqual(db.catalog_as_list(settings["favorites"]), [])

    def test_retention_boundary(self):
        with patch.object(db.time, "time", return_value=1000000):
            db.record_ping_sample("old", "Old", 5)
        with patch.object(db.time, "time", return_value=1000001):
            db.record_ping_sample("keep", "Keep", None)
        with patch.object(db.time, "time", return_value=1000001 + 7 * 86400):
            db.purge_old_ping_samples(7)
            self.assertEqual(db.get_ping_samples(30), [(1000001, "keep", "Keep", None)])

    def test_no_recording(self):
        db.save_settings(record_stats=False)
        db.save_ping_history("demo",[1.0])
        db.record_ping_sample("demo","Demo",10)
        self.assertFalse(os.path.exists(db.PING_HISTORY_PATH))
        self.assertFalse(os.path.exists(db.STATS_DB_PATH))

    def test_real_answers_only(self):
        def query(name,server,timeout):
            if server=="8.8.8.8":
                raise dnsq.DNSError("timeout")
            return dict(rcode=0,answers=[dict(type="A")],elapsed_ms=9.3)
        with patch.object(dnsq,"query",side_effect=query):
            result=measure(["google","cloudflare"])
            self.assertEqual([r["hits"] for r in result],[3,0])
            self.assertEqual(db.best_resolver(["google","cloudflare"]),("cloudflare",9))

    def test_reject_empty(self):
        with patch.object(dnsq,"query",return_value=dict(rcode=0,answers=[])):
            self.assertEqual(db.best_resolver(["google"]),(None,None))


if __name__=="__main__":
    unittest.main()
