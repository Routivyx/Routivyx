import unittest
from unittest.mock import patch
from resolver_lab import rank
from netkit import wifi


class SmartTests(unittest.TestCase):
    def compare(self, ms, hits=3, spread=0):
        rows = [dict(key="a", address="a", hits=3, ms=50, spread=0),
                dict(key="b", address="b", hits=hits, ms=ms, spread=spread)]
        return rank(rows, "a")[1]

    def test_margin_and_jitter(self):
        self.assertFalse(self.compare(44))
        self.assertFalse(self.compare(40, spread=20))
        self.assertTrue(self.compare(40))

    def test_failures(self):
        self.assertFalse(self.compare(1, hits=2))
        self.assertEqual(rank([], None), (None, False))

    def test_interfaces(self):
        data = wifi.parse_interface("""Name : off
State : disconnected
Name : Wi-Fi
SSID : Test 90%
AP BSSID : 11:22:33:44:55:66
Band : 6 GHz
Channel : 5
Signal : 74%
Radio type : 802.11ax""")
        self.assertEqual((data["interface"],data["band"],data["signal"],data["radio"]),
                         ("Wi-Fi","6 GHz",74,"802.11ax"))
        self.assertEqual(data["bssid"], "11:22:33:44:55:66")

    def test_location(self):
        with patch.object(wifi, "IS_WINDOWS", True), patch.object(wifi, "run", return_value=(1,"ms-settings:privacy-location")), patch.object(wifi, "ps_json",return_value=[dict(interface="Wi-Fi",status="Up")]):
            self.assertEqual(wifi.current_connection(),dict(interface="Wi-Fi",status="Up",error="location"))

    def test_access_points(self):
        scan = """SSID 1 : Test
 BSSID 1 : 11:22:33:44:55:66
 Signal : 20%
 Channel : 1
 BSSID 2 : 22:33:44:55:66:77
 Signal : 85%
 Channel : 44"""
        with patch.object(wifi,"IS_WINDOWS",True), patch.object(wifi,"run",return_value=(0,scan)), patch.object(wifi,"list_profiles",return_value=[]):
            rows = wifi.scan_networks()
            self.assertEqual([(r["signal"],r["channel"]) for r in rows],[(85,44),(20,1)])

    def test_tray_icon(self):
        import dns_backend
        with patch("PyQt6.QtWidgets.QApplication.instance") as instance, patch.object(dns_backend, "load_settings",return_value={}):
            tray = instance.return_value.routivyx_tray
            self.assertTrue(dns_backend.notify("title", "body"))
            tray.showMessage.assert_called_once_with("title", "body", tray.icon(), 5000)
