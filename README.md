<div dir="rtl">

# 🚀 نصب خودکار سرور FTP — کراس پلتفرم / Cross-Platform FTP Server Auto Installer

<div dir="ltr">

![Version](https://img.shields.io/badge/version-2.0-blue) ![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20Windows-green) ![License](https://img.shields.io/badge/license-MIT-lightgrey) ![CI](https://github.com/<OWNER>/<REPO>/actions/workflows/ci.yml/badge.svg)

</div>

---

## 📖 فهرست
- [معرفی](#معرفی)
- [ساختار پروژه](#ساختار-پروژه)
- [ویژگی‌ها](#ویژگی‌ها)
- [پیش‌نیازها](#پیش‌نیازها)
- [نحوه استفاده](#نحوه-استفاده)
- [گزینه‌های خط فرمان](#گزینه‌های-خط-فرمان)
- [نمونه‌های کاربردی](#نمونه‌های-کاربردی)
- [پیکربندی پیش‌فرض](#پیکربندی-پیش‌فرض)
- [حذف نصب](#حذف-نصب)
- [تست‌ها](#تست‌ها-testing)
- [توسعه](#توسعه-development)
- [English Documentation](#english-documentation)

---

## معرفی

این پروژه نسخه **۲.۰** اسکریپت نصب خودکار سرور FTP است که حالا **کراس پلتفرم** شده و روی هر دو سیستم‌عامل **لینوکس (اوبونتو/دبیان)** و **ویندوز** بدون مشکل اجرا می‌شود:

- روی **لینوکس** از نرم‌افزار **vsftpd** استفاده می‌کند.
- روی **ویندوز** از **IIS FTP Server** استفاده می‌کند.

هر دو اسکریپت رابط خط فرمان **یکسان و موازی** دارند؛ یعنی اگر طرز استفاده را روی یکی یاد بگیرید، روی دیگری هم بلدید. امکانات مشترک شامل **نصب تعاملی یا غیرتعاملی (CLI)**، **پشتیبانی از FTPS (TLS/SSL)**، **پورت کنترل و محدوده passive سفارشی**، **حالت پیش‌نمایش (dry-run)**، **حالت حذف نصب (uninstall)**، **بررسی‌های پیش‌اجرا**، **تست اتصال پس از نصب** و **لاگ‌گذاری پیشرفته** است.

---

## ساختار پروژه

| فایل | سیستم‌عامل | سرویس FTP | توضیح |
|------|-----------|-----------|-------|
| `ftp-server` | هر دو | خودکار | **لانچر واحد** — تشخیص خودکار OS و فراخوانی اسکریپت مناسب |
| `ftp-server-gui.py` | هر دو | خودکار | **رابط گرافیکی** — Python + **PyQt5** (پوسته‌ی مدرن با QSS) |
| `ftp-server-linux.sh` | لینوکس (اوبونتو/دبیان) | vsftpd | اسکریپت Bash با `sudo` |
| `ftp-server-windows.ps1` | ویندوز 10/11 یا Server 2016+ | IIS FTP | اسکریپت PowerShell با دسترسی Administrator |

---

## ویژگی‌ها

### ویژگی‌های مشترک (هر دو پلتفرم)
- ✅ نصب تعاملی یا کاملاً غیرتعاملی با پارامترهای خط فرمان (مناسب CI/CD)
- ✅ پشتیبانی از **FTPS (TLS/SSL)** با تولید خودکار گواهی self-signed
- ✅ پورت کنترل سفارشی و محدوده پورت passive قابل تنظیم
- ✅ بررسی‌های پیش‌اجرا (Pre-flight) — دسترسی مدیر، OS، فضای دیسک، درگیری پورت
- ✅ حالت **Dry-run** — پیش‌نمایش همه تغییرات بدون اعمال واقعی
- ✅ حالت **Uninstall** — حذف تمیز سرویس، کانفیگ، گواهی و قوانین فایروال
- ✅ تست اتصال پس از نصب
- ✅ فایل کانفیگ خارجی برای تنظیمات پیش‌فرض پایدار
- ✅ لاگ‌گذاری پیشرفته
- ✅ ساختار دایرکتوری یکسان: `Root/ftp` (فقط خواندنی) + `Root/ftp/upload` (خواندنی/نوشتنی)
- ✅ پیکربندی خودکار فایروال (ufw در لینوکس / Windows Firewall در ویندوز)
- ✅ نمایش خلاصه اطلاعات سرور و کاربری پس از نصب

### مخصوص لینوکس
- 🆕 کاربران مجازی (Virtual Users) با PAM و Berkeley DB
- 🆕 پشتیبانی از IPv6
- ✅ مدیریت کاربر سیستمی، پشتیبان‌گیری از کانفیگ vsftpd، فعال‌سازی سرویس در بوت

### مخصوص ویندوز
- ✅ مدیریت کاربر محلی ویندوز با مجوزهای NTFS
- ✅ مدیریت سرویس FTPSVC و سایت IIS

---

## پیش‌نیازها

### لینوکس
- سیستم‌عامل: اوبونتو (یا دبیان) نسخه‌های اخیر
- دسترسی ریشه (root) یا اجرای اسکریپت با `sudo`
- اتصال اینترنت (برای نصب vsftpd و بسته‌های جانبی)
- (برای FTPS) `openssl` — به‌صورت خودکار نصب می‌شود
- (برای Virtual Users) `db-util` و `libdb-dev` — به‌صورت خودکار نصب می‌شوند
- (اختیاری) فایروال `ufw`

### ویندوز
- ویندوز 10/11 **Pro/Enterprise** یا **Windows Server 2016+**
- دسترسی **Administrator** (اجرا به‌صورت Run as Administrator)
- اتصال اینترنت (برای فعال‌سازی ویژگی‌های IIS)

---

## نحوه استفاده

### 🚀 لانچر یکپارچه (توصیه‌شده)

فایل `ftp-server` خودش تشخیص می‌دهد روی کدام سیستم‌عامل هستید و با **همان آرگومان‌ها** اسکریپت مناسب را صدا می‌زند:

<div dir="ltr">

```bash
# لینوکس
chmod +x ftp-server
sudo ./ftp-server --user alice --password 'MyStr0ngPass!' --ftps

# ویندوز (از Git Bash / WSL)
./ftp-server -User alice -Password 'MyStr0ngPass!' -EnableFTPS
```

</div>

> **نکات لانچر:**
> - فلگ‌های لینوکسی به‌صورت خودکار به معادل ویندوزی ترجمه می‌شوند (مثلاً `--user` → `-User` و `--ftps` → `-EnableFTPS`).
> - گزینه‌های مخصوص لینوکس (`--virtual-users` و `--ipv6`) هنگام اجرا روی ویندوز با پیام هشدار نادیده گرفته می‌شوند.
> - روی ویندوز باید از ترمینال **Administrator** اجرا شود.
> - با `./ftp-server --gui` می‌توانید نسخه گرافیکی را باز کنید.

---

### 🖥️ رابط گرافیکی (GUI)

می‌توانید از نسخه گرافیکی کراس پلتفرم هم استفاده کنید:

<div dir="ltr">

```bash
./ftp-server --gui                  # از طریق لانچر
python3 ftp-server-gui.py           # یا مستقیم
```

</div>

**پیش‌نیاز:** پایتون ۳ به‌همراه **PyQt5** — `pip install PyQt5` (روی دبیان/اوبونتو می‌توانید `sudo apt install python3-pyqt5` هم بزنید).

در این پنجره می‌توانید:
- نام کاربری و رمز عبور را وارد کنید (دکمه Show/Hide برای نمایش رمز)
- گزینه‌های **FTPS** و **SFTP** را در هر دو پلتفرم و **Virtual users** و **IPv6** را (فقط لینوکس) فعال کنید
- پورت کنترل و محدوده passive را تنظیم کنید
- حالت **Dry-run** یا **Uninstall** را انتخاب کنید
- با دکمه **Run** اجرا کنید و خروجی زنده و رنگی را ببینید، با **Stop** متوقف کنید یا **Copy command** برای کپی دستور

<p align="center">
  <img src="assets/screenshot-gui-filled.png" alt="ftp-server GUI — فرم پرشده با خروجی رنگی کنسول" width="720">
  <br>
  <em>پنجره‌ی اصلی — فرم پرشده با خروجی زنده و رنگی کنسول</em>
</p>

<p align="center">
  <img src="assets/screenshot-gui.png" alt="ftp-server GUI — فرم پیش‌فرض" width="720">
  <br>
  <em>فرم پیش‌فرض هنگام باز شدن</em>
</p>

> **طراحی:** رابط گرافیکی روی **PyQt5** با استایل‌شیت **QSS** (همان پالت تیره‌ی GitHub) ساخته شده است — چیدمان دوپنلی قابل‌تغییر-اندازه با `QSplitter`، اسکرول نیتیو، hover/فشار/فوکوس برای همه‌ی کنترل‌ها، هدر برند، چیپ‌های وضعیت و نوار وضعیت رنگی. بدون نیاز به xvfb، تست‌های ویجت با `QT_QPA_PLATFORM=offscreen` هم روی سرورهای headless اجرا می‌شوند.

> **دسترسی‌ها:** روی لینوکس در صورت نیاز با pkexec بالا می‌آید (پنجره تأیید). روی ویندوز اگر Administrator نیستید، UAC می‌گیرد و اسکریپت در پنجره جدید اجرا می‌شود. برای Uninstall در لینوکس، GUI را با `sudo` اجرا کنید.

---

### لینوکس
<div dir="ltr">

```bash
# دادن دسترسی اجرا (یک‌بار)
chmod +x ftp-server-linux.sh

# اجرای تعاملی
sudo ./ftp-server-linux.sh

# نصب غیرتعاملی با FTPS — رمز عبور با متغیر محیطی (روی خط فرمان دیده نمی‌شود)
sudo FTP_SERVER_PASSWORD='MyStr0ngPass!' ./ftp-server-linux.sh --user alice --ftps
```

</div>

### ویندوز
<div dir="ltr">

```powershell
# اجرای تعاملی (از PowerShell Administrator)
powershell -ExecutionPolicy Bypass -File ftp-server-windows.ps1

# نصب غیرتعاملی با FTPS — رمز عبور با متغیر محیطی
$env:FTP_SERVER_PASSWORD = 'MyStr0ngPass!'
powershell -ExecutionPolicy Bypass -File ftp-server-windows.ps1 -User alice -EnableFTPS
```

</div>

---

## گزینه‌های خط فرمان

گزینه‌ها در هر دو پلتفرم **معادل** هم هستند:

| لینوکس | ویندوز | توضیح | پیش‌فرض |
|--------|--------|-------|---------|
| `-u, --user <name>` | `-User <name>` | نام کاربری FTP | تعاملی |
| `-p, --password <pass>` | `-Password <pass>` | رمز عبور (غیرتعاملی) | تعاملی |
| `--ftps` | `-EnableFTPS` | فعال‌سازی FTPS با گواهی self-signed | غیرفعال |
| `--sftp` | `-Sftp` | نصب سرور **SFTP** (OpenSSH) به‌جای FTP | غیرفعال |
| `--virtual-users` | — | کاربران مجازی (فقط لینوکس) | غیرفعال |
| `--control-port <port>` | `-ControlPort <port>` | پورت کنترل FTP | `21` |
| `--pasv-min <port>` | `-PasvMinPort <port>` | شروع محدوده پورت passive | `30000` |
| `--pasv-max <port>` | `-PasvMaxPort <port>` | پایان محدوده پورت passive | `31000` |
| `--ipv6` | — | فعال‌سازی IPv6 (فقط لینوکس) | غیرفعال |
| `--dry-run` | `-DryRun` | پیش‌نمایش بدون اعمال تغییرات | غیرفعال |
| `--uninstall` | `-Uninstall` | حذف کامل نصب | — |
| `-y, --yes` | `-Yes` | رد شدن از تأییدیه‌ها (غیرتعاملی) | غیرفعال |
| `--config <file>` | `-ConfigFile <file>` | مسیر فایل کانفیگ خارجی | مسیر پیش‌فرض |
| `-h, --help` | `-Help` | نمایش راهنما | — |
| — | `-FtpHomeBase <path>` | مسیر پایه کاربران (ویندوز) | `C:\ftp` |
| — | `-SiteName <name>` | نام سایت IIS (ویندوز) | `FTP Server` |
| — | `-CertSubject <subject>` | موضوع گواهی FTPS (ویندوز) | `CN=ftp.local` |

> **نکته:** لانچر `ftp-server` هر دو سبک را می‌پذیرد — فلگ‌های لینوکسی (`--user`) به‌صورت خودکار به معادل ویندوزی (`-User`) ترجمه می‌شوند.

---

## نمونه‌های کاربردی

### لینوکس — نصب تعاملی کامل
<div dir="ltr">

```bash
sudo ./ftp-server-linux.sh
```

</div>

### لینوکس — نصب غیرتعاملی با FTPS و رمز عبور
<div dir="ltr">

```bash
sudo ./ftp-server-linux.sh --user alice --password 'W0nderland!' --ftps
```

</div>

### لینوکس — کاربران مجازی + FTPS
<div dir="ltr">

```bash
sudo ./ftp-server-linux.sh --virtual-users --user bob --password 'Builder42' --ftps
```

</div>

### لینوکس — پورت‌های سفارشی و IPv6
<div dir="ltr">

```bash
sudo ./ftp-server-linux.sh --user carol --password 'Pass123' --control-port 2121 --pasv-min 40000 --pasv-max 41000 --ipv6
```

</div>

### لینوکس — پیش‌نمایش تغییرات (بدون اعمال)
<div dir="ltr">

```bash
sudo ./ftp-server-linux.sh --dry-run --user alice
```

</div>

### ویندوز — نصب غیرتعاملی با FTPS و پورت سفارشی
<div dir="ltr">

```powershell
powershell -ExecutionPolicy Bypass -File ftp-server-windows.ps1 -User alice -Password 'W0nderland!' -EnableFTPS -ControlPort 2121 -PasvMinPort 40000 -PasvMaxPort 41000
```

</div>

### ویندوز — پیش‌نمایش تغییرات
<div dir="ltr">

```powershell
powershell -ExecutionPolicy Bypass -File ftp-server-windows.ps1 -DryRun -User alice
```

</div>

---

## پیکربندی پیش‌فرض

می‌توانید تنظیمات پیش‌فرض را در فایل کانفیگ ذخیره کنید تا در هر اجرا به‌صورت خودکار بارگذاری شوند.

### لینوکس — `/etc/ftp-server.conf`
<div dir="ltr">

```bash
PASV_MIN_PORT=30000
PASV_MAX_PORT=31000
CONTROL_PORT=21
ENABLE_FTPS=true
ENABLE_VIRTUAL_USERS=false
ENABLE_IPV6=false
FTPS_CERT_DAYS=3650
FTP_HOME_BASE=/home
```

</div>

### ویندوز — `C:\ProgramData\ftp-server\ftp-server.conf`
<div dir="ltr">

```powershell
$PasvMinPort = 30000
$PasvMaxPort = 31000
$ControlPort = 21
$FtpHomeBase = "C:\ftp"
```

</div>

> **توجه:** پارامترهای خط فرمان بر مقادیر فایل کانفیگ اولویت دارند.

> **توجه ویندوز:** محدودهٔ پورت passive در IIS یک تنظیم **سراسری** است (در بخش `system.ftpServer/firewallSupport`) و روی همهٔ سایت‌های FTP همان سرور اثر می‌گذارد.

---

## حذف نصب

### لینوکس
<div dir="ltr">

```bash
sudo ./ftp-server-linux.sh --uninstall
```

</div>
این دستور سرویس vsftpd را متوقف و غیرفعال می‌کند، بسته vsftpd را پاک می‌کند، فایل‌های کانفیگ، گواهی‌ها و DB کاربران مجازی را حذف و قوانین فایروال را پاک می‌کند.

> **توجه:** کاربران سیستمی و دایرکتوری‌های `/home` آن‌ها حذف نمی‌شوند. برای حذف دستی:
> ```bash
> sudo deluser <username> --remove-home
> ```

### ویندوز
<div dir="ltr">

```powershell
powershell -ExecutionPolicy Bypass -File ftp-server-windows.ps1 -Uninstall
```

</div>
این دستور سرویس FTPSVC را متوقف می‌کند، سایت IIS FTP را حذف می‌کند، قوانین فایروال و گواهی ساخته‌شده را پاک می‌کند.

> **توجه:** کاربر محلی ویندوز و پوشه‌هایش حذف نمی‌شوند. برای حذف دستی:
> ```powershell
> Remove-LocalUser -Name '<username>'
> Remove-Item 'C:\ftp\<username>' -Recurse -Force
> ```

---

## ساختار دایرکتوری پس از نصب

در هر دو پلتفرم، ساختار زیر برای هر کاربر ساخته می‌شود:

<div dir="ltr">

```
<پایه>/
└── <username>/
    └── ftp/          ← فقط خواندنی (ورود کاربر به اینجا)
        └── upload/   ← خواندنی/نوشتنی (آپلود فایل‌ها اینجاست)
```

</div>

> **مجوزها:** دایرکتوری آپلود با `750` ساخته می‌شود (نه `755`) تا سایر کاربران سیستم نتوانند فایل‌های آپلودشده را بخوانند/فهرست کنند.

---

## 🔐 امنیت رمز عبور

- رابط گرافیکی و اسکریپت‌ها رمز عبور را **هرگز روی خط فرمان** نمی‌گذارند — `--password` در `ps aux` و `/proc/<pid>/cmdline` دیده می‌شود.
- رمز از طریق متغیر محیطی **`FTP_SERVER_PASSWORD`** منتقل می‌شود (GUI خودش آن را در `env` پروسه‌ی فرزند می‌گذارد).
- ترتیب اولویت: `--password`/`-Password` > `FTP_SERVER_PASSWORD` > درخواست تعاملی. اسکریپت‌ها هنوز `--password` را برای استفاده‌ی مستقیم CLI می‌پذیرند، اما توصیه‌ی رسمی متغیر محیطی است.

---

## SFTP (جایگزین امن‌تر)

هر دو اسکریپت گزینه‌ی **`--sftp`** (لینوکس) / **`-Sftp`** (ویندوز) دارند که به‌جای FTP، یک سرور **SFTP** نصب می‌کند — بدون رنج پورت passive و دردسر فایروال، روی همان پورت ۲۲:

<div dir="ltr">

```bash
# لینوکس — کاربر قفل‌شده در chroot با internal-sftp
sudo FTP_SERVER_PASSWORD='S3cr3t!' ./ftp-server-linux.sh --user bob --sftp
```

</div>

<div dir="ltr">

```powershell
# ویندوز — OpenSSH Server + internal-sftp
$env:FTP_SERVER_PASSWORD = 'S3cr3t!'
powershell -ExecutionPolicy Bypass -File ftp-server-windows.ps1 -User bob -Sftp
```

</div>

- **لینوکس:** یک گروه `sftpusers` و کاربر با شل `nologin` ساخته می‌شود، بلاک `Match User` به `sshd_config` اضافه می‌شود (چروت به `$SFTP_HOME_BASE/<user>`، فقط `internal-sftp`، بدون port forwarding/X11) و sshd فقط پس از موفقیت `sshd -t` ری‌استارت می‌شود.
- **ویندوز:** قابلیت `OpenSSH.Server` فعال و سرویس `sshd` راه‌اندازی می‌شود؛ `Match User` هم‌ساختار در `%ProgramData%\ssh\sshd_config`.
- محدودیت‌ها: `--sftp` و `--virtual-users` با هم ناسازگارند؛ خروجی (upload) با `770` (لینوکس) ساخته می‌شود.

---

## توزیع (Build/Release)

پروژه شامل **`build-release.py`** است که فقط فایل‌های سورس واقعی را بسته‌بندی می‌کند — `.git`، `.freebuff/` (داده‌های برنامه)، کش‌ها و هر فایل ناشناس در ریشه، **باعث توقف build** می‌شود:

<div dir="ltr">

```bash
python build-release.py            # -> dist/ftp-server-v2.0.zip + .tar.gz
python build-release.py --version 2.0.1 --outdir releases
```

</div>

یک workflow گیت‌هاب (`release.yml`) هم با push تگ `v*` همین آرشیوها را می‌سازد و به GitHub Release پیوست می‌کند.

---

## تست‌ها (Testing)

پروژه یک سوت تست **pytest** دارد که منطق GUI، رفتار ویجت‌ها، اسکریپت‌های Bash/PowerShell و مرزهای امنیتی را ریزبه‌ریز پوشش می‌دهد.

### اجرای تست‌ها

<div dir="ltr">

```bash
# نصب وابستگی‌های تست (یک‌بار) — PyQt5 برای تست‌های GUI
pip install pytest pytest-cov PyQt5

# اجرای کل سوت
python -m pytest

# اجرای دقیق‌تر با نام تست‌ها
python -m pytest -v

# فقط یک بخش (مثلاً امنیت)
python -m pytest tests/test_security.py -v

# پوشش کد (نیازمند pytest-cov)
pip install pytest-cov
python -m pytest --cov --cov-report=term-missing tests/
```

</div>

### ساختار تست‌ها

| فایل | پوشش |
|------|------|
| `tests/test_command_builder.py` | ساخت دستور لینوکس/ویندوز، نگاشت فلگ‌ها، پیش‌فرض‌ها، خطاها، تصمیم‌های ارتقاء دسترسی (pkexec) |
| `tests/test_shlex_quote.py` | نقل‌قول‌دهی برای نمایش دستور؛ حملات تزریق (`;`, `|`, `$()`, بک‌تیک و…) و round-trip با پارسر شل |
| `tests/test_platform.py` | تشخیص سیستم‌عامل، تشخیص Administrator و ارتقاء UAC در ویندوز |
| `tests/test_validation.py` | کران پورت (۱–۶۵۵۳۵)، ترتیب محدوده passive، الزام نام کاربری/رمز در حالت عادی و معافیت Dry-run/Uninstall |
| `tests/test_output_classifier.py` | برچسب‌گذاری رنگی خطوط کنسول و پاک‌سازی دنباله‌های ANSI |
| `tests/test_gui.py` | ساخت پنجره، ماسک رمز عبور، Show/Hide، حالت‌های Dry-run/Uninstall، نوار وضعیت و اسکرول سایدبار |
| `tests/test_gui_edge.py` | مسیرهای لبه: خطاهای `on_run`، توقف/کپی/بستن، پیام‌های سطح دسترسی، استثناهای خروجی، `main()` — با پوشش ~۹۹٪ کد |
| `tests/test_security.py` | اجرا بدون `shell=True`، قرارداد Popen با آرگومان لیستی، رضایت صریح برای Uninstall، ماسک رمز و عدم افشای آن در اسکریپت‌ها |
| `tests/test_linux_script.py` | نحو Bash (`bash -n`)، رفتار `--help`، آرگومان ناشناخته، اعتبار محدوده، امنیت استاتیک (اعتبارسنجی نام کاربری پیش از استفاده، `printf` به‌جای `echo` برای رمز) |
| `tests/test_windows_script.py` | Parse واقعی PowerShell، رگرسیون رفع باگ‌های `$FtpUser` و dry-run thumbprint، انطباق با اسکیمای واقعی IIS، امنیت استاتیک |
| `tests/test_launcher.py` | جدول ترجمه فلگ‌های لانچر، تشخیص `--gui`، اجرای واقعی `--help` تا انتها |
| `tests/test_build_release.py` | بسته‌بندی تمیز: رد کردن فایل‌های ناشناس در ریشه، حذف `.freebuff`/کش‌ها از آرشیو |

### CI/CD (GitHub Actions)
فایل `.github/workflows/ci.yml` سوت کامل را روی **Linux و Windows** اجرا می‌کند: روی لینوکس تست‌های GUI با **PyQt5 و پلتفرم offscreen** (`QT_QPA_PLATFORM=offscreen`) بدون نمایشگر اجرا می‌شوند، پوشش کد گزارش می‌دهد (آستانه `--cov-fail-under=80`) و به Codecov آپلود می‌کند.

### نکات
- تست‌های GUI روی PyQt5 اجرا می‌شوند و در نبود PyQt5 به‌صورت خودکار skip می‌شوند؛ روی CI لینوکس با پلتفرم offscreen بدون نمایشگر واقعی اجرا می‌شوند.
- تست‌های Bash/PowerShell در نبود ابزار skip می‌شوند؛ در ویندوز، bash واقعی Git به‌صورت خودکار پیدا و استفاده می‌شود (نه شیم WSL).
- هیچ تستی سیستم را تغییر نمی‌دهد: اجرای اسکریپت‌ها فقط در حالت `--help` یا `--dry-run` است.

---

## توسعه (Development)

- همهٔ توکن‌های ظاهری (رنگ، فونت، فاصله) در بالای `ftp-server-gui.py` متمرکز شده‌اند — تغییرات را آن‌جا انجام دهید، نه تک‌تک ویجت‌ها.
- لایهٔ منطق (`build_command`، `_validate`، `_classify` و…) را بدون وابستگی به Qt نگه دارید تا قابل تست واحد بماند (ماژول بدون PyQt هم import می‌شود).
- هر اصلاح در `ftp-server-linux.sh` / `ftp-server-windows.ps1` باید با یک تست رگرسیون در `tests/` همراه باشد.
- پیش از commit: `python -m pytest`

---

## 📝 License
MIT — see [LICENSE](LICENSE).

## 🔄 Changelog
- **v2.1.2** — رفع باگ بحرانی GUI: پل ارتباطی thread→GUI (که خروجی زنده و بازگشت دکمه‌ها را از thread کارگر به پنجره می‌رساند) با `QMetaObject.invokeMethod` پیاده شده بود که در PyQt5 با callable کار نمی‌کند (TypeError بی‌صدا خفه می‌شد)؛ نتیجه: بعد از زدن Run هیچ خروجی‌ای نمایش داده نمی‌شد، دکمه Run برای همیشه غیرفعال و وضعیت روی «Running...» قفل می‌ماند و Stop هم کار نمی‌کرد. حالا از یک **سیگنال queued سیگنال `pyqtSignal(object)`** استفاده می‌شود که واقعاً thread-safe است. همچنین `on_stop` حالا مستقیماً فرآیند را terminate می‌کند (قبلاً فقط یک فلگ تنظیم می‌کرد که اگر فرآیند خروجی ندهد هرگز اجرا نمی‌شد). تست‌های رگرسیون واقعی (با event loop واقعی Qt) اضافه شدند: ارسال پیام از thread، بازگشت دکمه‌ها و توقف فرآیند.
- **v2.1.1** — تست‌ها کامل‌تر شدند (۳۰۴ تست): رفع یک باگ واقعی — GUI حالا گزینهٔ SFTP را در ویندوز هم به `-Sftp` نگاشت می‌کند (قبلاً چک‌باکس SFTP در ویندوز بی‌اثر بود)؛ گارد ناسازگاری `-Sftp` + `-EnableFTPS` به اسکریپت ویندوز اضافه شد؛ پوشش `build-release.py` به ۱۰۰٪ رسید (پرش پوشه‌های تودرتو، فایل‌های `.pyc`/`.coverage.*`، پروژهٔ خالی، ورودی غیرفایل/غیردایرکتوری)؛ تست‌های جدید برای assetهای QSS (تیک/فلش)، تمیزکاری uninstall سرویس SFTP ویندوز و آرشیو تمیز
- **v2.1** — رابط گرافیکی به **PyQt5** مهاجرت کرد (از Tkinter): استایل‌شیت QSS با همان پالت GitHub-dark، چیدمان دوپنلی `QSplitter`، hover/فوکوس و اسکرول نیتیو؛ تست‌های ویجت هم به Qt بازنویسی شدند و روی CI لینوکس با `QT_QPA_PLATFORM=offscreen` بدون xvfb اجرا می‌شوند (PyQt5 نصب‌شده روی هر دو پلتفرم). `.gitignore` کامل شد (پوشه‌های ویرایشگر/سیستم‌عامل و فایل‌های پیش‌نمایش رندر).
- **v2.0.3** — امنیت: رمز عبور با متغیر محیطی `FTP_SERVER_PASSWORD` منتقل می‌شود (نه روی خط فرمان)؛ حذف `eval` از تابع `run()` لینوکس (اجرای مستقیم آرایه‌ی Bash — رفع ریسک injection از CN/نام‌کاربری)؛ مجوز آپلود `750`؛ بک‌اند جدید `--sftp` در هر دو پلتفرم (OpenSSH internal-sftp با chroot)؛ اسکریپت بسته‌بندی `build-release.py` که فقط سورس واقعی را پکیج می‌کند (رد `.git`، `.freebuff/`، کش‌ها و هر فایل ناشناس) + workflow تگ `release.yml`؛ اسکریپت‌های PowerShell خالص ASCII ماندند (PS 5.1 بایت‌های غیر-ASCII را به‌عنوان کوتیشن می‌خواند)
- **v2.0.1** — اصلاحات و تست: رفع باگ `$FtpUser` در اسکریپت ویندوز (پایان ناگهانی برنامه)، رفع باگ dry-run در مسیر گواهی FTPS، هم‌ترازی پیکربندی IIS با اسکیمای واقعی (قانون Allow برای ورود FTP + محدودهٔ passive در بخش سراسری)، بازطراحی رابط گرافیکی (چیدمان دوپنلی + Design System)، افزودن سوت pytest (۲۲۵ تست)
- **v2.0** — کراس پلتفرم: نسخه ویندوز (IIS FTP + PowerShell) اضافه شد؛ امکانات FTPS، dry-run، uninstall، پورت سفارشی، بررسی‌های پیش‌اجرا، تست اتصال و لاگ پیشرفته در هر دو پلتفرم
- **v1.0** — نسخه لینوکس: نصب تعاملی، پشتیبان‌گیری، ufw، ساختار دایرکتوری، خلاصه نصب

---

</div>

# English Documentation

## Introduction

This project is the **2.0** version of the FTP Server Auto Installer, now **cross-platform** — it runs on both **Linux (Ubuntu/Debian)** and **Windows** without issues:

- On **Linux** it uses **vsftpd**.
- On **Windows** it uses **IIS FTP Server**.

Both scripts share a **parallel, equivalent CLI**, so once you learn one, you know the other. Shared capabilities include **interactive or non-interactive (CLI) installation**, **FTPS (TLS/SSL) support**, **custom control port and passive range**, **dry-run preview**, **uninstall mode**, **pre-flight checks**, **post-install connection test**, and **enhanced logging**.

## Project Structure

| File | OS | FTP Service | Notes |
|------|----|-------------|-------|
| `ftp-server` | Both | Auto | **Unified launcher** — auto-detects the OS and calls the right script |
| `ftp-server-gui.py` | Both | Auto | **Graphical launcher** — Python + **PyQt5** (modern QSS-styled UI) |
| `ftp-server-linux.sh` | Linux (Ubuntu/Debian) | vsftpd | Bash script, run with `sudo` |
| `ftp-server-windows.ps1` | Windows 10/11 or Server 2016+ | IIS FTP | PowerShell script, run as Administrator |

## Features

### Shared (both platforms)
- Interactive or fully non-interactive install via CLI args (CI/CD friendly)
- FTPS (TLS/SSL) with auto-generated self-signed certificate
- Custom control port and passive port range
- Pre-flight checks (admin rights, OS, disk space, port conflicts)
- Dry-run mode to preview every change without applying it
- Uninstall mode to cleanly remove service, config, certs, and firewall rules
- Post-install connection test
- External config file for persistent defaults
- Enhanced logging
- Identical directory layout: `Root/ftp` (read-only) + `Root/ftp/upload` (read/write)
- Automatic firewall configuration (ufw on Linux / Windows Firewall on Windows)
- Post-install summary with server & user info

### Linux only
- Virtual users (PAM + Berkeley DB)
- IPv6 support
- System user management, vsftpd config backup, boot-time service enable

### Windows only
- Windows local user management with NTFS permissions
- IIS site and FTPSVC service management

## Prerequisites

### Linux
- Ubuntu (or Debian), recent versions
- Root access (`sudo`)
- Internet connection
- `openssl` (for FTPS, auto-installed)
- `db-util`, `libdb-dev` (for virtual users, auto-installed)
- (Optional) `ufw` firewall

### Windows
- Windows 10/11 **Pro/Enterprise** or **Windows Server 2016+**
- **Administrator** privileges
- Internet connection (to enable IIS features)

## Usage

### Unified launcher (recommended)

The `ftp-server` launcher detects the operating system and forwards your **same arguments** to the matching script:

```bash
# Linux
chmod +x ftp-server
sudo ./ftp-server --user alice --password 'MyStr0ngPass!' --ftps

# Windows (from Git Bash / WSL)
./ftp-server -User alice -Password 'MyStr0ngPass!' -EnableFTPS
```

> **Launcher notes:**
> - Linux-style flags are translated to their Windows equivalents automatically (e.g. `--user` → `-User`, `--ftps` → `-EnableFTPS`).
> - Linux-only options (`--virtual-users`, `--ipv6`) are skipped with a warning when running on Windows.
> - On Windows, run it from an elevated **Administrator** terminal.
> - Use `./ftp-server --gui` to open the graphical launcher.

---

### Graphical launcher (GUI)

A cross-platform GUI is also included:

```bash
./ftp-server --gui                  # via the launcher
python3 ftp-server-gui.py           # or directly
```

**Requirement:** Python 3 with **PyQt5** — `pip install PyQt5` (on Debian/Ubuntu you can also `sudo apt install python3-pyqt5`).

From the window you can:
- Enter username and password (Show/Hide toggle)
- Enable **FTPS** and **SFTP** on both platforms; **Virtual users** and **IPv6** on Linux only
- Set the control port and passive port range
- Choose **Dry-run** or **Uninstall** mode
- Press **Run** to execute with live, color-coded output; **Stop** to terminate; **Copy command** to copy the exact command line

<p align="center">
  <img src="assets/screenshot-gui-filled.png" alt="ftp-server GUI — filled form with live color-coded console output" width="720">
  <br>
  <em>Main window — filled form with live, color-coded console output</em>
</p>

<p align="center">
  <img src="assets/screenshot-gui.png" alt="ftp-server GUI — default form" width="720">
  <br>
  <em>Default form on launch</em>
</p>

> **Design:** the GUI is built on **PyQt5** with a **QSS** stylesheet (the same GitHub-dark palette) — resizable two-pane layout via `QSplitter`, native scrolling, hover/pressed/focus states on every control, brand header, status chips and a color-coded status bar. Widget tests run headless too via `QT_QPA_PLATFORM=offscreen` (no xvfb needed).

> **Privileges:** On Linux, installs elevate via pkexec when needed (GUI password prompt). On Windows, a UAC prompt appears when not running as Administrator and the installer runs in its own console. For Uninstall on Linux, run the GUI with `sudo`.

---

### Linux
```bash
chmod +x ftp-server-linux.sh
sudo ./ftp-server-linux.sh
# Non-interactive with FTPS — password via env var (never on the command line)
sudo FTP_SERVER_PASSWORD='MyStr0ngPass!' ./ftp-server-linux.sh --user alice --ftps
```

### Windows
```powershell
powershell -ExecutionPolicy Bypass -File ftp-server-windows.ps1
# Non-interactive with FTPS — password via env var
$env:FTP_SERVER_PASSWORD = 'MyStr0ngPass!'
powershell -ExecutionPolicy Bypass -File ftp-server-windows.ps1 -User alice -EnableFTPS
```

## CLI Options

Options are **equivalent** across platforms:

| Linux | Windows | Description | Default |
|-------|---------|-------------|---------|
| `-u, --user <name>` | `-User <name>` | FTP username | prompt |
| `-p, --password <pass>` | `-Password <pass>` | FTP password (non-interactive) | prompt |
| `--ftps` | `-EnableFTPS` | Enable FTPS with self-signed cert | off |
| `--sftp` | `-Sftp` | Install an **SFTP** (OpenSSH) server instead of FTP | off |
| `--virtual-users` | — | Virtual users (Linux only) | off |
| `--control-port <port>` | `-ControlPort <port>` | FTP control port | `21` |
| `--pasv-min <port>` | `-PasvMinPort <port>` | Passive range start | `30000` |
| `--pasv-max <port>` | `-PasvMaxPort <port>` | Passive range end | `31000` |
| `--ipv6` | — | Enable IPv6 (Linux only) | off |
| `--dry-run` | `-DryRun` | Preview without changes | off |
| `--uninstall` | `-Uninstall` | Remove everything | — |
| `-y, --yes` | `-Yes` | Skip confirmation prompts (non-interactive) | off |
| `--config <file>` | `-ConfigFile <file>` | External config file path | default path |
| `-h, --help` | `-Help` | Show help | — |
| — | `-FtpHomeBase <path>` | Users base path (Windows) | `C:\ftp` |
| — | `-SiteName <name>` | IIS site name (Windows) | `FTP Server` |
| — | `-CertSubject <subject>` | FTPS cert subject (Windows) | `CN=ftp.local` |

> **Note:** the `ftp-server` launcher accepts either style — Linux flags (`--user`) are translated to their Windows equivalents (`-User`) automatically.

## Examples

### Linux — interactive install
```bash
sudo ./ftp-server-linux.sh
```

### Linux — non-interactive with FTPS
```bash
sudo ./ftp-server-linux.sh --user alice --password 'W0nderland!' --ftps
```

### Linux — virtual users + FTPS
```bash
sudo ./ftp-server-linux.sh --virtual-users --user bob --password 'Builder42' --ftps
```

### Linux — custom ports and IPv6
```bash
sudo ./ftp-server-linux.sh --user carol --password 'Pass123' --control-port 2121 --pasv-min 40000 --pasv-max 41000 --ipv6
```

### Linux — dry-run preview
```bash
sudo ./ftp-server-linux.sh --dry-run --user alice
```

### Windows — non-interactive with FTPS and custom ports
```powershell
powershell -ExecutionPolicy Bypass -File ftp-server-windows.ps1 -User alice -Password 'W0nderland!' -EnableFTPS -ControlPort 2121 -PasvMinPort 40000 -PasvMaxPort 41000
```

### Windows — dry-run preview
```powershell
powershell -ExecutionPolicy Bypass -File ftp-server-windows.ps1 -DryRun -User alice
```

## Default Configuration

Persistent defaults can be stored in an external config file, loaded automatically on every run.

### Linux — `/etc/ftp-server.conf`
```bash
PASV_MIN_PORT=30000
PASV_MAX_PORT=31000
CONTROL_PORT=21
ENABLE_FTPS=true
ENABLE_VIRTUAL_USERS=false
ENABLE_IPV6=false
FTPS_CERT_DAYS=3650
FTP_HOME_BASE=/home
```

### Windows — `C:\ProgramData\ftp-server\ftp-server.conf`
```powershell
$PasvMinPort = 30000
$PasvMaxPort = 31000
$ControlPort = 21
$FtpHomeBase = "C:\ftp"
```

> **Note:** CLI arguments take precedence over config file values.

> **Windows note:** on IIS the passive port range is a **global** setting (in `system.ftpServer/firewallSupport`) and affects every FTP site on the machine.

## Uninstall

### Linux
```bash
sudo ./ftp-server-linux.sh --uninstall
```
Stops and disables vsftpd, purges the package, removes configs, certs, and the virtual-user DB, and cleans up firewall rules.

> **Note:** System users and their `/home` directories are preserved. Remove manually with:
> ```bash
> sudo deluser <username> --remove-home
> ```

### Windows
```powershell
powershell -ExecutionPolicy Bypass -File ftp-server-windows.ps1 -Uninstall
```
Stops the FTPSVC service, removes the IIS FTP site, firewall rules, and the generated certificate.

> **Note:** The local Windows user and its folders are preserved. Remove manually with:
> ```powershell
> Remove-LocalUser -Name '<username>'
> Remove-Item 'C:\ftp\<username>' -Recurse -Force
> ```

## Directory Layout After Install

On both platforms, each user gets:

```
<base>/
└── <username>/
    └── ftp/          ← read-only (users land here)
        └── upload/   ← read/write (uploads go here)
```

> **Permissions:** the upload directory is created as `750` (not `755`) so other system users cannot list/read uploaded files.

## Password Security

- The GUI and the scripts never place the password on the command line — `--password` is visible in `ps aux` and `/proc/<pid>/cmdline`. It is delivered through the **`FTP_SERVER_PASSWORD`** environment variable (the GUI sets it on the child process's `env`).
- Precedence: `--password`/`-Password` switch > `FTP_SERVER_PASSWORD` > interactive prompt. The scripts still accept `--password` for direct CLI use, but the env var is the recommended path.

## SFTP (more secure alternative)

Both scripts offer **`--sftp`** (Linux) / **`-Sftp`** (Windows) to install an **SFTP** server instead of FTP — no passive port range, no firewall gymnastics, single port 22:

```bash
# Linux — chrooted user with internal-sftp
sudo FTP_SERVER_PASSWORD='S3cr3t!' ./ftp-server-linux.sh --user bob --sftp
```

```powershell
# Windows — OpenSSH Server + internal-sftp
$env:FTP_SERVER_PASSWORD = 'S3cr3t!'
powershell -ExecutionPolicy Bypass -File ftp-server-windows.ps1 -User bob -Sftp
```

- **Linux:** creates an `sftpusers` group and a `nologin`-shell user, appends a `Match User` block to `sshd_config` (chroot to `$SFTP_HOME_BASE/<user>`, `internal-sftp` only, no port forwarding/X11), and restarts sshd only after `sshd -t` validates the config.
- **Windows:** installs the `OpenSSH.Server` capability and starts `sshd`; the same `Match User` block goes into `%ProgramData%\ssh\sshd_config`.
- Constraints: `--sftp` conflicts with `--virtual-users`; the upload directory is `770` (Linux).

## Build / Release

The repo ships **`build-release.py`**, which packages only the real project sources — `.git`, `.freebuff/` (app data), caches, and any unknown file in the project root **abort the build**:

```bash
python build-release.py            # -> dist/ftp-server-v2.0.zip + .tar.gz
python build-release.py --version 2.0.1 --outdir releases
```

A GitHub workflow (`release.yml`) builds the same archives on a `v*` tag push and attaches them to a GitHub Release.

## Testing

The project ships a **pytest** suite covering the GUI logic, widget behaviour, the Bash/PowerShell installers, and security boundaries.

```bash
pip install pytest pytest-cov PyQt5   # PyQt5 is required for the GUI tests
python -m pytest                  # full suite
python -m pytest -v               # verbose
python -m pytest tests/test_security.py -v
pip install pytest-cov
python -m pytest --cov --cov-report=term-missing tests/
```

| File | Covers |
|------|--------|
| `tests/test_command_builder.py` | Linux/Windows command construction, flag mapping, defaults, errors, pkexec elevation decisions |
| `tests/test_shlex_quote.py` | Display-command quoting; injection attempts (`;`, `|`, `$()`, backticks, …) and shell-parser round-trips |
| `tests/test_platform.py` | OS detection, Windows admin detection, UAC elevation |
| `tests/test_validation.py` | Port bounds (1–65535), passive-range ordering, credential requirements and Dry-run/Uninstall exemptions |
| `tests/test_output_classifier.py` | Console line colour tags and ANSI-sequence stripping |
| `tests/test_gui.py` | Window construction, password masking, Show/Hide, Dry-run/Uninstall modes, status bar, sidebar scrolling |
| `tests/test_gui_edge.py` | Edge paths: `on_run` failures, stop/copy/close, privilege messages, output-plumbing exceptions, `main()` — drives the module to ~99% statement coverage |
| `tests/test_security.py` | No `shell=True`, argv-list Popen contract, explicit Uninstall consent, secret masking, no password disclosure in backends |
| `tests/test_linux_script.py` | Bash syntax, `--help`, unknown args, range validation, static security layout (username validated before use, `printf` instead of `echo` for passwords) |
| `tests/test_windows_script.py` | Real PowerShell parse, regressions for the `$FtpUser`/dry-run-thumbprint fixes, real IIS-schema conformance, static security |
| `tests/test_launcher.py` | Launcher flag-translation table, `--gui` detection, real `--help` integration |
| `tests/test_build_release.py` | Clean packaging: rejects unknown root files, keeps `.freebuff`/caches out of the archives |

**CI/CD:** `.github/workflows/ci.yml` runs the full suite on **Linux and Windows** — on Linux the GUI tests run on PyQt5 with the **offscreen** platform (`QT_QPA_PLATFORM=offscreen`, no display needed), enforces a coverage floor (`--cov-fail-under=80`), and uploads reports to Codecov.

**Notes:** GUI tests skip automatically when PyQt5 is unavailable; Bash/PowerShell tests skip when the tools are absent (on Windows a working Git-Bash is located automatically, avoiding the WSL shim); no test ever modifies the system — script runs use `--help`/`--dry-run` only.

## Development

- All visual tokens (colors, fonts, spacing) live in the design-token block at the top of `ftp-server-gui.py` — change the system there, not per-widget.
- Keep the logic layer (`build_command`, `_validate`, `_classify`, …) free of Qt dependencies so it stays unit-testable (the module imports fine without PyQt5).
- Any fix to `ftp-server-linux.sh` / `ftp-server-windows.ps1` should come with a regression test in `tests/`.
- Run the suite before committing: `python -m pytest`

## License
MIT — see [LICENSE](LICENSE).

## Changelog
- **v2.1.2** — Critical GUI fix: the worker-thread→GUI bridge (which streams live output and restores the Run/Stop buttons after the process finishes) was built on `QMetaObject.invokeMethod` with a plain Python callable, which PyQt5 does not support — it silently raised `TypeError` inside a `try/except`, so no output ever reached the console, Run stayed disabled forever, the status bar was stuck on “Running…”, and Stop did nothing. It now uses a real **queued `pyqtSignal(object)`**, which is genuinely thread-safe. `on_stop` also terminates the process directly instead of only setting a flag (the old code never fired when the process produced no output). Added real-event-loop regression tests: worker→GUI message delivery, button restoration, and process termination on Stop.
- **v2.1.1** — Test suite completed (304 tests): fixed a real bug — the GUI now maps SFTP to `-Sftp` on Windows too (previously the SFTP checkbox silently did nothing on Windows); added a `-Sftp` + `-EnableFTPS` mutual-exclusion guard to the Windows script; `build-release.py` now at 100% coverage (nested skip dirs, `.pyc`/`.coverage.*` pruning, empty-project error, non-file/non-dir entry); new tests for the QSS assets (checkmark/arrows), Windows SFTP-uninstall cleanup and clean archives
- **v2.1** — GUI migrated from Tkinter to **PyQt5**: QSS stylesheet with the same GitHub-dark palette, resizable `QSplitter` two-pane layout, hover/focus states and native scrolling; widget tests rewritten for Qt and now run on Linux CI via `QT_QPA_PLATFORM=offscreen` (no xvfb; PyQt5 installed on both platforms). `.gitignore` completed (editor/OS folders and render-preview artifacts).
- **v2.0.3** — Security hardening: password now travels via the `FTP_SERVER_PASSWORD` env var (GUI sets it on the child process) instead of `--password` in argv; removed the `eval` from the Linux `run()` (now executes Bash argv arrays, killing the CN/username injection vector) and converted **every** `run` call site to argv-array form (a leftover `run "apt update -y"` style call would have failed with exit 127); new runtime regression tests execute all run() statements against stub binaries in real non-dry-run mode; upload dir tightened to `750`; new `--sftp` backend on both platforms (OpenSSH internal-sftp, chrooted); new `build-release.py` that only packages real sources (rejects `.git`, `.freebuff/`, caches and any stray file) plus a `release.yml` tag workflow; PowerShell scripts kept pure ASCII (PS 5.1 misreads non-ASCII bytes as quotes)
- **v2.0.2** — Coverage & CI: added `.coveragerc` (the old `--cov=ftp-server-gui` command reported no data), new edge-path test file `tests/test_gui_edge.py` (33 tests, GUI module now ~99% statement / 99% branch coverage), GitHub Actions workflow `.github/workflows/ci.yml` (Linux+xvfb / Windows, `--cov-fail-under=90`, Codecov upload), headless-safe GUI test fixture
- **v2.0.1** — Bugfixes & tests: fixed the `$FtpUser` crash in the Windows script (abrupt termination), fixed the dry-run crash on the FTPS certificate path, aligned the IIS config writes with the real IIS schema (added the FTP authorization Allow rule; moved the passive range to the global section), redesigned the GUI (two-pane layout + design system), added the pytest suite (225 tests)
- **v2.0** — Cross-platform: added the Windows version (IIS FTP + PowerShell); FTPS, dry-run, uninstall, custom ports, pre-flight checks, connection test, and enhanced logging on both platforms
- **v1.0** — Linux version: interactive install, backup, ufw, directory structure, summary
