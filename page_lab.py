
from i18n import tr
from PyQt6.QtWidgets import QVBoxLayout, QHBoxLayout, QWidget, QProgressBar
from PyQt6.QtCore import pyqtSignal, Qt
from ui_kit import PageHeader, DataTable, primary_button, ghost_button, input_field
from ui_utils import rlabel
from theme import COLORS
from tasks import run_task
from resolver_lab import measure


class ResolverLab(QWidget):
    navigate_requested = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        root = QVBoxLayout(self)
        root.setSpacing(14)
        head = PageHeader(tr('آزمایشگاه DNS'), tr('سه پرس‌وجو از هر سرور اصلی، شامل سرورهای دستی'), "activity")
        self.start = head.add_action(primary_button(tr('شروع مقایسه'),icon="bolt",width=152))
        self.start.clicked.connect(self.compare)
        root.addWidget(head)
        root.addWidget(rlabel(tr('دامنه‌های آزمایش    example.com   •   iana.org   •   python.org'),12,COLORS["secondary_text"]))
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.setStyleSheet(f"QProgressBar {{border:none;background:{COLORS['track_bg']};border-radius:3px}} QProgressBar::chunk {{background:{COLORS['primary_lime']};border-radius:3px}}")
        self.progress.setValue(0)
        root.addWidget(self.progress)
        self.note = rlabel(tr('برای رتبه‌بندی، اول تعداد پاسخ‌های موفق و بعد میانهٔ زمان پاسخ را می‌سنجیم.'),13,COLORS["primary_lime"])
        root.addWidget(self.note)
        tools = QHBoxLayout()
        field = input_field(tr('جست‌وجوی نام یا آدرس'))
        tools.addWidget(field,1)
        export = ghost_button(tr('ذخیره CSV'))
        tools.addWidget(export)
        catalog = ghost_button(tr('فهرست سرورها'))
        catalog.clicked.connect(lambda:self.navigate_requested.emit("dns_list"))
        tools.addWidget(catalog)
        root.addLayout(tools)
        self.table = DataTable([(tr('رتبه'),70),(tr('سرور'),0),("IPv4",158),(tr('پاسخ‌ها'),85),(tr('میانه (ms)'),120),(tr('دامنه تغییر (ms)'),144)],row_height=40)
        self.export = export
        self.export.setEnabled(False)
        self.result_note = self.note.text()
        self.task = None
        field.textChanged.connect(self.filter_results)
        self.field = field
        export.clicked.connect(lambda:self.table.export_csv("Routivyx.csv"))
        root.addWidget(self.table)
        root.addWidget(rlabel(tr('این آزمایش DNS سیستم را تغییر نمی‌دهد. پاسخ سریع، صحت محتوا یا کاهش پینگ بازی را تضمین نمی‌کند.'),11,COLORS["secondary_text"],wrap=True))

    def filter_results(self, text):
        self.table.filter(text)
        self.export.setEnabled(self.table.rowCount() > 0)
        if self.table.row_count():
            self.note.setText(self.result_note if self.table.rowCount() else tr('نتیجه‌ای پیدا نشد. جست‌وجو را تغییر دهید.'))

    def compare(self):
        if self.task is not None:
            self.task.cancel()
            self.start.setEnabled(False)
            self.note.setText(tr('در حال توقف…'))
            return
        self.start.setText(tr('توقف مقایسه'))
        self.export.setEnabled(False)
        self.progress.setValue(0)
        self.table.set_rows([])
        self.field.clear()
        self.note.setText(tr('در حال دریافت پاسخ…'))
        self.task = run_task(self, measure, custom=True, on_progress=self.tick, on_done=self.done, on_error=self.failed)
        self.task.finished.connect(self._finished)

    def _finished(self):
        if self.task is not None and self.task.is_cancelled():
            self.note.setText(tr('مقایسه متوقف شد. برای اجرای دوباره، شروع مقایسه را بزنید.'))
            self.progress.setValue(0)
            self.table.set_rows([])
            self.export.setEnabled(False)
        self.task = None
        self.start.setText(tr('شروع مقایسه'))
        self.start.setEnabled(True)

    def tick(self,p):
        self.progress.setValue(int(p[0]*100/p[1]))
        self.note.setText(tr('{} از {} سرور بررسی شد').format(p[0], p[1]))

    def failed(self,msg):
        self.note.setText(msg)

    def done(self,rows):
        self.progress.setValue(100)
        self.note.setText(tr('بهترین نتیجه    {}   •   {} ms').format(rows[0]['name'], rows[0]['ms']) if rows and rows[0]["hits"] == 3 else tr('هیچ سروری به هر سه درخواست پاسخ معتبر نداد.'))
        header = self.table.horizontalHeader()
        if header is not None:
            header.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self.table.set_rows([[i+1,r["name"],r["address"],f"{r['hits']}/3",r["ms"] or "—",r["spread"] if r["spread"] is not None else "—"] for i,r in enumerate(rows)],
                            colors={i:COLORS["danger"] for i,r in enumerate(rows) if not r["hits"]})
        self.result_note = self.note.text()
        self.filter_results(self.field.text())
