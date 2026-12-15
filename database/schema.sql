-- =============================================================
-- Smart Building Maintenance - SQLite schema
-- ระบบแจ้งซ่อมอุปกรณ์ในอาคาร
-- =============================================================

-- SQLite ปิดการตรวจ FK เป็นค่าเริ่มต้น ต้องเปิดทุกครั้งที่ connect
-- (app.py และ scripts/init_db.py ต้องรัน PRAGMA นี้ด้วย)
PRAGMA foreign_keys = ON;

-- ลบตารางเดิมก่อนสร้างใหม่ (ลบตารางลูกก่อนตารางแม่)
DROP TABLE IF EXISTS Maintenance_Requests;
DROP TABLE IF EXISTS Technician_Categories;
DROP TABLE IF EXISTS Technicians;
DROP TABLE IF EXISTS Employees;
DROP TABLE IF EXISTS Assets;
DROP TABLE IF EXISTS Categories;
DROP TABLE IF EXISTS Rooms;
DROP TABLE IF EXISTS Buildings;

-- -------------------------------------------------------------
-- 1. Buildings: อาคาร
-- -------------------------------------------------------------
CREATE TABLE Buildings (
    building_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    building_name TEXT    NOT NULL UNIQUE,
    total_floors  INTEGER CHECK (total_floors > 0),
    address       TEXT
);

-- -------------------------------------------------------------
-- 2. Rooms: ห้องในอาคาร
-- -------------------------------------------------------------
CREATE TABLE Rooms (
    room_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    -- FK -> Buildings: ห้องหนึ่งห้องอยู่ในอาคารเดียว (Building 1 : N Rooms)
    building_id INTEGER NOT NULL REFERENCES Buildings(building_id),
    room_number TEXT    NOT NULL,
    floor       INTEGER,
    room_type   TEXT,
    -- เลขห้องซ้ำได้ถ้าต่างอาคาร แต่ห้ามซ้ำในอาคารเดียวกัน
    UNIQUE (building_id, room_number)
);

-- -------------------------------------------------------------
-- 3. Categories: ประเภทอุปกรณ์ / สายงานซ่อม
--    ใช้ร่วมกันทั้ง Assets และ Technicians เพื่อให้จับคู่ "อุปกรณ์ประเภทนี้ ช่างคนไหนซ่อมได้"
--    (เดิมเป็นข้อความอิสระ 2 ที่ สะกดไม่ตรงกันจึงเทียบกันไม่ได้)
-- -------------------------------------------------------------
CREATE TABLE Categories (
    category_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    category_name TEXT    NOT NULL UNIQUE
);

-- -------------------------------------------------------------
-- 4. Assets: อุปกรณ์ที่ติดตั้งในห้อง
-- -------------------------------------------------------------
CREATE TABLE Assets (
    asset_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    -- FK -> Rooms: อุปกรณ์ต้องระบุว่าอยู่ห้องไหน ช่างจึงรู้ตำแหน่งที่ต้องไปซ่อม
    -- (Room 1 : N Assets) และรู้อาคารได้ผ่าน Rooms.building_id
    room_id       INTEGER NOT NULL REFERENCES Rooms(room_id),
    asset_name    TEXT    NOT NULL,
    -- FK -> Categories: อุปกรณ์ 1 ชิ้นมี 1 ประเภท (Category 1 : N Assets)
    category_id   INTEGER NOT NULL REFERENCES Categories(category_id),
    serial_number TEXT    UNIQUE,
    purchase_date DATE,
    status        TEXT    NOT NULL DEFAULT 'Active'
                  CHECK (status IN ('Active', 'Broken', 'Retired'))
);

-- -------------------------------------------------------------
-- 5. Employees: พนักงานผู้แจ้งซ่อม
-- -------------------------------------------------------------
CREATE TABLE Employees (
    employee_id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name   TEXT NOT NULL,
    department  TEXT,
    phone       TEXT,
    email       TEXT UNIQUE,
    -- soft delete: "ลบ" พนักงาน = ตั้ง is_active เป็น 0 แทนการ DELETE จริง
    -- เพราะ Maintenance_Requests.employee_id อ้างถึงพนักงานคนนี้อยู่ ถ้าลบจริง
    -- FK จะไม่ยอม หรือถ้ายอมก็จะเสียประวัติว่าใครเคยแจ้งซ่อมอะไร
    -- คนที่ is_active = 0 จะไม่แสดงในตัวเลือกผู้แจ้ง แต่ใบแจ้งซ่อมเก่ายังแสดงชื่อได้ปกติ
    -- SQLite ไม่มีชนิด BOOLEAN จึงใช้ INTEGER 0/1 และบังคับด้วย CHECK
    is_active   INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

-- -------------------------------------------------------------
-- 6. Technicians: ช่างซ่อม (ประเภทที่ถนัดอยู่ใน Technician_Categories)
-- -------------------------------------------------------------
CREATE TABLE Technicians (
    technician_id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name     TEXT NOT NULL,
    phone         TEXT
);

-- -------------------------------------------------------------
-- 7. Technician_Categories: ช่างคนไหนถนัดประเภทไหน (junction table ของความสัมพันธ์ M:N)
--    ช่าง 1 คนซ่อมได้หลายประเภท และ 1 ประเภทมีช่างได้หลายคน
--    ฐานข้อมูลเชิงสัมพันธ์เก็บ M:N ตรงๆ ไม่ได้ จึงแตกเป็น 1:N สองทาง ผ่านตารางนี้
--    (Technician 1 : N Technician_Categories N : 1 Category)
-- -------------------------------------------------------------
CREATE TABLE Technician_Categories (
    -- ON DELETE CASCADE: ถ้าลบช่างหรือประเภท แถวจับคู่ที่อ้างถึงจะถูกลบตาม (ไม่มีความหมายถ้าอีกฝั่งหายไป)
    technician_id INTEGER NOT NULL REFERENCES Technicians(technician_id) ON DELETE CASCADE,
    category_id   INTEGER NOT NULL REFERENCES Categories(category_id) ON DELETE CASCADE,
    -- PK คู่: ห้ามจับคู่ช่างกับประเภทเดิมซ้ำ
    PRIMARY KEY (technician_id, category_id)
);

-- -------------------------------------------------------------
-- 8. Maintenance_Requests: ใบแจ้งซ่อม (ตารางหลัก)
--    เชื่อม "อะไรเสีย" + "ใครแจ้ง" + "ใครซ่อม"
-- -------------------------------------------------------------
CREATE TABLE Maintenance_Requests (
    request_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    -- FK -> Assets: ทุกใบแจ้งต้องระบุอุปกรณ์ที่เสีย
    -- อุปกรณ์หนึ่งชิ้นเสียได้หลายครั้ง จึงเป็น Asset 1 : N Requests (เก็บประวัติการซ่อม)
    asset_id          INTEGER NOT NULL REFERENCES Assets(asset_id),
    -- FK -> Employees: ต้องรู้ว่าใครแจ้ง เพื่อติดต่อกลับได้
    -- พนักงานหนึ่งคนแจ้งได้หลายใบ (Employee 1 : N Requests)
    employee_id       INTEGER NOT NULL REFERENCES Employees(employee_id),
    -- FK -> Technicians: เป็น NULL ได้ เพราะตอนแจ้งยังไม่ได้มอบหมายช่าง
    -- ช่างหนึ่งคนรับได้หลายงาน (Technician 1 : N Requests)
    technician_id     INTEGER REFERENCES Technicians(technician_id),
    issue_description TEXT NOT NULL,
    priority          TEXT NOT NULL DEFAULT 'Medium'
                      CHECK (priority IN ('Low', 'Medium', 'High')),
    status            TEXT NOT NULL DEFAULT 'Pending'
                      CHECK (status IN ('Pending', 'In Progress', 'Completed')),
    request_date      DATE NOT NULL,
    completed_date    DATE   -- NULL จนกว่างานจะเสร็จ
);
