# نصب خودکار سرور FTP با vsftpd در اوبونتو / FTP Server Auto Installer (vsftpd - Ubuntu)

---

### معرفی
این اسکریپت شل (Bash) به صورت خودکار سرور FTP با استفاده از نرم‌افزار محبوب و امن **vsftpd** را روی سیستم‌عامل اوبونتو نصب و پیکربندی می‌کند. هدف از این اسکریپت، ساده‌سازی فرآیند راه‌اندازی یک سرور FTP با تنظیمات امن و استاندارد، ایجاد کاربر اختصاصی FTP، و آماده‌سازی ساختار دایرکتوری مناسب است.

با استفاده از این اسکریپت، دیگر نیازی نیست مراحل زمان‌بر نصب، پیکربندی و راه‌اندازی دستی را انجام دهید، بلکه کافی است آن را اجرا کنید و نام کاربری FTP را وارد نمایید تا به صورت خودکار همه مراحل انجام شود.

---

### ویژگی‌ها
- بررسی دسترسی ریشه (root) برای جلوگیری از اجرای غیرمجاز
- بروزرسانی خودکار لیست بسته‌ها و نصب بسته vsftpd
- تهیه نسخه پشتیبان از فایل پیکربندی اصلی vsftpd پیش از هر تغییر
- نوشتن پیکربندی جدید استاندارد و امن برای سرویس vsftpd
- دریافت نام کاربری FTP با اعتبارسنجی برای جلوگیری از ورودی‌های نامعتبر
- ایجاد کاربر جدید در صورت عدم وجود، یا استفاده از کاربر موجود
- ساختاردهی دایرکتوری FTP در مسیر `/home/username/ftp` و زیرشاخه‌ها با مجوزهای مناسب
- تنظیم مجوزهای دسترسی به گونه‌ای که امنیت حفظ شود ولی کاربر بتواند فایل آپلود کند
- راه‌اندازی مجدد سرویس vsftpd و فعال‌سازی آن در هنگام بوت سیستم
- پیکربندی فایروال (ufw) برای باز کردن پورت‌های مورد نیاز FTP به صورت خودکار
- نمایش خلاصه اطلاعات سرور و کاربری پس از پایان نصب

---

### پیش‌نیازها
- سیستم عامل: اوبونتو (Ubuntu) نسخه‌های اخیر
- دسترسی ریشه (root) یا اجرای اسکریپت با `sudo`
- اتصال اینترنت برای بروزرسانی بسته‌ها و نصب vsftpd
- (اختیاری) نصب و فعال بودن فایروال ufw برای مدیریت خودکار پورت‌ها

---

### نحوه استفاده
1. ابتدا اسکریپت را در سرور خود ذخیره کنید، مثلا با نام `ftp_auto_installer.sh`.
2. به ترمینال دسترسی ریشه یا sudo داشته باشید.
3. دسترسی های لازم را به اسکریپت بدهید
4. اسکریپت را با دستور زیر اجرا کنید:
   sudo bash ftp_auto_installer.sh 

---

### Introduction
This Bash script automatically installs and configures an FTP server using the popular and secure **vsftpd** software on Ubuntu operating systems. The purpose of this script is to simplify the process of setting up an FTP server with secure and standard configurations, create a dedicated FTP user, and prepare a proper directory structure.

By using this script, you no longer need to perform time-consuming manual installation, configuration, and setup steps. Just run it and enter the FTP username, and all the steps will be done automatically.

---

### Features
- Checks for root access to prevent unauthorized execution
- Automatically updates package lists and installs the vsftpd package
- Creates a backup of the original vsftpd configuration file before any changes
- Writes a new secure and standard configuration for the vsftpd service
- Prompts for an FTP username with validation to prevent invalid inputs
- Creates a new user if it does not exist, or uses the existing user
- Structures the FTP directory at `/home/username/ftp` and its subdirectories with appropriate permissions
- Sets permissions to maintain security while allowing the user to upload files
- Restarts the vsftpd service and enables it to start at system boot
- Configures the firewall (ufw) to automatically open necessary FTP ports
- Displays a summary of server and user information after installation

---

### Prerequisites
- Operating system: Recent versions of Ubuntu
- Root access or running the script with `sudo`
- Internet connection for package updates and vsftpd installation
- (Optional) ufw firewall installed and enabled for automatic port management

---

### Usage
1. Save the script on your server, for example as `ftp_auto_installer.sh`.
2. Make sure you have root or sudo access in the terminal.
3. Give the script the necessary execution permissions.
4. Run the script with the following command:
   bash
   sudo bash ftp_auto_installer.sh
