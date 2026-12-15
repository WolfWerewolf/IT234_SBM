import os
import sqlite3
from datetime import date

from flask import (Flask, abort, flash, g, redirect, render_template,
                   render_template_string, request, url_for)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# absolute path: ใช้ได้ทั้งตอนรันเครื่องตัวเองและบน PythonAnywhere (ไม่ขึ้นกับโฟลเดอร์ที่รัน)
DB_PATH = os.path.join(BASE_DIR, "Smart_Office.db")

PRIORITIES = ["Low", "Medium", "High"]
STATUSES = ["Pending", "In Progress", "Completed"]

# ค่าใน DB เป็นภาษาอังกฤษ (ตาม CHECK constraint) แต่แสดงบนหน้าเว็บเป็นภาษาไทย
STATUS_LABELS = {"Pending": "รอดำเนินการ", "In Progress": "กำลังซ่อม", "Completed": "เสร็จสิ้น"}
PRIORITY_LABELS = {"Low": "ต่ำ", "Medium": "ปานกลาง", "High": "สูง"}
ASSET_STATUS_LABELS = {"Active": "ใช้งานได้", "Broken": "ชำรุด", "Retired": "เลิกใช้งาน"}

app = Flask(__name__)
# บน PythonAnywhere ให้ตั้ง environment variable SECRET_KEY เป็นค่าสุ่มของตัวเอง
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")


@app.context_processor
def inject_labels():
    return {"STATUS_LABELS": STATUS_LABELS, "PRIORITY_LABELS": PRIORITY_LABELS,
            "ASSET_STATUS_LABELS": ASSET_STATUS_LABELS}


@app.template_filter("thai_date")
def thai_date(value):
    """'2025-03-02' -> '02/03/2025' (วัน/เดือน/ปี)"""
    if not value:
        return "-"
    y, m, d = str(value)[:10].split("-")
    return f"{d}/{m}/{y}"


# ---------------------------------------------------------------
# Database
# ---------------------------------------------------------------
def get_db():
    """เปิด connection 1 อันต่อ 1 request และเปิดการตรวจ FK ทุกครั้ง"""
    if "db" not in g:
        if not os.path.exists(DB_PATH):
            # กัน sqlite3.connect สร้างไฟล์ว่างขึ้นมาเองเมื่อหาไฟล์ไม่เจอ
            raise RuntimeError("ไม่พบ Smart_Office.db ให้รัน: python scripts/init_db.py")
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


# ใบแจ้งซ่อม + ชื่ออุปกรณ์/ห้อง/อาคาร/ผู้แจ้ง/ช่าง
# LEFT JOIN Technicians เพราะงานที่ยังไม่มอบหมายมี technician_id เป็น NULL
REQUEST_SELECT_SQL = """
    SELECT mr.request_id, mr.issue_description, mr.priority, mr.status,
           mr.request_date, mr.completed_date,
           a.asset_name, a.category_id, r.room_number, b.building_name,
           e.full_name AS employee_name, t.full_name AS technician_name
    FROM Maintenance_Requests mr
    JOIN Assets a       ON mr.asset_id = a.asset_id
    JOIN Rooms r        ON a.room_id = r.room_id
    JOIN Buildings b    ON r.building_id = b.building_id
    JOIN Employees e    ON mr.employee_id = e.employee_id
    LEFT JOIN Technicians t ON mr.technician_id = t.technician_id
"""
REQUEST_ORDER_SQL = " ORDER BY mr.request_date DESC, mr.request_id DESC"


def technicians_by_category():
    """{category_id: [ช่างที่ถนัดประเภทนั้น]} สำหรับ dropdown มอบหมายช่างในตาราง (เฉพาะช่างตรงสาย)"""
    result = {}
    for row in get_db().execute("""
            SELECT tc.category_id, t.technician_id, t.full_name
            FROM Technician_Categories tc
            JOIN Technicians t ON tc.technician_id = t.technician_id
            ORDER BY t.full_name"""):
        result.setdefault(row["category_id"], []).append(row)
    return result


def redirect_back():
    """กลับหน้าเดิม (คงคำค้นหา/ตัวกรอง) จาก hidden field next ในฟอร์ม
    รับเฉพาะ path ภายในเว็บนี้ ("/..." แต่ไม่ใช่ "//...") กันถูกใช้ redirect ไปเว็บอื่น"""
    target = request.form.get("next", "")
    if not target.startswith("/") or target.startswith("//") or "\\" in target:
        target = url_for("request_list")
    return redirect(target)


# ---------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------
@app.route("/")
def dashboard():
    db = get_db()
    counts = dict.fromkeys(STATUSES, 0)  # ให้แสดงครบทุก status แม้จำนวนเป็น 0
    for row in db.execute(
            "SELECT status, COUNT(*) AS total FROM Maintenance_Requests GROUP BY status"):
        counts[row["status"]] = row["total"]
    latest = db.execute(REQUEST_SELECT_SQL + REQUEST_ORDER_SQL + " LIMIT ?", (10,)).fetchall()
    return render_template("index.html", counts=counts, total=sum(counts.values()),
                           requests=latest, techs_by_category=technicians_by_category())


# ---------------------------------------------------------------
# Maintenance_Requests CRUD
# ---------------------------------------------------------------
@app.route("/requests")
def request_list():
    # ค้นหา/กรองผ่าน query string เช่น /requests?q=แอร์&status=Pending
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    if status not in STATUSES:
        status = ""

    where, params = [], []
    if q:
        like = f"%{q}%"
        where.append("""(mr.issue_description LIKE ? OR a.asset_name LIKE ? OR r.room_number LIKE ?
                         OR b.building_name LIKE ? OR e.full_name LIKE ? OR t.full_name LIKE ?)""")
        params += [like] * 6
    if status:
        where.append("mr.status = ?")
        params.append(status)

    sql = REQUEST_SELECT_SQL
    if where:
        sql += " WHERE " + " AND ".join(where)
    rows = get_db().execute(sql + REQUEST_ORDER_SQL, params).fetchall()
    return render_template("requests.html", requests=rows, q=q, status=status, statuses=STATUSES,
                           techs_by_category=technicians_by_category())


def form_options(keep_employee_id=None, keep_asset_id=None):
    """ตัวเลือกสำหรับ dropdown ในฟอร์ม ดึงจาก DB
    keep_employee_id: ผู้แจ้งเดิมของใบที่กำลังแก้ไข ให้แสดงด้วยแม้ถูกลบ (soft delete) ไปแล้ว
    keep_asset_id: อุปกรณ์เดิมของใบที่กำลังแก้ไข ให้แสดงด้วยแม้เลิกใช้งาน (Retired) ไปแล้ว"""
    db = get_db()
    return {
        # ไม่แสดงอุปกรณ์ที่เลิกใช้งาน ยกเว้นอุปกรณ์เดิมของใบนี้ (ไม่งั้นค่าที่เลือกไว้จะหายจาก dropdown)
        "assets": db.execute("""
            SELECT a.asset_id, a.asset_name, a.category_id, a.status, r.room_number, b.building_name
            FROM Assets a
            JOIN Rooms r     ON a.room_id = r.room_id
            JOIN Buildings b ON r.building_id = b.building_id
            WHERE a.status != 'Retired' OR a.asset_id = ?
            ORDER BY b.building_name, r.room_number, a.asset_name""", (keep_asset_id,)).fetchall(),
        # เฉพาะพนักงานที่ยังไม่ถูกลบ + ผู้แจ้งเดิมของใบนี้ (ไม่งั้นชื่อที่เลือกไว้จะหายจาก dropdown)
        "employees": db.execute("""
            SELECT employee_id, full_name, department, is_active FROM Employees
            WHERE is_active = 1 OR employee_id = ?
            ORDER BY full_name""", (keep_employee_id,)).fetchall(),
        # ช่าง + ประเภทที่ถนัด (M:N ผ่าน Technician_Categories) รวมเป็นข้อความเดียวด้วย GROUP_CONCAT
        # category_ids ใช้ใน JavaScript จัดกลุ่ม "ช่างตรงสาย" ตามประเภทของอุปกรณ์ที่เลือก
        # LEFT JOIN เพื่อให้ช่างที่ยังไม่ระบุประเภทยังแสดงในรายการ
        "technicians": db.execute("""
            SELECT t.technician_id, t.full_name,
                   GROUP_CONCAT(c.category_name, ', ') AS category_names,
                   GROUP_CONCAT(c.category_id) AS category_ids
            FROM Technicians t
            LEFT JOIN Technician_Categories tc ON t.technician_id = tc.technician_id
            LEFT JOIN Categories c             ON tc.category_id = c.category_id
            GROUP BY t.technician_id
            ORDER BY t.full_name""").fetchall(),
        "priorities": PRIORITIES,
    }


def read_form(editing=False, keep_employee_id=None, keep_asset_id=None):
    """อ่านค่าจากฟอร์มและตรวจความถูกต้อง คืนค่า (values, errors)
    errors เป็น dict {ชื่อช่อง: ข้อความ} เพื่อแสดงใต้ช่องที่ผิด
    editing=False (แจ้งใหม่): ฟอร์มไม่มีช่องสถานะ ระบบตั้งสถานะเองตามช่าง"""
    f = request.form
    values = {
        "asset_id": f.get("asset_id", "").strip(),
        "employee_id": f.get("employee_id", "").strip(),
        "technician_id": f.get("technician_id", "").strip() or None,  # ไม่เลือก = ยังไม่มอบหมาย
        "issue_description": f.get("issue_description", "").strip(),
        "priority": f.get("priority", ""),
        "status": None,  # คำนวณด้านล่าง ไม่รับค่าจากฟอร์มตรงๆ
        "request_date": f.get("request_date", "").strip(),
        "completed_date": f.get("completed_date", "").strip() or None,
    }
    errors = {}
    if not values["asset_id"]:
        errors["asset_id"] = "กรุณาเลือกอุปกรณ์"
    elif values["asset_id"] != str(keep_asset_id) and not get_db().execute(
            "SELECT 1 FROM Assets WHERE asset_id = ? AND status != 'Retired'",
            (values["asset_id"],)).fetchone():
        # กันส่งฟอร์มเลือกอุปกรณ์ที่เลิกใช้งานแล้ว (ยกเว้นอุปกรณ์เดิมของใบที่กำลังแก้ไข)
        errors["asset_id"] = "อุปกรณ์นี้เลิกใช้งานแล้วหรือไม่มีในระบบ"
    if not values["employee_id"]:
        errors["employee_id"] = "กรุณาเลือกผู้แจ้ง"
    elif values["employee_id"] != str(keep_employee_id) and not get_db().execute(
            "SELECT 1 FROM Employees WHERE employee_id = ? AND is_active = 1",
            (values["employee_id"],)).fetchone():
        # กันส่งฟอร์มเลือกพนักงานที่ถูกลบแล้ว (ยกเว้นผู้แจ้งเดิมของใบที่กำลังแก้ไข)
        errors["employee_id"] = "พนักงานคนนี้ถูกลบแล้วหรือไม่มีในระบบ"
    if not values["issue_description"]:
        errors["issue_description"] = "กรุณากรอกรายละเอียดปัญหา"
    if values["priority"] not in PRIORITIES:
        errors["priority"] = "กรุณาเลือกระดับความสำคัญ"

    # กฎสถานะ (ทำฝั่ง server เพื่อให้ข้อมูลใน DB ถูกเสมอ แม้ปิด JavaScript หรือส่งฟอร์มเอง)
    # - "auto": ไม่มีช่าง = Pending, มีช่าง = In Progress และล้าง completed_date
    #   (รวมกรณีเดิมเป็น Completed แล้วเปลี่ยนกลับ)
    # - "Completed": ต้องเลือกเองในหน้าแก้ไขเท่านั้น และต้องมีช่าง
    status_choice = f.get("status", "auto") if editing else "auto"
    if status_choice == "Completed":
        values["status"] = "Completed"
        if not values["technician_id"]:
            errors["status"] = "งานที่เสร็จสิ้นต้องมีช่างผู้รับผิดชอบ กรุณาเลือกช่างก่อน"
    elif status_choice == "auto":
        values["status"] = "In Progress" if values["technician_id"] else "Pending"
        values["completed_date"] = None
    else:
        values["status"] = "Pending"
        errors["status"] = "กรุณาเลือกสถานะ"
    if not values["request_date"]:
        errors["request_date"] = "กรุณาระบุวันที่แจ้ง"
    if values["status"] == "Completed" and not values["completed_date"]:
        values["completed_date"] = date.today().isoformat()
    # วันที่รูปแบบ YYYY-MM-DD เทียบแบบ string ได้
    if values["completed_date"] and values["request_date"] \
            and values["completed_date"] < values["request_date"]:
        errors["completed_date"] = "วันที่ซ่อมเสร็จต้องไม่ก่อนวันที่แจ้ง"
    return values, errors


def save_request(sql, params):
    """รัน INSERT/UPDATE คืน True ถ้าสำเร็จ ถ้าผิด constraint ใน DB จะ flash แจ้งเตือน"""
    db = get_db()
    try:
        db.execute(sql, params)
        db.commit()
        return True
    except sqlite3.IntegrityError as e:
        db.rollback()
        flash(f"บันทึกไม่สำเร็จ: ข้อมูลไม่ถูกต้องตามเงื่อนไขของฐานข้อมูล ({e})", "error")
        return False


def render_form(name, **context):
    """name = "request" หรือ "employee"
    popup ส่ง header X-Partial มา -> ตอบเฉพาะส่วนฟอร์ม (partials/<name>_form_body.html) ไปใส่ใน <dialog>
    เปิดลิงก์ตรง -> ตอบทั้งหน้า <name>_form.html"""
    if request.headers.get("X-Partial"):
        return render_template(f"partials/{name}_form_body.html", modal=True, **context)
    return render_template(f"{name}_form.html", **context)


@app.route("/requests/add", methods=["GET", "POST"])
def request_add():
    values, errors = {"priority": "Medium", "status": "Pending", "request_date": date.today().isoformat()}, {}
    if request.method == "POST":
        values, errors = read_form()
        if not errors and save_request(
                """INSERT INTO Maintenance_Requests
                   (asset_id, employee_id, technician_id, issue_description,
                    priority, status, request_date, completed_date)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (values["asset_id"], values["employee_id"], values["technician_id"],
                 values["issue_description"], values["priority"], values["status"],
                 values["request_date"], values["completed_date"])):
            flash("เพิ่มใบแจ้งซ่อมเรียบร้อยแล้ว", "success")
            return redirect(url_for("request_list"))
    return render_form("request", title="แจ้งซ่อมใหม่", r=values, errors=errors,
                           **form_options())


@app.route("/requests/edit/<int:request_id>", methods=["GET", "POST"])
def request_edit(request_id):
    row = get_db().execute(
        "SELECT * FROM Maintenance_Requests WHERE request_id = ?", (request_id,)).fetchone()
    if row is None:
        abort(404)
    values, errors = dict(row), {}
    if request.method == "POST":
        values, errors = read_form(editing=True, keep_employee_id=row["employee_id"],
                                   keep_asset_id=row["asset_id"])
        if not errors and save_request(
                """UPDATE Maintenance_Requests
                   SET asset_id = ?, employee_id = ?, technician_id = ?, issue_description = ?,
                       priority = ?, status = ?, request_date = ?, completed_date = ?
                   WHERE request_id = ?""",
                (values["asset_id"], values["employee_id"], values["technician_id"],
                 values["issue_description"], values["priority"], values["status"],
                 values["request_date"], values["completed_date"], request_id)):
            flash(f"แก้ไขใบแจ้งซ่อม #{request_id} เรียบร้อยแล้ว", "success")
            return redirect(url_for("request_list"))
    return render_form("request", title=f"แก้ไขใบแจ้งซ่อม #{request_id}",
                       r=values, errors=errors, editing=True, **form_options(row["employee_id"], row["asset_id"]))


@app.route("/requests/assign/<int:request_id>", methods=["POST"])
def request_assign(request_id):
    """มอบหมายช่างจากตาราง: ได้เฉพาะใบที่ Pending และช่างต้องตรงสายกับประเภทอุปกรณ์
    มีช่างแล้ว -> In Progress ตามกฎสถานะอัตโนมัติ (เหมือน read_form())"""
    db = get_db()
    req = db.execute("""SELECT mr.status, a.category_id FROM Maintenance_Requests mr
                        JOIN Assets a ON mr.asset_id = a.asset_id
                        WHERE mr.request_id = ?""", (request_id,)).fetchone()
    tech = db.execute("""SELECT t.full_name FROM Technicians t
                         JOIN Technician_Categories tc ON tc.technician_id = t.technician_id
                         WHERE t.technician_id = ? AND tc.category_id = ?""",
                      (request.form.get("technician_id"), req["category_id"] if req else None)).fetchone()
    if req is None:
        flash(f"ไม่พบใบแจ้งซ่อม #{request_id}", "error")
    elif req["status"] != "Pending":
        flash(f"มอบหมายช่างไม่ได้: ใบแจ้งซ่อม #{request_id} ไม่ได้อยู่ในสถานะ "
              f"\"{STATUS_LABELS['Pending']}\" แล้ว", "error")
    elif tech is None:
        flash("กรุณาเลือกช่างที่ตรงสายกับอุปกรณ์ (ช่างอื่นเลือกได้ผ่านปุ่มแก้ไข)", "error")
    else:
        db.execute("""UPDATE Maintenance_Requests SET technician_id = ?, status = 'In Progress'
                      WHERE request_id = ?""", (request.form["technician_id"], request_id))
        db.commit()
        flash(f"มอบหมาย {tech['full_name']} ให้ใบแจ้งซ่อม #{request_id} เรียบร้อยแล้ว", "success")
    return redirect_back()


@app.route("/requests/complete/<int:request_id>", methods=["POST"])
def request_complete(request_id):
    """ปิดงานจากตาราง: ได้เฉพาะใบที่ In Progress (มีช่างแล้ว) -> Completed + วันที่เสร็จ = วันนี้"""
    db = get_db()
    req = db.execute("SELECT status FROM Maintenance_Requests WHERE request_id = ?",
                     (request_id,)).fetchone()
    if req is None:
        flash(f"ไม่พบใบแจ้งซ่อม #{request_id}", "error")
    elif req["status"] != "In Progress":
        flash(f"ปิดงานไม่ได้: ใบแจ้งซ่อม #{request_id} ต้องอยู่ในสถานะ "
              f"\"{STATUS_LABELS['In Progress']}\" ก่อน", "error")
    else:
        db.execute("""UPDATE Maintenance_Requests SET status = 'Completed', completed_date = ?
                      WHERE request_id = ?""", (date.today().isoformat(), request_id))
        db.commit()
        flash(f"ปิดงานใบแจ้งซ่อม #{request_id} เรียบร้อยแล้ว", "success")
    return redirect_back()


@app.route("/requests/delete/<int:request_id>", methods=["POST"])
def request_delete(request_id):
    db = get_db()
    cur = db.execute("DELETE FROM Maintenance_Requests WHERE request_id = ?", (request_id,))
    db.commit()
    if cur.rowcount == 0:
        flash(f"ไม่พบใบแจ้งซ่อม #{request_id} อาจถูกลบไปแล้ว", "error")
    else:
        flash(f"ลบใบแจ้งซ่อม #{request_id} เรียบร้อยแล้ว", "success")
    return redirect(url_for("request_list"))


# ---------------------------------------------------------------
# Employees (ผู้แจ้งซ่อม) — ลบแบบ soft delete: is_active = 0
# ---------------------------------------------------------------
@app.route("/employees")
def employee_list():
    show_deleted = request.args.get("show_deleted") == "1"
    db = get_db()
    # LEFT JOIN เพื่อให้พนักงานที่ไม่เคยแจ้งซ่อมแสดงด้วย (นับได้ 0)
    rows = db.execute("""
        SELECT e.employee_id, e.full_name, e.department, e.phone, e.email, e.is_active,
               COUNT(mr.request_id) AS request_count
        FROM Employees e
        LEFT JOIN Maintenance_Requests mr ON mr.employee_id = e.employee_id
        WHERE e.is_active = 1 OR ? = 1
        GROUP BY e.employee_id
        ORDER BY e.is_active DESC, e.full_name""", (int(show_deleted),)).fetchall()
    deleted_count = db.execute("SELECT COUNT(*) FROM Employees WHERE is_active = 0").fetchone()[0]
    return render_template("employees.html", employees=rows, show_deleted=show_deleted,
                           deleted_count=deleted_count)


def read_employee_form(employee_id=None):
    """อ่านและตรวจฟอร์มพนักงาน คืนค่า (values, errors) แบบเดียวกับ read_form()"""
    f = request.form
    values = {k: f.get(k, "").strip() for k in ("full_name", "department", "phone", "email")}
    # ช่องที่ไม่กรอกเก็บเป็น NULL โดยเฉพาะ email: ถ้าเก็บ '' หลายคนจะชน UNIQUE
    for k in ("department", "phone", "email"):
        values[k] = values[k] or None
    errors = {}
    if not values["full_name"]:
        errors["full_name"] = "กรุณากรอกชื่อ-นามสกุล"
    if values["email"]:
        if "@" not in values["email"]:
            errors["email"] = "รูปแบบอีเมลไม่ถูกต้อง"
        # ตรวจซ้ำก่อนบันทึก เพื่อแสดง error ใต้ช่อง (UNIQUE ใน DB เป็นด่านสุดท้าย)
        # นับรวมคนที่ถูกลบด้วย เพราะ UNIQUE ใน DB ใช้กับทุกแถว
        elif get_db().execute("SELECT 1 FROM Employees WHERE email = ? AND employee_id IS NOT ?",
                              (values["email"], employee_id)).fetchone():
            errors["email"] = "อีเมลนี้มีในระบบแล้ว (รวมพนักงานที่ถูกลบ)"
    return values, errors


@app.route("/employees/add", methods=["GET", "POST"])
def employee_add():
    values, errors = {}, {}
    if request.method == "POST":
        values, errors = read_employee_form()
        if not errors and save_request(
                "INSERT INTO Employees (full_name, department, phone, email) VALUES (?, ?, ?, ?)",
                (values["full_name"], values["department"], values["phone"], values["email"])):
            flash(f"เพิ่มพนักงาน {values['full_name']} เรียบร้อยแล้ว", "success")
            return redirect(url_for("employee_list"))
    return render_form("employee", title="เพิ่มพนักงาน", e=values, errors=errors)


@app.route("/employees/edit/<int:employee_id>", methods=["GET", "POST"])
def employee_edit(employee_id):
    row = get_db().execute(
        "SELECT * FROM Employees WHERE employee_id = ?", (employee_id,)).fetchone()
    if row is None:
        abort(404)
    values, errors = dict(row), {}
    if request.method == "POST":
        values, errors = read_employee_form(employee_id)
        if not errors and save_request(
                """UPDATE Employees SET full_name = ?, department = ?, phone = ?, email = ?
                   WHERE employee_id = ?""",
                (values["full_name"], values["department"], values["phone"], values["email"],
                 employee_id)):
            flash(f"แก้ไขข้อมูล {values['full_name']} เรียบร้อยแล้ว", "success")
            return redirect(url_for("employee_list"))
    return render_form("employee", title="แก้ไขข้อมูลพนักงาน", e=values, errors=errors)


def set_employee_active(employee_id, active):
    """soft delete (active=0) / กู้คืน (active=1) แทนการ DELETE จริง เพื่อเก็บประวัติการแจ้งซ่อม"""
    db = get_db()
    row = db.execute("SELECT full_name FROM Employees WHERE employee_id = ?", (employee_id,)).fetchone()
    if row is None:
        flash("ไม่พบพนักงานที่ต้องการ", "error")
    else:
        db.execute("UPDATE Employees SET is_active = ? WHERE employee_id = ?", (active, employee_id))
        db.commit()
        flash(f"{'กู้คืน' if active else 'ลบ'} {row['full_name']} เรียบร้อยแล้ว", "success")
    # กลับไปหน้าเดิม (ถ้ากำลังดูรายการที่รวมคนที่ถูกลบอยู่ ให้คงไว้)
    return redirect(url_for("employee_list", show_deleted=request.form.get("show_deleted") or None))


@app.route("/employees/delete/<int:employee_id>", methods=["POST"])
def employee_delete(employee_id):
    return set_employee_active(employee_id, 0)


@app.route("/employees/restore/<int:employee_id>", methods=["POST"])
def employee_restore(employee_id):
    return set_employee_active(employee_id, 1)


# ---------------------------------------------------------------
# Assets
# ---------------------------------------------------------------
@app.route("/assets")
def asset_list():
    # JOIN Categories เพื่อแสดงชื่อประเภท
    # LEFT JOIN Maintenance_Requests เพื่อให้อุปกรณ์ที่ไม่เคยแจ้งซ่อมแสดงด้วย (นับได้ 0)
    rows = get_db().execute("""
        SELECT a.asset_id, a.asset_name, c.category_name, a.serial_number,
               CASE
                 WHEN a.status = 'Retired' THEN 'Retired'
                 WHEN COUNT(CASE WHEN mr.status IN ('Pending', 'In Progress') THEN 1 END) > 0 THEN 'Broken'
                 ELSE 'Active'
               END AS status,
               r.room_number, b.building_name,
               COUNT(mr.request_id) AS request_count,
               -- จำนวนงานที่ยังไม่เสร็จ: ใช้ตัดสินว่าเลิกใช้งานได้หรือไม่
               COUNT(CASE WHEN mr.status IN ('Pending', 'In Progress') THEN 1 END) AS open_count
        FROM Assets a
        JOIN Categories c ON a.category_id = c.category_id
        JOIN Rooms r     ON a.room_id = r.room_id
        JOIN Buildings b ON r.building_id = b.building_id
        LEFT JOIN Maintenance_Requests mr ON mr.asset_id = a.asset_id
        GROUP BY a.asset_id
        ORDER BY request_count DESC, a.asset_id""").fetchall()
    return render_template("assets.html", assets=rows)


@app.route("/assets/retire/<int:asset_id>", methods=["POST"])
def asset_retire(asset_id):
    """เลิกใช้งาน = status 'Retired' (ไม่ DELETE จริง เพื่อเก็บประวัติการซ่อม)"""
    db = get_db()
    asset = db.execute("SELECT asset_name, status FROM Assets WHERE asset_id = ?", (asset_id,)).fetchone()
    if asset is None:
        flash("ไม่พบอุปกรณ์ที่ต้องการ", "error")
        return redirect(url_for("asset_list"))
    # ตรวจฝั่ง server เสมอ: ห้ามเลิกใช้งานถ้ายังมีงานซ่อมค้าง
    open_count = db.execute("""SELECT COUNT(*) FROM Maintenance_Requests
        WHERE asset_id = ? AND status IN ('Pending', 'In Progress')""", (asset_id,)).fetchone()[0]
    if open_count:
        flash(f"เลิกใช้งาน {asset['asset_name']} ไม่ได้: ยังมีใบแจ้งซ่อมที่ยังไม่เสร็จ {open_count} ใบ "
              "กรุณาปิดงานให้เป็น \"เสร็จสิ้น\" หรือลบใบแจ้งซ่อมก่อน", "error")
    elif asset["status"] == "Retired":
        flash(f"{asset['asset_name']} เลิกใช้งานอยู่แล้ว", "error")
    else:
        db.execute("UPDATE Assets SET status = 'Retired' WHERE asset_id = ?", (asset_id,))
        db.commit()
        flash(f"เลิกใช้งาน {asset['asset_name']} เรียบร้อยแล้ว", "success")
    return redirect(url_for("asset_list"))


@app.route("/assets/restore/<int:asset_id>", methods=["POST"])
def asset_restore(asset_id):
    db = get_db()
    asset = db.execute("SELECT asset_name, status FROM Assets WHERE asset_id = ?", (asset_id,)).fetchone()
    if asset is None:
        flash("ไม่พบอุปกรณ์ที่ต้องการ", "error")
    elif asset["status"] != "Retired":
        flash(f"{asset['asset_name']} ยังใช้งานอยู่แล้ว", "error")
    else:
        db.execute("UPDATE Assets SET status = 'Active' WHERE asset_id = ?", (asset_id,))
        db.commit()
        flash(f"นำ {asset['asset_name']} กลับมาใช้งานเรียบร้อยแล้ว", "success")
    return redirect(url_for("asset_list"))


@app.errorhandler(404)
def not_found(e):
    return render_template_string("""{% extends "base.html" %}{% block content %}
        <div class="rounded-lg border border-gray-200 bg-white px-6 py-16 text-center">
          <p class="text-sm font-medium text-gray-900">ไม่พบหน้าหรือข้อมูลที่ต้องการ</p>
          <a href="{{ url_for('dashboard') }}" class="mt-4 inline-block text-sm text-indigo-600 hover:underline">กลับหน้า Dashboard</a>
        </div>{% endblock %}"""), 404


if __name__ == "__main__":
    app.run(debug=True)
