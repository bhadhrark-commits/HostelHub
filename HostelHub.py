#FINAL FINAL
#FINAL FINAL
"""
HostelHub - Hostel Room Allocation and Fee Management System

FEE PAYMENT STRUCTURE
  Room type : Boy or Girl
  Capacity  : Single (1), Double (2), Quad (4)
  Fee/month : depends on capacity only
              Single Rs 20000, Double Rs 15000, Quad Rs 10000
  Collection: September to June, only on days 1-7 of the month
  Late fee  : 5% of a missed month's fee; it must be paid before the current month
  Transfer  : previous fees cleared, only on days 1-7 of a month

SRN format: PES + 1/2 + UG/PG + 2 digits + CS/AM/EC/EE/ME/BT + 3 digits
            example PES1UG26CS688
"""
import csv
import json
import os
import re
from datetime import date

FOLDER = os.getcwd()
STUDENT_FILE = "hostel_students.csv"
ROOM_FILE = "hostel_rooms.json"
PAYMENT_FILE = "hostel_payments.json"
BILLING_FILE = "hostel_billing.json"
FIELDS = ["student_id", "name", "gender", "department", "year", "contact"]

SRN_PATTERN = r"PES[12](UG|PG)[0-9]{2}(CS|AM|EC|EE|ME|BT)[0-9]{3}"
DEPARTMENTS = ["CS", "AM", "EC", "EE", "ME", "BT"]
ROOM_TYPES = ["Boy", "Girl"]
CAPACITY_NAMES = {1: "Single", 2: "Double", 4: "Quad"}
FEES = {1: 20000, 2: 15000, 4: 10000}
NO_FEE_MONTHS = [7, 8]      # July and August
LAST_PAY_DAY = 7
PENALTY_RATE = 0.05

TODAY = date.today()        # can be changed at start-up for a demo


def show_fee_structure():
    print("\n========== HOSTEL FEE STRUCTURE ==========")
    print("Room types : Boy / Girl")
    for capacity, fee in FEES.items():
        print(f"{CAPACITY_NAMES[capacity]:<7} room : Rs {fee} per month")
    print("Collection : September to June, days 1-7 only")
    print("Late fee   : 5% of the missed month's fee (pay that month first)")
    print("Transfer   : no previous dues, days 1-7 only")
    print("==========================================")


def month_of(day):
    return day.strftime("%Y-%m")


def next_month(month):
    year, number = int(month[:4]), int(month[5:])
    return f"{year + number // 12}-{number % 12 + 1:02d}"


# ========== shared input helpers ==========
def ask_text(prompt, current=None):
    """Ask until something is typed. With a current value, Enter keeps it."""
    while True:
        value = input(prompt).strip()
        if value:
            return value
        if current is not None:
            return current
        print("This cannot be blank.")


def ask_contact(current=None):
    while True:
        value = ask_text("Contact number (10 digits): ", current)
        if len(value) == 10 and value.isascii() and value.isdigit():
            return value
        print("Enter exactly 10 digits.")


def ask_choice(prompt, choices, current=None):
    """Accept only one of the choices (any capital letters)."""
    while True:
        value = ask_text(prompt, current)
        for choice in choices:
            if value.lower() == choice.lower():
                return choice
        print("Choose one of:", ", ".join(choices))


def ask_date():
    while True:
        text = input(f"Today's date YYYY-MM-DD (Enter for {date.today()}): ").strip()
        if not text:
            return date.today()
        try:
            return date.fromisoformat(text)
        except ValueError:
            print("Invalid date. Example: 2026-12-03")


def find_student(students, student_id):

    wanted = student_id.strip().lower() #Return the stored ID (ignores case and spaces), or None.
    for sid in students:
        if sid.lower() == wanted:
            return sid
    return None


def find_room(rooms, sid):
    for room in rooms.values():
        if sid in room["occupants"]:
            return room
    return None


# ========== A: Student Management ==========
def show_student(sid, info):
    print(f"{sid} | {info['name']} | {info['gender']} | {info['department']} | "
          f"Year {info['year']} | {info['contact']}")


def add_student(students, payments):
    sid = ask_text("SRN (e.g. PES1UG26CS688): ").upper()
    match = re.fullmatch(SRN_PATTERN, sid)
    if not match:
        print("Invalid SRN format!")
        return
    if sid in students:
        print("Student ID already exists!")
        return
    if any(p["student_id"] == sid for p in payments):
        print("This ID has old payment records. Use a new ID.")
        return
    name = ask_text("Name: ")
    gender = ask_choice("Gender (Boy/Girl): ", ROOM_TYPES)
    while True:
        department = ask_choice("Department (CS/AM/EC/EE/ME/BT): ", DEPARTMENTS)
        if department == match.group(2):
            break
        print("Department must match the SRN:", match.group(2))
    students[sid] = {"name": name, "gender": gender, "department": department,
                     "year": ask_text("Academic year: "), "contact": ask_contact()}
    print("Student added.")


def display_students(students):
    if not students:
        print("No student records.")
    for sid, info in students.items():
        show_student(sid, info)


def search_student(students):
    wanted = ask_text("Student ID or name: ").lower()
    found = False
    for sid, info in students.items():
        if wanted == sid.lower() or wanted in info["name"].lower():
            show_student(sid, info)
            found = True
    if not found:
        print("Student not found.")


def update_student(students, rooms):
    sid = find_student(students, ask_text("Student ID to update: "))
    if sid is None:
        print("Student not found.")
        return
    info = students[sid]
    print(f"SRN {sid} and department {info['department']} cannot be changed.")
    print("Press Enter to keep the current value.")
    info["name"] = ask_text(f"Name [{info['name']}]: ", info["name"])
    if find_room(rooms, sid) is None:
        info["gender"] = ask_choice(f"Gender [{info['gender']}]: ", ROOM_TYPES, info["gender"])
    info["year"] = ask_text(f"Year [{info['year']}]: ", info["year"])
    info["contact"] = ask_contact(info["contact"])
    print("Student updated.")


# ---------- billing rules ----------
def paid_record(payments, sid, month):
    return next((p for p in payments
                 if p["student_id"] == sid and p["month"] == month), None)


def billed_fee(billing, sid, month):
    """Room fee charged for that month, or None if nothing is charged."""
    if int(month[5:]) in NO_FEE_MONTHS:
        return None
    fee = None
    for start, value in billing.get(sid, []):
        if start <= month:
            fee = value
    return fee


def set_fee(billing, sid, start, fee):
    """From month 'start' onwards, charge 'fee' (None stops billing)."""
    history = [entry for entry in billing.get(sid, []) if entry[0] < start]
    billing[sid] = history + [[start, fee]]


def start_month(payments, sid):
    """Month from which a new room or new fee applies."""
    month = month_of(TODAY)
    if TODAY.day > LAST_PAY_DAY or paid_record(payments, sid, month):
        return next_month(month)
    return month


def dues(billing, payments, sid):
    """Unpaid months up to the current month, oldest first."""
    history = billing.get(sid)
    if not history:
        return []
    result = []
    month = history[0][0]
    while month <= month_of(TODAY):
        if billed_fee(billing, sid, month) and not paid_record(payments, sid, month):
            result.append(month)
        month = next_month(month)
    return result


def previous_dues(billing, payments, sid):
    return [m for m in dues(billing, payments, sid) if m < month_of(TODAY)]


def department_wise(students):
    if not students:
        print("No student records.")
        return
    groups = {}
    for sid, info in students.items():
        groups.setdefault(info["department"].strip().upper(), []).append(f"{sid} - {info['name']}")
    for department in sorted(groups):
        print(f"\n{department}")
        for line in groups[department]:
            print("  " + line)


# ========== B: Room Allocation ==========
def find_room_id(rooms, room_id):
    wanted = room_id.strip().lower()
    return next((rid for rid in rooms if rid.lower() == wanted), None)


def add_room(rooms):
    rid = ask_text("Room ID: ").upper()
    if find_room_id(rooms, rid) is not None:
        print("Room already exists!")
        return
    room_type = ask_choice("Room type (Boy/Girl): ", ROOM_TYPES)
    size = ask_choice("Capacity (single/double/quad): ", list(CAPACITY_NAMES.values()))
    capacity = next(c for c, name in CAPACITY_NAMES.items() if name == size)
    rooms[rid] = {"type": room_type, "capacity": capacity, "occupants": []}
    print(f"Room added. Monthly fee: Rs {FEES[capacity]}")


def room_problem(room, student):
    if room["type"] != student["gender"]:
        return f"This is a {room['type']} room."
    if len(room["occupants"]) >= room["capacity"]:
        return "Room is full!"
    return None


def allocate_room(students, rooms, billing, payments):
    sid = find_student(students, ask_text("Student ID: "))
    if sid is None:
        print("Student not found. Register the student first.")
        return
    if find_room(rooms, sid) is not None:
        print("Student already has a room. Use Transfer instead.")
        return
    rid = find_room_id(rooms, ask_text("Room ID: "))
    if rid is None:
        print("Room not found.")
        return
    problem = room_problem(rooms[rid], students[sid])
    if problem:
        print(problem)
        return
    start = start_month(payments, sid)
    set_fee(billing, sid, start, FEES[rooms[rid]["capacity"]])
    rooms[rid]["occupants"].append(sid)
    print(f"Room allocated. Fee applies from {start}.")


def check_availability(rooms):
    rid = find_room_id(rooms, ask_text("Room ID: "))
    if rid is None:
        print("Room not found.")
    else:
        print("Available beds:", rooms[rid]["capacity"] - len(rooms[rid]["occupants"]))


def transfer_student(students, rooms, billing, payments):
    if TODAY.day > LAST_PAY_DAY:
        print("Transfers are allowed only on days 1-7 of a month.")
        return
    sid = find_student(students, ask_text("Student ID: "))
    old = None if sid is None else find_room(rooms, sid)
    if old is None:
        print("Student not found or has no room.")
        return
    if previous_dues(billing, payments, sid):
        print("Clear previous fees first:",
              ", ".join(previous_dues(billing, payments, sid)))
        return
    rid = find_room_id(rooms, ask_text("New Room ID: "))
    if rid is None:
        print("Room not found.")
        return
    if rooms[rid] is old:
        print("Student is already in that room.")
        return
    problem = room_problem(rooms[rid], students[sid])
    if problem:
        print(problem)
        return
    fee = FEES[rooms[rid]["capacity"]]
    start = start_month(payments, sid)
    set_fee(billing, sid, start, fee)
    old["occupants"].remove(sid)
    rooms[rid]["occupants"].append(sid)
    print(f"Student transferred. New fee Rs {fee} from {start}.")


def display_rooms(rooms, vacant):
    """vacant=True: rooms with a free bed. False: rooms with anyone in them."""
    found = False
    for rid, room in rooms.items():
        used, capacity = len(room["occupants"]), room["capacity"]
        if (used < capacity) if vacant else (used > 0):
            print(f"{rid} | {room['type']} | {used}/{capacity} | Fee: Rs {FEES[room['capacity']]}")
            found = True
    if not found:
        print("No such rooms.")





# ========== C: Fee Management and Analytics ==========
def valid_month(month):
    """Accept only YYYY-MM, for example 2026-12."""
    if len(month) != 7 or month[4] != "-":
        return False
    digits = month[:4] + month[5:]
    if not all(ch in "0123456789" for ch in digits):
        return False
    return int(month[:4]) >= 2000 and 1 <= int(month[5:]) <= 12


def fee_status(billing, payments, sid, month):
    """Return (fee, penalty, paid, pending). fee is None if nothing is charged."""
    record = paid_record(payments, sid, month)
    if record:
        return record["fee"], record["penalty"], record["amount"], 0
    fee = billed_fee(billing, sid, month)
    if fee is None:
        return None, 0, 0, 0
    penalty = round(fee * PENALTY_RATE) if month < month_of(TODAY) else 0
    return fee, penalty, 0, fee + penalty


# ---------- C1: record payment ----------
def make_payment(students, billing, payments):
    if TODAY.month in NO_FEE_MONTHS:
        print("No fee collection in July and August.")
        return
    if TODAY.day > LAST_PAY_DAY:
        print("Payments are accepted only on days 1-7. "
              "An unpaid month gets a 5% penalty from next month.")
        return
    sid = find_student(students, ask_text("Student ID: "))
    if sid is None:
        print("Student not found.")
        return
    months = dues(billing, payments, sid)
    if not months:
        print("No fee is due.")
        return
    for month in months:      # oldest first, so old months are cleared first
        fee, penalty, _, total = fee_status(billing, payments, sid, month)
        print(f"{month}: fee Rs {fee} + penalty Rs {penalty} = Rs {total}")
        if ask_choice("Pay now? (y/n): ", ["y", "n"]) == "n":
            print("Stopped. Older months must be paid before newer ones.")
            return
        payments.append({"student_id": sid, "month": month, "fee": fee,
                         "penalty": penalty, "amount": total,
                         "paid_on": TODAY.isoformat()})
        print("Payment recorded.")


# ---------- C2 and C3: pending amounts and unpaid students ----------
def unpaid_students(students, billing, payments, month):
    """Return a list of (id, name, fee, penalty, pending)."""
    result = []
    for sid, info in students.items():
        fee, penalty, _, pending = fee_status(billing, payments, sid, month)
        if pending > 0:
            result.append((sid, info["name"], fee, penalty, pending))
    return result


# ---------- C4: total collection ----------
def total_collection(payments, month=None):
    """All-time total, or the total for one month."""
    return round(sum(p["amount"] for p in payments
                     if month is None or p["month"] == month), 2)


# ---------- C5: most occupied room type ----------
def most_occupied_types(rooms):
    """Return (list of types, residents). Ties are all included."""
    counts = {}
    for room in rooms.values():
        key = room["type"].strip().title()
        counts[key] = counts.get(key, 0) + len(room["occupants"])
    highest = max(counts.values(), default=0)
    if highest == 0:
        return [], 0
    return [t for t, n in counts.items() if n == highest], highest


# ---------- C6: occupancy percentage ----------
def occupancy_percentage(rooms):
    capacity = sum(r["capacity"] for r in rooms.values())
    if capacity == 0:
        return 0.0
    occupied = sum(len(r["occupants"]) for r in rooms.values())
    return occupied / capacity * 100


# ---------- menu ----------
def ask_month():
    while True:
        month = input("Month (YYYY-MM): ").strip()
        if valid_month(month):
            return month
        print("Invalid month. Example: 2026-12")


def show_dues(students, billing, payments):
    sid = find_student(students, ask_text("Student ID: "))
    if sid is None:
        print("Student not found.")
        return
    total = 0
    for month in dues(billing, payments, sid):
        fee, penalty, _, pending = fee_status(billing, payments, sid, month)
        print(f"{month}: fee Rs {fee} + penalty Rs {penalty} = Rs {pending}")
        total += pending
    print(f"Total pending: Rs {total}")


def show_unpaid(students, billing, payments):
    rows = unpaid_students(students, billing, payments, ask_month())
    if not rows:
        print("No unpaid fees.")
        return
    for sid, name, fee, penalty, pending in rows:
        print(f"{sid} | {name} | Fee: {fee} | Penalty: {penalty} | Pending: {pending}")
    print(f"Total pending: Rs {sum(row[4] for row in rows)}")


def show_total(payments):
    month = input("Month (YYYY-MM), or press Enter for all: ").strip()
    if month and not valid_month(month):
        print("Invalid month.")
    else:
        print(f"Total collection: Rs {total_collection(payments, month or None)}")


def show_most_occupied(rooms):
    types, count = most_occupied_types(rooms)
    if types:
        print(f"Most occupied: {', '.join(types)} ({count} residents)")
    else:
        print("No rooms are occupied.")


# ========== D: Reports and Data Management ==========
# ---------- saving (D1, D2, D3) ----------
def safe_write(path, write):
    """Write to a temporary file first, so a failed save keeps the old file."""
    temp = path + ".tmp"
    with open(temp, "w", newline="", encoding="utf-8") as f:
        write(f)
    os.replace(temp, path)


def save_all(students, rooms, payments, billing, folder=FOLDER):
    def write_students(f):
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        for sid, info in students.items():
            writer.writerow({**info, "student_id": sid})

    safe_write(os.path.join(folder, STUDENT_FILE), write_students)
    safe_write(os.path.join(folder, ROOM_FILE),
               lambda f: json.dump(rooms, f, indent=4))
    safe_write(os.path.join(folder, PAYMENT_FILE),
               lambda f: json.dump(payments, f, indent=4))
    safe_write(os.path.join(folder, BILLING_FILE),
               lambda f: json.dump(billing, f, indent=4))


# ---------- loading (D4) ----------
def load_students(path):
    students = {}
    if not os.path.exists(path):
        return students
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:  # empty file
            return students
        if not set(FIELDS) <= set(reader.fieldnames):
            raise ValueError("hostel_students.csv has wrong column names")
        for row in reader:
            sid = (row["student_id"] or "").strip()
            if not re.fullmatch(SRN_PATTERN, sid) or sid in students:
                raise ValueError(f"{STUDENT_FILE} has an invalid or duplicate SRN")
            students[sid] = {key: row[key] or "" for key in FIELDS[1:]}
    return students


def load_json(path, empty):
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return empty
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)
    if not isinstance(data, type(empty)):
        raise ValueError(os.path.basename(path) + " has the wrong format")
    return data


def check_rooms(rooms):
    seen = set()
    for rid, room in rooms.items():
        if not (room.get("type") in ROOM_TYPES and room.get("capacity") in FEES
                and isinstance(room.get("occupants"), list)):
            raise ValueError(f"Bad record for room {rid}")
        for sid in room["occupants"]:
            if sid in seen:
                raise ValueError(f"Student {sid} is allocated twice")
            seen.add(sid)
        if len(room["occupants"]) > room["capacity"]:
            raise ValueError(f"Room {rid} is over capacity")


def load_all(folder=FOLDER):
    """Return (students, rooms, payments, billing)."""
    students = load_students(os.path.join(folder, STUDENT_FILE))
    rooms = load_json(os.path.join(folder, ROOM_FILE), {})
    payments = load_json(os.path.join(folder, PAYMENT_FILE), [])
    billing = load_json(os.path.join(folder, BILLING_FILE), {})
    check_rooms(rooms)
    return students, rooms, payments, billing


# ---------- reports (D5) ----------
def occupancy_report(students, rooms):
    lines = ["OCCUPANCY REPORT", "-" * 40]
    for rid, room in rooms.items():
        used, capacity = len(room["occupants"]), room["capacity"]
        status = "Vacant" if used == 0 else "Full" if used >= capacity else "Partly occupied"
        names = ", ".join(students.get(s, {}).get("name", s) for s in room["occupants"])
        lines.append(f"{rid} | {room['type']} | {used}/{capacity} | {status} | {names or '-'}")
    if not rooms:
        lines.append("No rooms added.")
    types, count = most_occupied_types(rooms)
    lines.append(f"Occupancy: {occupancy_percentage(rooms):.2f}%")
    lines.append("Most occupied type: " +
                 (f"{', '.join(types)} ({count} residents)" if types else "None"))
    return "\n".join(lines)


def fee_report(students, billing, payments, month):
    lines = [f"FEE COLLECTION REPORT: {month}", "-" * 40]
    for sid, info in students.items():
        fee, penalty, paid, pending = fee_status(billing, payments, sid, month)
        if fee is None:
            lines.append(f"{sid} | {info['name']} | No fee charged")
        else:
            lines.append(f"{sid} | {info['name']} | Fee: {fee} | Penalty: {penalty} | "
                         f"Paid: {paid} | Pending: {pending}")
    if not students:
        lines.append("No students added.")
    pending_total = sum(row[4] for row in unpaid_students(students, billing, payments, month))
    lines.append(f"Collected for this month: {total_collection(payments, month)}")
    lines.append(f"Pending for this month: {pending_total:.2f}")
    lines.append(f"Collected in all months: {total_collection(payments):.2f}")
    return "\n".join(lines)


def save_report(text, filename, folder=FOLDER):
    safe_write(os.path.join(folder, filename), lambda f: f.write(text + "\n"))


# ========== main program ==========
def sample_data():
    """Predefined records, so every rule can be tried immediately."""
    def student(name, gender, department, year, contact):
        return {"name": name, "gender": gender, "department": department,
                "year": year, "contact": contact}

    students = {
        "PES1UG26CS688": student("Asha", "Girl", "CS", "1", "9000000001"),
        "PES1UG26EC102": student("Ravi", "Boy", "EC", "1", "9000000002"),
        "PES2UG25ME045": student("Kiran", "Boy", "ME", "2", "9000000003"),
        "PES1PG26BT010": student("Meera", "Girl", "BT", "1", "9000000004"),
    }

    def room(room_type, capacity, *occupants):
        return {"type": room_type, "capacity": capacity, "occupants": list(occupants)}

    rooms = {
        "G101": room("Girl", 2, "PES1UG26CS688"),
        "G102": room("Girl", 1),
        "G103": room("Girl", 4, "PES1PG26BT010"),
        "B201": room("Boy", 4, "PES1UG26EC102"),
        "B202": room("Boy", 2, "PES2UG25ME045"),
        "B203": room("Boy", 1),
    }
    billing = {sid: [["2026-10", FEES[r["capacity"]]]]
               for r in rooms.values() for sid in r["occupants"]}
    payments = []
    # Ravi has not paid November; everyone else has paid October and November
    for sid, history in billing.items():
        for month in ["2026-10"] if sid == "PES1UG26EC102" else ["2026-10", "2026-11"]:
            fee = history[0][1]
            payments.append({"student_id": sid, "month": month, "fee": fee,
                             "penalty": 0, "amount": fee, "paid_on": month + "-05"})
    return students, rooms, payments, billing


def check_links(students, rooms):
    for room in rooms.values():
        for sid in room["occupants"]:
            if sid not in students:
                raise ValueError(f"Unknown student {sid} in a room")


def run_menu(title, options, after):
    """Show a numbered menu until 0 is chosen. after() runs after each action."""
    while True:
        print(f"\n--- {title} ---")
        for number, (label, _) in enumerate(options, 1):
            print(f"{number}. {label}")
        print("0. Back")
        choice = input("Choice: ").strip()
        if choice == "0":
            return
        if choice.isdecimal() and 1 <= int(choice) <= len(options):
            options[int(choice) - 1][1]()
            after()
        else:
            print("Invalid choice.")


def main():
    global TODAY
    show_fee_structure()
    try:
        first_run = not os.path.exists(os.path.join(FOLDER, STUDENT_FILE))
        students, rooms, payments, billing = sample_data() if first_run else load_all()
        check_links(students, rooms)
    except (OSError, ValueError, csv.Error) as error:
        # stop here so that damaged files are never overwritten
        print("Could not load records:", error)
        return
    if first_run:
        print("Sample data loaded. Try the date 2026-12-03.")
    TODAY = ask_date()

    def save():
        try:
            save_all(students, rooms, payments, billing)
        except OSError as error:
            print("WARNING, could not save:", error)

    def show_occupancy():
        report = occupancy_report(students, rooms)
        print(report)
        try:
            save_report(report, "occupancy_report.txt")
        except OSError as error:
            print("Could not save report:", error)

    def show_fees():
        month = ask_month()
        report = fee_report(students, billing, payments, month)
        print(report)
        try:
            save_report(report, f"fee_report_{month}.txt")
        except OSError as error:
            print("Could not save report:", error)

    student_options = [
        ("Add student", lambda: add_student(students, payments)),
        ("Display all students", lambda: display_students(students)),
        ("Search student", lambda: search_student(students)),
        ("Update student", lambda: update_student(students, rooms)),
        ("Delete student", lambda: delete_student(students, rooms, billing, payments)),
        ("Department-wise students", lambda: department_wise(students)),
    ]
    room_options = [
        ("Add room", lambda: add_room(rooms)),
        ("Allocate room", lambda: allocate_room(students, rooms, billing, payments)),
        ("Check availability", lambda: check_availability(rooms)),
        ("Transfer student", lambda: transfer_student(students, rooms, billing, payments)),
        ("Display vacant rooms", lambda: display_rooms(rooms, True)),
        ("Display occupied rooms", lambda: display_rooms(rooms, False)),

    ]
    fee_options = [
        ("Pay fee", lambda: make_payment(students, billing, payments)),
        ("Pending fee of a student", lambda: show_dues(students, billing, payments)),
        ("Students with unpaid fees", lambda: show_unpaid(students, billing, payments)),
        ("Total fee collection", lambda: show_total(payments)),
        ("Most occupied room type", lambda: show_most_occupied(rooms)),
        ("Occupancy percentage",
         lambda: print(f"Occupancy: {occupancy_percentage(rooms):.2f}%")),
    ]
    report_options = [
        ("Occupancy report", show_occupancy),
        ("Fee collection report", show_fees),
    ]

    save()
    print("Records are saved automatically in", FOLDER)
    run_menu("HOSTELHUB (0 exits)", [
        ("Student Management", lambda: run_menu("Students", student_options, save)),
        ("Room Allocation", lambda: run_menu("Rooms", room_options, save)),
        ("Fee Management and Analytics", lambda: run_menu("Fees", fee_options, save)),
        ("Reports", lambda: run_menu("Reports", report_options, save)),
    ], save)
    print("Thank you for using HostelHub!")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nExited.")
