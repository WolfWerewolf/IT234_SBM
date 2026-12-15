"""สร้าง Smart_Office.db (ที่ root ของโปรเจกต์) จาก database/schema.sql แล้วใส่ข้อมูลตัวอย่าง

รัน:  python scripts/init_db.py   (รันจากโฟลเดอร์ไหนก็ได้)
คำเตือน: ถ้ามี Smart_Office.db อยู่แล้ว จะถูกลบและสร้างใหม่ทั้งหมด
"""
import os
import sqlite3

# path อ้างอิงจากตำแหน่งไฟล์นี้ ไม่ใช่โฟลเดอร์ที่รันคำสั่ง
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "Smart_Office.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "database", "schema.sql")

# ---------------------------------------------------------------
# ข้อมูลตัวอย่าง (id เริ่มที่ 1 ตามลำดับในลิสต์)
# ---------------------------------------------------------------

# (building_name, total_floors, address)
BUILDINGS = [
    ("อาคารเรียนรวม 1", 5, "ถนนพหลโยธิน ฝั่งทิศเหนือ วิทยาเขตหลัก"),
    ("อาคารเทคโนโลยีสารสนเทศ", 7, "ถนนพหลโยธิน ฝั่งทิศตะวันออก วิทยาเขตหลัก"),
    ("อาคารวิศวกรรมศาสตร์", 6, "ซอยวิศวะ 1 วิทยาเขตหลัก"),
    ("อาคารบริหารธุรกิจ", 4, "ถนนกลางมหาวิทยาลัย วิทยาเขตหลัก"),
    ("อาคารสำนักหอสมุด", 5, "ลานหน้าหอประชุมใหญ่ วิทยาเขตหลัก"),
    ("อาคารอธิการบดี", 8, "ประตู 1 วิทยาเขตหลัก"),
    ("อาคารวิทยาศาสตร์", 6, "ซอยวิทยาศาสตร์ 2 วิทยาเขตหลัก"),
    ("อาคารกิจกรรมนักศึกษา", 3, "ข้างโรงอาหารกลาง วิทยาเขตหลัก"),
    ("อาคารหอประชุมใหญ่", 2, "ใจกลางมหาวิทยาลัย วิทยาเขตหลัก"),
    ("อาคารศูนย์กีฬา", 3, "ประตู 3 ติดสนามฟุตบอล วิทยาเขตหลัก"),
]

# (building_id, room_number, floor, room_type)
ROOMS = [
    (1, "101", 1, "ห้องเรียน"),
    (1, "305", 3, "ห้องเรียน"),
    (2, "401", 4, "ห้องปฏิบัติการคอมพิวเตอร์"),
    (2, "402", 4, "ห้องปฏิบัติการคอมพิวเตอร์"),
    (2, "701", 7, "ห้องประชุม"),
    (3, "210", 2, "ห้องปฏิบัติการไฟฟ้า"),
    (4, "101", 1, "ห้องเรียน"),  # เลข 101 ซ้ำได้เพราะต่างอาคาร
    (5, "201", 2, "ห้องอ่านหนังสือ"),
    (6, "801", 8, "สำนักงาน"),
    (7, "305", 3, "ห้องปฏิบัติการเคมี"),
    (8, "102", 1, "ห้องชมรม"),
    (9, "001", 1, "หอประชุม"),
]

# (category_name,) — ใช้ร่วมกันทั้งอุปกรณ์และความถนัดของช่าง
CATEGORIES = [
    ("เครื่องปรับอากาศ",),
    ("คอมพิวเตอร์",),
    ("เครือข่าย",),
    ("โปรเจกเตอร์",),
    ("จอแสดงผล",),
    ("เครื่องเสียง",),
    ("เครื่องพิมพ์",),
    ("เครื่องถ่ายเอกสาร",),
    ("เครื่องมือวัด",),
    ("อุปกรณ์ห้องแล็บ",),
    ("ระบบไฟฟ้า",),
    ("ระบบประปา",),
    ("เฟอร์นิเจอร์",),
]

# (room_id, asset_name, category_name, serial_number, purchase_date, status)
# category_name ถูกแปลงเป็น category_id ตอน INSERT (ถ้าสะกดไม่ตรงกับ CATEGORIES จะ error NOT NULL)
ASSETS = [
    (1, "เครื่องปรับอากาศ Daikin 24000 BTU", "เครื่องปรับอากาศ", "AC-DK-2401", "2021-06-15", "Broken"),
    (1, "โปรเจกเตอร์ Epson EB-X51", "โปรเจกเตอร์", "PJ-EP-0101", "2022-01-10", "Active"),
    (2, "เครื่องปรับอากาศ Mitsubishi 18000 BTU", "เครื่องปรับอากาศ", "AC-MT-1802", "2020-03-22", "Active"),
    (3, "คอมพิวเตอร์ Dell OptiPlex 7090 #01", "คอมพิวเตอร์", "PC-DL-7090-01", "2022-08-01", "Broken"),
    (3, "คอมพิวเตอร์ Dell OptiPlex 7090 #02", "คอมพิวเตอร์", "PC-DL-7090-02", "2022-08-01", "Active"),
    (4, "เครื่องพิมพ์ HP LaserJet Pro M404", "เครื่องพิมพ์", "PR-HP-0404", "2021-11-05", "Active"),
    (5, "จอ Smart TV Samsung 75 นิ้ว", "จอแสดงผล", "TV-SS-7501", "2023-02-14", "Active"),
    (5, "ไมโครโฟนไร้สาย Shure", "เครื่องเสียง", "MC-SH-0501", "2023-02-14", "Broken"),
    (6, "ออสซิลโลสโคป Rigol DS1054Z", "เครื่องมือวัด", "OS-RG-1054", "2019-09-30", "Active"),
    (7, "โปรเจกเตอร์ BenQ MX550", "โปรเจกเตอร์", "PJ-BQ-0701", "2020-07-18", "Active"),
    (8, "เครื่องปรับอากาศ Carrier 30000 BTU", "เครื่องปรับอากาศ", "AC-CR-3001", "2018-04-02", "Active"),
    (9, "เครื่องถ่ายเอกสาร Fuji Xerox", "เครื่องถ่ายเอกสาร", "CP-FX-0801", "2019-12-20", "Retired"),
    (10, "ตู้ดูดควัน (Fume Hood)", "อุปกรณ์ห้องแล็บ", "FH-LB-0305", "2017-05-11", "Active"),
    (11, "ลำโพง JBL EON615", "เครื่องเสียง", "SP-JB-0102", "2022-10-03", "Active"),
    (12, "ระบบเครื่องเสียงหอประชุม Yamaha", "เครื่องเสียง", "SS-YM-0001", "2016-08-08", "Active"),
]

# (full_name, department, phone, email)
EMPLOYEES = [
    ("สมชาย ใจดี", "คณะเทคโนโลยีสารสนเทศ", "081-234-5601", "somchai.j@smartoffice.ac.th"),
    ("สุภาพร แก้วมณี", "คณะบริหารธุรกิจ", "081-234-5602", "supaporn.k@smartoffice.ac.th"),
    ("วิทยา ศรีสุข", "คณะวิศวกรรมศาสตร์", "081-234-5603", "wittaya.s@smartoffice.ac.th"),
    ("นภัสสร บุญมา", "สำนักหอสมุด", "081-234-5604", "napassorn.b@smartoffice.ac.th"),
    ("ธนากร พงษ์ไทย", "สำนักงานอธิการบดี", "081-234-5605", "thanakorn.p@smartoffice.ac.th"),
    ("กมลวรรณ สายทอง", "คณะวิทยาศาสตร์", "081-234-5606", "kamonwan.s@smartoffice.ac.th"),
    ("ปิยะพงษ์ รุ่งเรือง", "กองกิจการนักศึกษา", "081-234-5607", "piyapong.r@smartoffice.ac.th"),
    ("อรุณี ทองคำ", "คณะเทคโนโลยีสารสนเทศ", "081-234-5608", "arunee.t@smartoffice.ac.th"),
    ("ชยพล มีสุข", "ศูนย์คอมพิวเตอร์", "081-234-5609", "chayapon.m@smartoffice.ac.th"),
    ("รัชนี วงศ์ใหญ่", "กองอาคารสถานที่", "081-234-5610", "ratchanee.w@smartoffice.ac.th"),
]

# (full_name, phone)
TECHNICIANS = [
    ("ประยุทธ ช่างเย็น", "089-111-0001"),
    ("สมศักดิ์ ไฟฟ้าดี", "089-111-0002"),
    ("อนุชา คอมเก่ง", "089-111-0003"),
    ("วีระ เสียงใส", "089-111-0004"),
    ("มานพ ซ่อมได้", "089-111-0005"),
    ("ณัฐวุฒิ แอร์ไทย", "089-111-0006"),
    ("พิชิต ประปาดี", "089-111-0007"),
    ("ศุภชัย ไอทีพร้อม", "089-111-0008"),
    ("บุญเลิศ ช่างไม้", "089-111-0009"),
    ("เกรียงไกร แล็บเซฟ", "089-111-0010"),
]

# (technician_id, category_name) — M:N: ช่างบางคนถนัดหลายประเภท บางประเภทมีช่างหลายคน
TECHNICIAN_CATEGORIES = [
    (1, "เครื่องปรับอากาศ"),
    (2, "ระบบไฟฟ้า"),
    (2, "เครื่องมือวัด"),
    (3, "คอมพิวเตอร์"),
    (3, "เครือข่าย"),
    (3, "เครื่องพิมพ์"),
    (4, "เครื่องเสียง"),
    (4, "จอแสดงผล"),
    (4, "โปรเจกเตอร์"),
    (5, "เครื่องพิมพ์"),
    (5, "เครื่องถ่ายเอกสาร"),
    (6, "เครื่องปรับอากาศ"),
    (7, "ระบบประปา"),
    (8, "คอมพิวเตอร์"),
    (8, "เครือข่าย"),
    (8, "โปรเจกเตอร์"),
    (9, "เฟอร์นิเจอร์"),
    (10, "อุปกรณ์ห้องแล็บ"),
    (10, "เครื่องมือวัด"),
]

# (asset_id, employee_id, technician_id, issue_description, priority, status, request_date, completed_date)
# - Pending      = ยังไม่มอบหมายช่าง -> technician_id, completed_date เป็น None
# - In Progress  = มอบหมายช่างแล้ว แต่ยังไม่เสร็จ -> completed_date เป็น None
# - Completed    = มีทั้งช่างและวันที่เสร็จ
# asset 1 (แอร์ห้อง 101), 4 (คอม Lab 401), 8 (ไมค์ห้องประชุม) ถูกแจ้งซ่อมหลายครั้ง (1:M)
REQUESTS = [
    (1, 1, 1, "แอร์ไม่เย็น มีแต่ลมออก", "High", "Completed", "2025-03-02", "2025-03-04"),
    (1, 8, 6, "แอร์มีน้ำหยดลงโต๊ะเรียน", "Medium", "Completed", "2025-06-10", "2025-06-11"),
    (1, 1, None, "แอร์เปิดไม่ติด กดรีโมตแล้วไม่ตอบสนอง", "High", "Pending", "2025-11-20", None),
    (2, 1, 4, "โปรเจกเตอร์ภาพเป็นสีเหลือง", "Low", "Completed", "2025-04-18", "2025-04-22"),
    (4, 9, 3, "คอมพิวเตอร์เปิดไม่ติด ไฟไม่เข้า", "High", "Completed", "2025-05-05", "2025-05-07"),
    (4, 8, 8, "คอมพิวเตอร์ค้างบ่อย จอฟ้า", "Medium", "In Progress", "2025-11-15", None),
    (6, 9, 5, "เครื่องพิมพ์กระดาษติดทุกครั้งที่สั่งพิมพ์", "Medium", "Completed", "2025-07-21", "2025-07-23"),
    (7, 5, 4, "Smart TV ไม่รับสัญญาณ HDMI", "Medium", "Completed", "2025-08-01", "2025-08-02"),
    (8, 5, 4, "ไมโครโฟนเสียงขาดเป็นช่วงๆ", "High", "Completed", "2025-08-15", "2025-08-16"),
    (8, 5, None, "ไมโครโฟนไม่มีเสียงเลย เปลี่ยนถ่านแล้ว", "High", "Pending", "2025-11-25", None),
    (9, 3, 2, "ออสซิลโลสโคปหน้าจอกะพริบ", "Low", "In Progress", "2025-11-10", None),
    (11, 4, 1, "แอร์ห้องอ่านหนังสือมีเสียงดังผิดปกติ", "Medium", "Completed", "2025-09-12", "2025-09-15"),
    (13, 6, 10, "พัดลมดูดอากาศตู้ดูดควันไม่ทำงาน", "High", "In Progress", "2025-11-18", None),
    (14, 7, None, "ลำโพงมีเสียงจี่รบกวน", "Low", "Pending", "2025-11-28", None),
    (15, 10, 4, "เครื่องเสียงหอประชุมไม่มีเสียงออกลำโพงฝั่งซ้าย", "High", "Completed", "2025-10-01", "2025-10-03"),
]


def main():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        with open(SCHEMA_PATH, encoding="utf-8") as f:
            conn.executescript(f.read())

        # เพิ่มตามลำดับ FK: ตารางแม่ก่อนตารางลูก
        conn.executemany(
            "INSERT INTO Buildings (building_name, total_floors, address) VALUES (?, ?, ?)",
            BUILDINGS)
        conn.executemany(
            "INSERT INTO Rooms (building_id, room_number, floor, room_type) VALUES (?, ?, ?, ?)",
            ROOMS)
        conn.executemany("INSERT INTO Categories (category_name) VALUES (?)", CATEGORIES)
        conn.executemany(
            "INSERT INTO Assets (room_id, asset_name, category_id, serial_number, purchase_date, status)"
            " VALUES (?, ?, (SELECT category_id FROM Categories WHERE category_name = ?), ?, ?, ?)",
            ASSETS)
        conn.executemany(
            "INSERT INTO Employees (full_name, department, phone, email) VALUES (?, ?, ?, ?)",
            EMPLOYEES)
        conn.executemany(
            "INSERT INTO Technicians (full_name, phone) VALUES (?, ?)",
            TECHNICIANS)
        conn.executemany(
            "INSERT INTO Technician_Categories (technician_id, category_id)"
            " VALUES (?, (SELECT category_id FROM Categories WHERE category_name = ?))",
            TECHNICIAN_CATEGORIES)
        conn.executemany(
            "INSERT INTO Maintenance_Requests (asset_id, employee_id, technician_id, issue_description,"
            " priority, status, request_date, completed_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            REQUESTS)
        # เดโม soft delete: พนักงาน id 7 (ลาออกแล้ว) เคยแจ้งซ่อมไว้ 1 ใบ ใบนั้นต้องยังแสดงชื่อได้
        conn.execute("UPDATE Employees SET is_active = 0 WHERE employee_id = ?", (7,))
        conn.commit()

        # ตรวจผลลัพธ์
        for table in ("Buildings", "Rooms", "Categories", "Assets", "Employees", "Technicians",
                      "Technician_Categories", "Maintenance_Requests"):
            count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            assert count >= 10, f"{table} มีแค่ {count} records"
            print(f"{table:<22} {count:>3} records")
        # มีพนักงานที่ถูกลบ (soft delete) อย่างน้อย 1 คนที่เคยแจ้งซ่อม
        assert conn.execute("""SELECT COUNT(*) FROM Employees e
            JOIN Maintenance_Requests mr ON mr.employee_id = e.employee_id
            WHERE e.is_active = 0""").fetchone()[0] > 0, "ไม่มีพนักงานที่ถูกลบซึ่งเคยแจ้งซ่อม"
        # ทุกประเภทที่มีอุปกรณ์ ต้องมีช่างตรงสายอย่างน้อย 1 คน
        no_tech = conn.execute("""
            SELECT DISTINCT c.category_name FROM Assets a
            JOIN Categories c ON a.category_id = c.category_id
            WHERE a.category_id NOT IN (SELECT category_id FROM Technician_Categories)""").fetchall()
        assert not no_tech, f"ประเภทที่ไม่มีช่างตรงสาย: {[r[0] for r in no_tech]}"
        # มีช่างที่ถนัดมากกว่า 1 ประเภท (แสดง M:N)
        assert conn.execute("""SELECT COUNT(*) FROM (SELECT technician_id FROM Technician_Categories
            GROUP BY technician_id HAVING COUNT(*) > 1)""").fetchone()[0] > 0
        assert not conn.execute("PRAGMA foreign_key_check").fetchall(), "พบ FK ที่ชี้ไปข้อมูลที่ไม่มีอยู่"
    finally:
        conn.close()

    print(f"\nสร้างฐานข้อมูลเรียบร้อย: {DB_PATH}")


if __name__ == "__main__":
    main()
