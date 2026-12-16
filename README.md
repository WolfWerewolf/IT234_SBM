# Smart Building Maintenance

ระบบแจ้งซ่อมอุปกรณ์ในอาคาร พัฒนาด้วย Flask + SQLite

## สมาชิก

| ชื่อ-นามสกุล | หน้าที่ |
|---|---|
| Suttipong Koomsiri | ทำทุกส่วน (หัวหน้าโครงงาน) |

## ER Diagram

![ER Diagram](docs/er_diagram.png)

## วิธีติดตั้ง

ต้องมี Python 3.10 ขึ้นไป

```bash
# (แนะนำ) สร้าง virtual environment
python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

# ติดตั้งแพ็กเกจ
pip install -r requirements.txt
```

## วิธีสร้างฐานข้อมูล

```bash
python scripts/init_db.py
```

สคริปต์จะอ่าน `database/schema.sql` แล้วสร้างไฟล์ `Smart_Office.db` ไว้ที่ root ของโปรเจกต์ พร้อมใส่ข้อมูลตัวอย่าง (mock data)
สามารถรันจากโฟลเดอร์ไหนก็ได้ เพราะสคริปต์อ้างอิง path จากตำแหน่งไฟล์เอง

## วิธีรัน

```bash
python app.py
```

จากนั้นเปิดเบราว์เซอร์ไปที่ http://127.0.0.1:5000

## โครงสร้างโฟลเดอร์

```
IT234_SBM/
├── app.py                  # ไฟล์หลักรัน Flask
├── Smart_Office.db         # ฐานข้อมูล SQLite
├── requirements.txt        # รายการแพ็กเกจ Python
├── README.md
├── .gitignore
├── database/
│   ├── schema.sql          # คำสั่ง CREATE TABLE
│   └── er_diagram.dbml     # โค้ด ER สำหรับ dbdiagram.io
├── scripts/
│   └── init_db.py          # สร้าง Smart_Office.db + ใส่ mock data
├── templates/              # ไฟล์ HTML (Jinja2)
│   ├── base.html
│   └── partials/           # ชิ้นส่วนที่ใช้ซ้ำ เช่น navbar, flash message
├── static/
│   ├── css/
│   └── img/
└── docs/
    ├── er_diagram.png      # ภาพ ER จาก dbdiagram.io
    └── screenshots/        # ภาพหน้าจอสำหรับรายงาน
```

## ลิงก์เว็บที่ deploy

- PythonAnywhere: https://wolfwerewolf.pythonanywhere.com
