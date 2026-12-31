"""Construction and navigation smoke test. Run with --self-test."""
import sys
from PyQt6.QtCore import QThread, Qt
from PyQt6.QtGui import QIcon
import dns_backend as backend
from main_window import MainWindow
from ui_kit import SegmentedTabs, DataTable


def check_ui(app):
    errors = []
    def report(typ,value,tb):
        errors.append(str(value))
        if sys.stderr:
            sys.__excepthook__(typ,value,tb)
    from unittest.mock import patch
    real_start = QThread.start
    with (patch.object(sys, "excepthook", report),
          patch.object(QThread, "start", lambda *_: None),
          patch.object(MainWindow, "_setup_tray", lambda *_: None),
          patch.object(MainWindow, "_setup_hotkeys", lambda *_: None)):
        with (patch.object(backend, "get_system_proxy", return_value={}),
              patch.object(backend, "get_default_adapter", return_value="Ethernet"),
              patch.object(backend, "list_active_adapters", return_value=[{"name": "Ethernet", "is_wifi": False}])):
            check_pages(app, real_start)
    if errors:
        raise RuntimeError(errors)


def check_pages(app, real_start):
    from i18n import ENGLISH, ui_direction
    from welcome import LanguagePicker
    from PyQt6.QtWidgets import QPushButton, QLabel, QLineEdit
    import re
    picker = LanguagePicker(backend.resource_path("assets/icon_256.png"))
    picker.findChildren(QPushButton)[0 if ENGLISH else 1].click()
    assert picker.language == ("en" if ENGLISH else "fa")
    assert app.layoutDirection() == ui_direction()
    window = MainWindow()
    window.resize(1120,700)
    window.show()
    assert not QIcon(backend.resource_path("icon.ico")).pixmap(32,32).isNull()
    assert set(window.page_classes) == set(window.page_order)
    for key in window.page_order:
        window._navigate(key)
        app.processEvents()
        assert window.stack.currentWidget() == window.views[key]
        assert window.pages[key].layoutDirection() == ui_direction(), key
        if ENGLISH:
            for child in window.pages[key].findChildren((QPushButton, QLabel, QLineEdit)):
                text = child.placeholderText() if isinstance(child, QLineEdit) else child.text()
                if text != "فارسی" and child.isVisible():
                    assert not re.search(r"[آ-ی]", text), (key, child.__class__.__name__)
        for tabs in window.pages[key].findChildren(SegmentedTabs):
            for i in range(len(tabs.buttons)):
                tabs.set_current(i)
                app.processEvents()
                assert tabs.current()==i
    table = DataTable([("Number",100)])
    table.set_rows([[23],[3],[51]],["a","b","c"])
    table.sortItems(0,Qt.SortOrder.AscendingOrder)
    table.setCurrentCell(0,0)
    assert table.selected_payload()=="b"
    table.filter("5")
    assert table.selected_payload() is None
    table.setCurrentCell(0,0)
    assert table.selected_payload()=="c"
    table.set_rows([["=SUM(1,2)"]], ["new"])
    assert table.selected_payload() is None
    assert table._csv_value(table.item(0, 0)) == "'=SUM(1,2)"
    check_journeys(app, window, real_start)
    window.hide()

def check_journeys(app, window, real_start):
    import csv
    import os
    from unittest.mock import patch
    from PyQt6.QtWidgets import QMessageBox, QFileDialog
    from PyQt6.QtTest import QTest
    from services import AUTO_ENGINE, DNS_SERVICE
    from widgets_basic import ToggleSwitch
    from signals import GLOBAL_SIGNALS
    from tasks import Task
    from resolver_lab import measure as lab_measure

    tools = window.pages["net_tools"]
    assert not tools._copy_public.isEnabled()
    tools._dns_ready(["192.0.2.42"])
    assert tools._dns_copy.isEnabled()
    tools._dns_ready([])
    assert not tools._dns_copy.isEnabled()
    tools._public_ready("192.0.2.42")
    assert tools._copy_public.isEnabled()
    tools._public_ready(None)
    assert not tools._copy_public.isEnabled() and tools._ip_refresh.isEnabled()
    game = window.pages["game_ping"]
    card_game = game.cards[-1]
    card_game._on_done([80] * len(card_game.rows))
    card_game._on_done([25] * len(card_game.rows))
    assert card_game.best_ping() == 25
    assert game.avg_chip.value_label.text() == "25 ms"
    wifi = window.pages["wifi"]
    wifi._on_current(dict(ssid="Test", signal=82, channel=11, band="2.4"))
    assert wifi.disconnect_button.isEnabled()
    wifi._on_current(dict(error="location", interface="Wi-Fi"))
    assert not wifi.location.isHidden()
    assert not wifi.disconnect_button.isEnabled()
    assert wifi.tile_channel.value_label.text() == "—"
    security = window.pages["security"]
    security._on_firewall_state({})
    public = security.profile_tiles["Public"]
    assert not public.switch.isEnabled()
    security._on_firewall_state({"Public": {"enabled": True}})
    with patch("page_security.confirm", return_value=False), patch("page_security.run_task") as change:
        public.switch._toggle()
        change.assert_not_called()
        assert public.switch.isChecked()

    dashboard = window.pages["dashboard"]
    window._navigate("dashboard")
    for width in (1366, 1000, 1120):
        window.resize(width, 700)
        for _ in range(4):
            app.processEvents()
        assert dashboard.horizontalScrollBar().maximum() == 0, width
    section = dashboard.fav_section
    section.manage_requested.emit()
    assert window.current_key == "dns_list"
    catalog = window.pages["dns_list"]
    catalog._search_input.setText("no-such-dns")
    assert not catalog.empty.isHidden()
    catalog._search_input.setText("1.1.1.1")
    assert not catalog.empty.isVisible()
    catalog._search_input.clear()
    star = catalog.stars["google"]
    star.click()
    assert "google" not in backend.load_settings()["favorites"]
    assert not any(d["key"] == "google" for d in section.slots[:-1])
    backend.save_ping_history("google", [0.21, 0.44])
    star.click()
    assert section._cards[0].spark.data[-2:] == [0.21, 0.44]
    assert section.slots[0]["key"] == "google"
    window.back()
    assert window.current_key == "dashboard"

    palette = window.palette
    palette.open_palette()
    for query in ("zzz-no-matches", "zzz-no-matches-more"):
        palette.input.setText(query)
        assert palette.results_layout.count() == 1
    palette.input.setText("benchmark")
    assert palette.results_layout.count() == len(palette._rows)
    palette._activate_current()
    assert window.current_key == "lab"
    lab = window.pages["lab"]
    assert not lab.export.isEnabled()

    def answer(*args, **kwargs):
        return dict(rcode=0, answers=[dict(type="A")], elapsed_ms=12)
    # Run only the lab task on a real QThread. All DNS replies are local fixtures.
    with patch.object(Task, "start", lambda t: real_start(t) if t._fn is lab_measure else None), patch("netkit.dnsq.query", side_effect=answer):
        for cancel in (True, False):
            lab.start.click()
            if cancel:
                lab.start.click()
            assert lab.task.wait(5000)
            app.processEvents()
            assert lab.task is None and lab.start.isEnabled()
            assert lab.export.isEnabled() != cancel
    lab.field.setText("no-matches")
    assert not lab.export.isEnabled()
    lab.field.setText("8.8.8.8")
    assert lab.export.isEnabled()
    path = os.path.join(os.environ["APPDATA"], "lab.csv")
    with patch.object(QFileDialog, "getSaveFileName", return_value=(path, "CSV")):
        lab.export.click()
    with open(path, encoding="utf-8-sig", newline="") as f:
        data = list(csv.reader(f))
    assert len(data) == 2 and data[1][2] == "8.8.8.8"
    window._navigate("custom_dns")
    custom = window.pages["custom_dns"]
    custom.name_edit.setText("Local")
    with patch.object(QMessageBox, "warning") as warn:
        custom.dns1_edit.setText("999.9.9.9")
        custom.store_btn.click()
        assert warn.call_count == 1
        custom.dns1_edit.setText("192.0.2.1")
        with patch.object(backend, "save_custom_dns", return_value=False):
            custom.save_btn.click()
        assert warn.call_count == 2 and not getattr(custom, "_apply_worker", None)
        custom.store_btn.click()
    assert backend.load_custom_dns()[0]["primary"] == "192.0.2.1"
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
        custom._delete_saved(backend.load_custom_dns()[0])
    assert backend.load_custom_dns() == []

    switch = ToggleSwitch(False)
    QTest.mouseClick(switch, Qt.MouseButton.RightButton)
    assert not switch.isChecked()
    QTest.keyClick(switch, Qt.Key.Key_Space)
    assert switch.isChecked()
    card = dashboard.current_card
    with patch.object(DNS_SERVICE, "state", "connected"), patch.object(card, "_started_at", 100.0), patch("cards_connection._time.monotonic", return_value=3761.0):
        card._tick_duration()
        assert "01:01:01" in card.stat_duration.value_lbl.text()

    AUTO_ENGINE.set_enabled(True)
    AUTO_ENGINE.run_analysis()
    worker = AUTO_ENGINE._analysis_worker
    worker.finished_analysis.emit(([], dict(name="Google", ms=12, key="google"), True, "test", "1.1.1.1"))
    assert AUTO_ENGINE.candidate == ("test", "1.1.1.1", "google")
    GLOBAL_SIGNALS.adapter_changed.emit("test-adapter")
    worker.finished_analysis.emit(([], dict(name="Google", ms=12, key="google"), True, "test", "1.1.1.1"))
    assert AUTO_ENGINE.candidate is None
    AUTO_ENGINE.set_enabled(False)
