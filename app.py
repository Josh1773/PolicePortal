from collections import defaultdict
from datetime import datetime

from flask import Flask, redirect, render_template, request, session, url_for


app = Flask(__name__)
app.secret_key = "change-this-secret-key-before-official-use"

USER_ID = "apsoadmin"
PASSWORD = "APSO@2026"

CATEGORIES = [
    "Stationery",
    "Printing",
    "Computer",
    "Furniture",
    "Miscellaneous",
]

UNITS = [
    "Nos",
    "Pkt",
    "Bunch",
    "Book",
    "Ream",
]

POLICE_STATIONS = [
    "Alipurduar PS",
    "Falakata PS",
    "Samuktala PS",
    "Birpara PS",
    "Madarihat PS",
    "Kalchini PS",
    "Jaigaon PS",
    "Kumargram PS",
    "Women Police Station",
    "Cyber Crime Police Station",
]

item_master = []
vendor_supplies = []
issue_records = []


def to_int(value):
    try:
        return max(int(value), 0)
    except (TypeError, ValueError):
        return 0


def next_id(records):
    if not records:
        return 1
    return max(record["id"] for record in records) + 1


def current_financial_year():
    today = datetime.now()
    if today.month >= 4:
        return f"{today.year}-{today.year + 1}"
    return f"{today.year - 1}-{today.year}"


def is_logged_in():
    return session.get("logged_in") is True


def require_login():
    if not is_logged_in():
        return redirect(url_for("login"))
    return None


def find_by_id(records, record_id):
    for record in records:
        if record["id"] == record_id:
            return record
    return None


def item_name(item_id):
    item = find_by_id(item_master, item_id)
    return item["name"] if item else ""


def item_category(item_id):
    item = find_by_id(item_master, item_id)
    return item["category"] if item else ""


def item_unit(item_id):
    item = find_by_id(item_master, item_id)
    return item.get("unit", "") if item else ""


def build_receipt_items(receipt_id):
    return [record for record in issue_records if record.get("receipt_id") == receipt_id]


def supply_totals():
    totals = defaultdict(int)
    for supply in vendor_supplies:
        totals[supply["item_id"]] += supply["quantity"]
    return totals


def issue_totals():
    totals = defaultdict(int)
    for issue in issue_records:
        totals[issue["item_id"]] += issue["quantity"]
    return totals


def stock_rows():
    received = supply_totals()
    issued = issue_totals()
    rows = []

    for item in item_master:
        item_id = item["id"]
        rows.append(
            {
                "id": item_id,
                "name": item["name"],
                "category": item["category"],
                "unit": item.get("unit", ""),
                "received": received[item_id],
                "issued": issued[item_id],
                "current": received[item_id] - issued[item_id],
            }
        )

    return rows


def available_stock(item_id):
    for row in stock_rows():
        if row["id"] == item_id:
            return row["current"]
    return 0


def dashboard_stats():
    rows = stock_rows()
    return {
        "total_items": len(item_master),
        "received": sum(row["received"] for row in rows),
        "issued": sum(row["issued"] for row in rows),
        "current": sum(row["current"] for row in rows),
        "low_stock": sum(1 for row in rows if row["current"] <= 10),
    }


@app.context_processor
def inject_globals():
    return {
        "app_title": "ALIPURDUAR POLICE STATIONERY OFFICE",
        "current_year": datetime.now().year,
        "item_name": item_name,
        "item_category": item_category,
        "item_unit": item_unit,
    }


@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""

    if request.method == "POST":
        user_id = request.form.get("user_id", "").strip()
        password = request.form.get("password", "")

        if user_id == USER_ID and password == PASSWORD:
            session["logged_in"] = True
            session["user_id"] = user_id
            return redirect(url_for("home"))

        error = "Invalid user ID or password."

    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
def home():
    blocked = require_login()
    if blocked:
        return blocked

    edit_id = to_int(request.args.get("edit"))
    edit_item = find_by_id(item_master, edit_id)

    return render_template(
        "items.html",
        categories=CATEGORIES,
        edit_item=edit_item,
        items=item_master,
        page_title="Item Master",
    )


@app.route("/items/add", methods=["POST"])
def add_item():
    blocked = require_login()
    if blocked:
        return blocked

    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()

    if name and category in CATEGORIES:
        item_master.append(
            {
                "id": next_id(item_master),
                "name": name,
                "category": category,
                "unit": "",
            }
        )

    return redirect(url_for("home"))


@app.route("/items/<int:item_id>/edit", methods=["POST"])
def edit_item(item_id):
    blocked = require_login()
    if blocked:
        return blocked

    item = find_by_id(item_master, item_id)
    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()

    if item and name and category in CATEGORIES:
        item["name"] = name
        item["category"] = category

    return redirect(url_for("home"))


@app.route("/supplies")
def supplies():
    blocked = require_login()
    if blocked:
        return blocked

    edit_id = to_int(request.args.get("edit"))
    edit_supply = find_by_id(vendor_supplies, edit_id)

    return render_template(
        "supplies.html",
        edit_supply=edit_supply,
        financial_year=current_financial_year(),
        item_master=item_master,
        supplies=vendor_supplies,
        units=UNITS,
        page_title="Vendor Supply Register",
    )


@app.route("/supplies/add", methods=["POST"])
def add_supply():
    blocked = require_login()
    if blocked:
        return blocked

    vendor = request.form.get("vendor", "").strip()
    memo_no = request.form.get("memo_no", "").strip()
    po_no = request.form.get("po_no", "").strip()
    supply_date = request.form.get("date", "") or datetime.now().strftime("%Y-%m-%d")
    financial_year = request.form.get("financial_year", "").strip() or current_financial_year()

    item_ids = request.form.getlist("item_id")
    quantities = request.form.getlist("quantity")
    units = request.form.getlist("unit")

    for index, item_id_value in enumerate(item_ids):
        item_id = to_int(item_id_value)
        item = find_by_id(item_master, item_id)
        quantity = to_int(quantities[index] if index < len(quantities) else "")
        unit = units[index].strip() if index < len(units) else ""

        if item and quantity > 0 and unit in UNITS and vendor:
            item["unit"] = unit
            vendor_supplies.append(
                {
                    "id": next_id(vendor_supplies),
                    "item_id": item_id,
                    "quantity": quantity,
                    "unit": unit,
                    "vendor": vendor,
                    "memo_no": memo_no,
                    "po_no": po_no,
                    "date": supply_date,
                    "financial_year": financial_year,
                }
            )

    return redirect(url_for("supplies"))


@app.route("/supplies/<int:supply_id>/edit", methods=["POST"])
def edit_supply(supply_id):
    blocked = require_login()
    if blocked:
        return blocked

    supply = find_by_id(vendor_supplies, supply_id)
    item_id = to_int(request.form.get("item_id"))
    item = find_by_id(item_master, item_id)
    unit = request.form.get("unit", "").strip()
    quantity = to_int(request.form.get("quantity"))

    if supply and item and quantity > 0 and unit in UNITS:
        item["unit"] = unit
        supply.update(
            {
                "item_id": item_id,
                "quantity": quantity,
                "unit": unit,
                "vendor": request.form.get("vendor", "").strip(),
                "memo_no": request.form.get("memo_no", "").strip(),
                "po_no": request.form.get("po_no", "").strip(),
                "date": request.form.get("date", "") or datetime.now().strftime("%Y-%m-%d"),
                "financial_year": request.form.get("financial_year", "").strip()
                or current_financial_year(),
            }
        )

    return redirect(url_for("supplies"))


@app.route("/stock")
def stock():
    blocked = require_login()
    if blocked:
        return blocked

    query = request.args.get("q", "").strip().lower()
    category = request.args.get("category", "").strip()
    month = request.args.get("month", "").strip()
    financial_year = request.args.get("financial_year", "").strip()

    rows = stock_rows()
    if query:
        rows = [row for row in rows if query in row["name"].lower()]
    if category:
        rows = [row for row in rows if row["category"] == category]

    supply_records = vendor_supplies
    if month:
        supply_records = [record for record in supply_records if record["date"].startswith(month)]
    if financial_year:
        supply_records = [
            record for record in supply_records if record["financial_year"] == financial_year
        ]

    return render_template(
        "stock.html",
        categories=CATEGORIES,
        category=category,
        financial_year=financial_year,
        month=month,
        query=request.args.get("q", "").strip(),
        rows=rows,
        stats=dashboard_stats(),
        supply_records=supply_records,
        page_title="Present Stock",
    )


@app.route("/issue", methods=["GET", "POST"])
def issue():
    blocked = require_login()
    if blocked:
        return blocked

    error = ""
    edit_id = to_int(request.args.get("edit"))
    edit_issue = find_by_id(issue_records, edit_id)

    if request.method == "POST":
        old_issue_id = to_int(request.form.get("old_issue_id"))
        old_issue = find_by_id(issue_records, old_issue_id)
        police_station = request.form.get("police_station", "").strip()
        issue_date = request.form.get("date", "") or datetime.now().strftime("%Y-%m-%d")

        if police_station not in POLICE_STATIONS:
            error = "Please select a valid police station."
        elif old_issue:
            item_id = to_int(request.form.get("item_id"))
            item = find_by_id(item_master, item_id)
            quantity = to_int(request.form.get("quantity"))
            unit = request.form.get("unit", "").strip()
            effective_available = available_stock(item_id)

            if old_issue["item_id"] == item_id:
                effective_available += old_issue["quantity"]

            if not item:
                error = "Please select a valid item."
            elif quantity <= 0:
                error = "Quantity must be greater than zero."
            elif unit not in UNITS:
                error = "Please select a valid unit."
            elif quantity > effective_available:
                error = "Issue quantity cannot be more than present stock."
            else:
                old_issue.update(
                    {
                        "police_station": police_station,
                        "item_id": item_id,
                        "quantity": quantity,
                        "unit": unit,
                        "date": issue_date,
                        "time": datetime.now().strftime("%I:%M:%S %p"),
                    }
                )
                return redirect(url_for("issue"))
        else:
            item_ids = request.form.getlist("item_id")
            quantities = request.form.getlist("quantity")
            units = request.form.getlist("unit")
            receipt_id = next_id(issue_records)
            pending_records = []
            requested_totals = defaultdict(int)
            now_time = datetime.now().strftime("%I:%M:%S %p")

            for index, item_id_value in enumerate(item_ids):
                item_id = to_int(item_id_value)
                item = find_by_id(item_master, item_id)
                quantity = to_int(quantities[index] if index < len(quantities) else "")
                unit = units[index].strip() if index < len(units) else ""

                if not item and not quantity and not unit:
                    continue
                if not item:
                    error = "Please select a valid item."
                    break
                if quantity <= 0:
                    error = "Quantity must be greater than zero."
                    break
                if unit not in UNITS:
                    error = "Please select a valid unit."
                    break
                requested_totals[item_id] += quantity
                if requested_totals[item_id] > available_stock(item_id):
                    error = "Issue quantity cannot be more than present stock."
                    break

                pending_records.append(
                    {
                    "receipt_id": receipt_id,
                    "police_station": police_station,
                    "item_id": item_id,
                    "quantity": quantity,
                    "unit": unit,
                    "date": issue_date,
                    "time": now_time,
                    }
                )

            if pending_records and not error:
                first_id = next_id(issue_records)
                for record in pending_records:
                    record["id"] = next_id(issue_records)
                    issue_records.append(record)
                return redirect(url_for("receipt", issue_id=first_id))

    return render_template(
        "issue.html",
        edit_issue=edit_issue,
        error=error,
        issue_records=issue_records,
        item_master=item_master,
        police_stations=POLICE_STATIONS,
        stock_lookup={row["id"]: row["current"] for row in stock_rows()},
        today=datetime.now().strftime("%Y-%m-%d"),
        units=UNITS,
        page_title="Issue Register",
    )


@app.route("/receipt/<int:issue_id>")
def receipt(issue_id):
    blocked = require_login()
    if blocked:
        return blocked

    record = find_by_id(issue_records, issue_id)
    if not record:
        return redirect(url_for("issue"))

    receipt_items = build_receipt_items(record.get("receipt_id", record["id"])) or [record]

    return render_template(
        "receipt.html",
        record=record,
        receipt_items=receipt_items,
        page_title="Issue Receipt",
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
