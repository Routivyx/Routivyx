"""Project information and searchable offline help."""

from i18n import tr
from PyQt6.QtCore import QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout
import dns_backend as backend
from theme import COLORS
from ui_utils import rlabel, ltr_label
from ui_kit import PageHeader, SectionCard, ghost_button, input_field, page_body, scroll_page

LINKS = (
    (tr('وب‌سایت سازنده'), "https://nimaebrahimi.ir/"),
    (tr('نیما گلوبالز'), "https://nimaglobals.ir/"),
    (tr('گیت‌هاب سازنده'), "https://github.com/nima-globals"),
    (tr('وب‌سایت پروژه'), "https://routivyx.github.io/"),
    (tr('مخزن Routivyx'), "https://github.com/Routivyx/Routivyx"),
)


def links_card():
    card = SectionCard(tr('سازنده و پروژه'), "globe")
    for label, url in LINKS:
        row = QHBoxLayout()
        button = ghost_button(label, width=166)
        button.clicked.connect(lambda _, link=url: QDesktopServices.openUrl(QUrl(link)))
        row.addWidget(button)
        row.addStretch()
        row.addWidget(ltr_label(url, 12, COLORS["cyan"]))
        card.body.addLayout(row)
    return card


class AboutPage(QWidget):
    navigate_requested = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        body, column = page_body()
        QVBoxLayout(self).addWidget(scroll_page(body))
        head = PageHeader(tr('دربارهٔ Routivyx'), tr('روتیویکس • استودیوی شبکه برای ویندوز • نسخه {}').format(backend.CURRENT_VERSION), "info")
        head.add_action(ghost_button(tr('راهنما   F1'))).clicked.connect(lambda:self.navigate_requested.emit("help"))
        column.addWidget(head)
        card = SectionCard("Nima Ebrahimi", "sparkle")
        for text in (
            tr('روتیویکس ابزارهای مقایسه و تغییر DNS، بررسی کیفیت اتصال، مدیریت وای‌فای و عیب‌یابی شبکه را در یک پنجره جمع می‌کند.'),
            tr('موتور انتخاب هوشمند روی دستگاه اجرا می‌شود. سرورهای آزمایشی درخواست‌های DNS را دریافت می‌کنند. تنظیمات و تاریخچه در پوشه داده‌های برنامه ذخیره می‌شوند.'),
            tr('برای گزارش مشکل، نسخه برنامه، نسخه ویندوز و مراحل تکرار مشکل را در بخش Issues مخزن بنویسید. پیش از ارسال تصویر، نشانی‌ها و نام شبکه را بپوشانید.'),
        ):
            card.body.addWidget(rlabel(text, 13, COLORS["secondary_text"], wrap=True))
        column.addWidget(card)
        column.addWidget(links_card())
        column.addStretch()


TOPICS = (
    (tr('شروع کار و انتخاب کارت'), tr('از نوار بالا کارت متصل را انتخاب کنید. اگر VPN روشن است، مسیر ویندوز ممکن است از تونل عبور کند. ابتدا نام کارت و دروازه را در کارت‌های شبکه بررسی کنید.'), "net_adapters"),
    (tr('مقایسه بدون تغییر DNS'), tr('در آزمایشگاه، شروع مقایسه را بزنید. ابتدا تعداد پاسخ موفق و بعد میانه زمان را مقایسه کنید. برای مقایسه روزهای مختلف خروجی CSV بگیرید.'), "lab"),
    (tr('انتخاب هوشمند و تغییر خودکار'), tr('دسته مصرف را انتخاب کنید. فقط سنجش تنظیمات را تغییر نمی‌دهد. کلید خودکار اجازه تغییر دوره‌ای DNS را می‌دهد. دو برد متوالی لازم است. خاموش کردن کلید فقط پایش را متوقف می‌کند.'), "auto_mode"),
    (tr('تنظیم دستی'), tr('نام و نشانی سرور مورد اعتماد را ذخیره کنید. سپس از فهرست DNS آن را انتخاب کنید. اگر اعمال تنظیمات خطا داد، برنامه را با دسترسی مدیر اجرا کنید.'), "custom_dns"),
    (tr('بعد از تغییر، سایت‌ها باز نمی‌شوند'), tr('پایش خودکار را خاموش کنید. همان کارت را انتخاب کنید و در تنظیمات، بازیابی DNS قبلی را بزنید. اگر شبکه از DHCP استفاده می‌کند، قطع DNS در داشبورد آن را به حالت خودکار برمی‌گرداند.'), "settings"),
    (tr('وای‌فای، مجوز مکان و اسکن'), tr('در ویندوز به Privacy & security و سپس Location بروید. اگر مایلید، دسترسی مکان را فعال کنید و صفحه را تازه کنید. در صورت توقف سرویس، WLAN AutoConfig را بررسی کنید. اتصال اولیه به شبکه جدید را از ویندوز انجام دهید.'), "wifi"),
    (tr('پینگ بازی هنوز بالاست'), tr('زمان پاسخ DNS فقط زمان یافتن نشانی را نشان می‌دهد. پینگ سرور بازی را جداگانه، یک بار با کابل و یک بار با وای‌فای مقایسه کنید.'), "game_ping"),
    (tr('اعلان‌ها و خروج کامل'), tr('در تنظیمات، اعلان سیستم و هشدار کیفیت را جداگانه کنترل کنید. اگر اجرای پس‌زمینه روشن است، بستن پنجره پایش را متوقف نمی‌کند. برای خروج کامل از منوی آیکون کنار ساعت خارج شوید.'), "settings"),
    (tr('میان‌برها و پشتیبانی'), tr('F1 راهنما، Ctrl+K جست‌وجو، Ctrl+Home داشبورد، Ctrl+B نوار کناری و Alt+Left بازگشت است. برای گزارش خطا وارد صفحه درباره شوید.'), "about"),
)


class HelpPage(QWidget):
    navigate_requested = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        root = QVBoxLayout(self)
        root.addWidget(PageHeader(tr('راهنما'), tr('جست‌وجوی آفلاین و دسترسی مستقیم به ابزارها'), "info"))
        search = input_field(tr('جست‌وجو در راهنما…'))
        root.addWidget(search)
        body, column = page_body()
        root.addWidget(scroll_page(body))
        self.topics = []
        for title, text, target in TOPICS:
            card = SectionCard(title, "info")
            button = card.add_action(ghost_button(tr('باز کردن'), width=108))
            button.clicked.connect(lambda _, key=target:self.navigate_requested.emit(key))
            card.body.addWidget(rlabel(text, 12, COLORS["secondary_text"], wrap=True))
            column.addWidget(card)
            self.topics.append((card, (title + " " + text).casefold()))
        self.empty = rlabel(tr('نتیجه‌ای پیدا نشد. عبارت کوتاه‌تری بنویسید.'), 13, COLORS["muted_text"])
        column.addWidget(self.empty)
        self.empty.hide()
        column.addStretch()
        search.textChanged.connect(self.filter)

    def filter(self, text):
        for card, content in self.topics:
            card.setVisible(text.strip().casefold() in content)
        self.empty.setVisible(all(card.isHidden() for card, _ in self.topics))
