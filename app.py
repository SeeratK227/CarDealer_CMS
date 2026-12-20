from flask import Flask, render_template, request, redirect, url_for, flash
import mysql.connector

app = Flask(__name__)
app.secret_key = "change-me"

DB = dict(host="localhost", user="root", password="CS631", database="car_dealer")


def run(sql, args=(), one=False, write=False):
    """Run one SQL statement. SELECT -> rows (list of dicts). INSERT/UPDATE/DELETE -> new id."""
    conn = mysql.connector.connect(**DB)
    cur = conn.cursor(dictionary=True)
    cur.execute(sql, args)
    if write:
        conn.commit()
        result = cur.lastrowid
    else:
        result = cur.fetchone() if one else cur.fetchall()
    cur.close()
    conn.close()
    return result


@app.errorhandler(mysql.connector.Error)
def db_error(e):
    flash(f"Database error: {e.msg}")
    return redirect(request.referrer or url_for("index"))


def dt(value):  # '2026-12-09T10:00' -> '2026-12-09 10:00'
    return value.replace("T", " ") if value else None

#HOME
@app.route("/")
def index():
    purge_old()
    counts = {t: run(f"SELECT COUNT(*) n FROM {t}", one=True)["n"]
              for t in ["CAR", "SALE", "APPOINTMENT"]}
    counts["CUSTOMER"] = run("SELECT COUNT(*) n FROM CUSTOMER WHERE DeletedAt IS NULL", one=True)["n"]
    return render_template("index.html", counts=counts)

#CUSTOMER
CUSTOMER_REPORT = """
SELECT c.*,
 (SELECT GROUP_CONCAT(Phone SEPARATOR ', ') FROM CUSTOMER_PHONE p WHERE p.CustomerID=c.CustomerID) AS phones,
 (SELECT MAX(SaleDate) FROM SALE s WHERE s.CustomerID=c.CustomerID) AS last_purchase,
 (SELECT COUNT(*) FROM SALE s WHERE s.CustomerID=c.CustomerID) AS num_cars,
 (SELECT COALESCE(SUM(SoldPrice),0) FROM SALE s WHERE s.CustomerID=c.CustomerID) AS total_spent,
 (SELECT COALESCE(SUM(SoldPrice-DealerCost),0) FROM SALE s WHERE s.CustomerID=c.CustomerID) AS total_profit,
 (SELECT MAX(ScheduledDateTime) FROM APPOINTMENT a WHERE a.CustomerID=c.CustomerID) AS last_appt
FROM CUSTOMER c"""


@app.route("/customers")
def customers():
    q = request.args.get("q", "").strip()
    where, args = "c.DeletedAt IS NULL", ()
    if q:
        like = f"%{q}%"
        where += " AND (c.FirstName LIKE %s OR c.LastName LIKE %s OR c.Email LIKE %s)"
        args = (like, like, like)
    rows = run(CUSTOMER_REPORT + " WHERE " + where + " ORDER BY c.LastName", args)
    return render_template("customers.html", rows=rows, q=q)


def save_phones(cid, text):
    run("DELETE FROM CUSTOMER_PHONE WHERE CustomerID=%s", (cid,), write=True)
    for p in {x.strip() for x in text.split(",") if x.strip()}:
        run("INSERT INTO CUSTOMER_PHONE VALUES (%s,%s)", (cid, p), write=True)


@app.route("/customers/new", methods=["GET", "POST"])
@app.route("/customers/<int:cid>/edit", methods=["GET", "POST"])
def customer_form(cid=None):
    if request.method == "POST":
        f = request.form
        vals = (f["first"], f["last"], f["street"], f["city"], f["state"], f["zip"], f["email"])
        if cid is None:
            cid = run("INSERT INTO CUSTOMER (FirstName,LastName,Street,City,State,Zip,Email)"
                      " VALUES (%s,%s,%s,%s,%s,%s,%s)", vals, write=True)
            flash("Customer added.")
        else:
            run("UPDATE CUSTOMER SET FirstName=%s,LastName=%s,Street=%s,City=%s,State=%s,Zip=%s,Email=%s"
                " WHERE CustomerID=%s", vals + (cid,), write=True)
            flash("Customer updated.")
        save_phones(cid, f["phones"])
        return redirect(url_for("customer_detail", cid=cid))
    c = run(CUSTOMER_REPORT + " WHERE c.CustomerID=%s", (cid,), one=True) if cid else None
    return render_template("customer_form.html", c=c)


@app.route("/customers/<int:cid>")
def customer_detail(cid):
    c = run(CUSTOMER_REPORT + " WHERE c.CustomerID=%s", (cid,), one=True)
    sales = run("""SELECT s.*, t.Make, t.Model, t.`Year` FROM SALE s JOIN CAR c USING(VIN)
                   JOIN CAR_TYPE t USING(CarTypeID) WHERE s.CustomerID=%s ORDER BY SaleDate DESC""", (cid,))
    appts = run("""SELECT a.*, p.PackageName FROM APPOINTMENT a JOIN SERVICE_PACKAGE p USING(PackageID)
                   WHERE a.CustomerID=%s ORDER BY ScheduledDateTime DESC""", (cid,))
    return render_template("customer_detail.html", c=c, sales=sales, appts=appts)


#TRASH
TRASH_DAYS = 30

@app.route("/customers/<int:cid>/delete", methods=["POST"])
def customer_delete(cid):
    run("UPDATE CUSTOMER SET DeletedAt=NOW() WHERE CustomerID=%s", (cid,), write=True)
    flash(f"Customer moved to the Trash. It can be restored for {TRASH_DAYS} days.")
    return redirect(url_for("customers"))

def purge_old():
    """Permanently remove customers that have been in the Trash longer than TRASH_DAYS.
    Customers that still have sales or appointments are kept (the database needs those records)."""
    run("""DELETE FROM CUSTOMER WHERE DeletedAt IS NOT NULL
           AND DeletedAt < NOW() - INTERVAL %s DAY
           AND NOT EXISTS (SELECT 1 FROM SALE s WHERE s.CustomerID = CUSTOMER.CustomerID)
           AND NOT EXISTS (SELECT 1 FROM APPOINTMENT a WHERE a.CustomerID = CUSTOMER.CustomerID)""",
        (TRASH_DAYS,), write=True)

@app.route("/trash")
def trash():
    purge_old()
    rows = run("""SELECT c.CustomerID, c.FirstName, c.LastName, c.Email, c.DeletedAt,
                  %s - DATEDIFF(NOW(), c.DeletedAt) AS days_left,
                  (SELECT COUNT(*) FROM SALE s WHERE s.CustomerID=c.CustomerID) AS num_sales,
                  (SELECT COUNT(*) FROM APPOINTMENT a WHERE a.CustomerID=c.CustomerID) AS num_appts
                  FROM CUSTOMER c WHERE c.DeletedAt IS NOT NULL ORDER BY c.DeletedAt DESC""", (TRASH_DAYS,))
    return render_template("trash.html", rows=rows, days=TRASH_DAYS)

@app.route("/trash/<int:cid>/restore", methods=["POST"])
def trash_restore(cid):
    run("UPDATE CUSTOMER SET DeletedAt=NULL WHERE CustomerID=%s", (cid,), write=True)
    flash("Customer restored.")
    return redirect(url_for("trash"))

@app.route("/trash/<int:cid>/purge", methods=["POST"])
def trash_purge(cid):
    run("DELETE FROM CUSTOMER WHERE CustomerID=%s AND DeletedAt IS NOT NULL", (cid,), write=True)
    flash("Customer permanently deleted.")
    return redirect(url_for("trash"))


# CARS CATALOG
@app.route("/cars")
def cars():
    types = run("SELECT * FROM CAR_TYPE ORDER BY Make, Model, `Year`")
    rows = run("""SELECT c.VIN, c.Color, t.Make, t.Model, t.`Year`,
                  (SELECT COUNT(*) FROM SALE s WHERE s.VIN=c.VIN) AS sold
                  FROM CAR c JOIN CAR_TYPE t USING(CarTypeID) ORDER BY t.Make, t.Model""")
    return render_template("cars.html", types=types, rows=rows)

@app.route("/cartypes", methods=["POST"])
def add_car_type():
    f = request.form
    run("INSERT INTO CAR_TYPE (Make,Model,`Year`) VALUES (%s,%s,%s)", (f["make"], f["model"], f["year"]), write=True)
    flash("Car type added.")
    return redirect(url_for("cars"))

@app.route("/cars", methods=["POST"])
def add_car():
    f = request.form
    run("INSERT INTO CAR VALUES (%s,%s,%s)", (f["vin"], f["color"], f["cartype"]), write=True)
    flash("Car added.")
    return redirect(url_for("cars"))

@app.route("/cars/<vin>/color", methods=["POST"])
def car_color(vin):
    run("UPDATE CAR SET Color=%s WHERE VIN=%s", (request.form["color"], vin), write=True)
    flash("Car color updated.")
    return redirect(url_for("cars"))


# APPLICATION 1: SALES
@app.route("/sales", methods=["GET", "POST"])
def sales():
    if request.method == "POST":
        f = request.form
        sid = run("INSERT INTO SALE (SaleDate,SoldPrice,DealerCost,CustomerID,VIN) VALUES (%s,%s,%s,%s,%s)",
                  (f["date"], f["price"], f["cost"], f["customer"], f["vin"]), write=True)
        flash("Sale recorded.")
        return redirect(url_for("sale_bill", sid=sid))
    customers_ = run("SELECT CustomerID, FirstName, LastName FROM CUSTOMER WHERE DeletedAt IS NULL ORDER BY LastName")
    free_cars = run("""SELECT c.VIN, c.Color, t.Make, t.Model, t.`Year` FROM CAR c JOIN CAR_TYPE t USING(CarTypeID)
                       WHERE c.VIN NOT IN (SELECT VIN FROM SALE)""")
    rows = run("""SELECT s.*, c.FirstName, c.LastName, t.Make, t.Model, t.`Year`, (s.SoldPrice-s.DealerCost) AS profit
                  FROM SALE s JOIN CUSTOMER c USING(CustomerID) JOIN CAR k USING(VIN)
                  JOIN CAR_TYPE t USING(CarTypeID) ORDER BY SaleDate DESC""")
    return render_template("sales.html", customers=customers_, free_cars=free_cars, rows=rows)

@app.route("/sales/<int:sid>/bill")
def sale_bill(sid):
    s = run("""SELECT s.*, c.FirstName, c.LastName, c.Street, c.City, c.State, c.Zip, c.Email,
               k.Color, t.Make, t.Model, t.`Year`
               FROM SALE s JOIN CUSTOMER c USING(CustomerID) JOIN CAR k USING(VIN)
               JOIN CAR_TYPE t USING(CarTypeID) WHERE s.SaleID=%s""", (sid,), one=True)
    return render_template("sale_bill.html", s=s)


@app.route("/sales/<int:sid>/delete", methods=["POST"])
def sale_delete(sid):
    run("DELETE FROM SALE WHERE SaleID=%s", (sid,), write=True)
    flash("Sale deleted.")
    return redirect(url_for("sales"))


# CATALOG, PARTS, APPOINTMENTS, PACKAGES
@app.route("/catalog")
def catalog():
    parts = run("SELECT * FROM PART ORDER BY PartName")
    tasks = run("""SELECT t.*, pr.PartNo, IF(pr.TaskID IS NULL,'Diagnostic test','Part replacement') AS kind
                   FROM TASK t LEFT JOIN PART_REPLACEMENT pr USING(TaskID) ORDER BY t.TaskID""")
    packages = run("SELECT * FROM SERVICE_PACKAGE ORDER BY CarAge")
    return render_template("catalog.html", parts=parts, tasks=tasks, packages=packages)


@app.route("/parts", methods=["POST"])
def add_part():
    f = request.form
    run("INSERT INTO PART VALUES (%s,%s,%s)", (f["partno"], f["name"], f["price"]), write=True)
    flash("Part added.")
    return redirect(url_for("catalog"))


@app.route("/parts/<partno>/price", methods=["POST"])
def part_price(partno):
    run("UPDATE PART SET UnitPrice=%s WHERE PartNo=%s", (request.form["price"], partno), write=True)
    flash("Part price updated.")
    return redirect(url_for("catalog"))


@app.route("/tasks", methods=["POST"])
def add_task():
    f = request.form
    tid = run("INSERT INTO TASK (Description,LaborHours) VALUES (%s,%s)", (f["desc"], f["hours"]), write=True)
    if f["partno"]:
        run("INSERT INTO PART_REPLACEMENT VALUES (%s,%s)", (tid, f["partno"]), write=True)
    else:
        run("INSERT INTO DIAGNOSTIC_TEST VALUES (%s)", (tid,), write=True)
    flash("Task added.")
    return redirect(url_for("catalog"))


@app.route("/packages", methods=["POST"])
def add_package():
    f = request.form
    pid = run("INSERT INTO SERVICE_PACKAGE (PackageName,CarAge) VALUES (%s,%s)", (f["name"], f["age"]), write=True)
    return redirect(url_for("package", pid=pid))


@app.route("/packages/<int:pid>")
def package(pid):
    p = run("SELECT * FROM SERVICE_PACKAGE WHERE PackageID=%s", (pid,), one=True)
    items = run("""SELECT t.TaskID, t.Description, t.LaborHours, pt.Quantity, (t.LaborHours*pt.Quantity) AS hours
                   FROM PACKAGE_TASK pt JOIN TASK t USING(TaskID) WHERE pt.PackageID=%s""", (pid,))
    all_tasks = run("SELECT * FROM TASK ORDER BY Description")
    return render_template("package.html", p=p, items=items, all_tasks=all_tasks,
                           est=sum(i["hours"] for i in items))


@app.route("/packages/<int:pid>/tasks", methods=["POST"])
def package_add_task(pid):
    f = request.form
    run("INSERT INTO PACKAGE_TASK VALUES (%s,%s,%s)", (pid, f["task"], f["qty"]), write=True)
    return redirect(url_for("package", pid=pid))


@app.route("/packages/<int:pid>/tasks/<int:tid>/delete", methods=["POST"])
def package_remove_task(pid, tid):
    run("DELETE FROM PACKAGE_TASK WHERE PackageID=%s AND TaskID=%s", (pid, tid), write=True)
    return redirect(url_for("package", pid=pid))


#APPLICATION 2: APPOINTMENTS
@app.route("/appointments", methods=["GET", "POST"])
def appointments():
    if request.method == "POST":
        f = request.form
        aid = run("INSERT INTO APPOINTMENT (ScheduledDateTime,CustomerID,VIN,PackageID) VALUES (%s,%s,%s,%s)",
                  (dt(f["when"]), f["customer"], f["vin"], f["package"]), write=True)
        flash("Appointment booked.")
        return redirect(url_for("appointment", aid=aid))
    rows = run("""SELECT a.*, c.FirstName, c.LastName, p.PackageName,
                  TIMESTAMPDIFF(MINUTE, a.DropOffTime, a.PickUpTime) AS minutes,
                  (SELECT COALESCE(SUM(ActualLaborHours*LaborRate+PartCharge),0)
                   FROM SERVICE_LINE l WHERE l.ApptID=a.ApptID) AS total_bill
                  FROM APPOINTMENT a JOIN CUSTOMER c USING(CustomerID) JOIN SERVICE_PACKAGE p USING(PackageID)
                  ORDER BY a.ScheduledDateTime DESC""")
    return render_template("appointments.html", rows=rows,
                           customers=run("SELECT CustomerID, FirstName, LastName FROM CUSTOMER WHERE DeletedAt IS NULL ORDER BY LastName"),
                           cars=run("SELECT c.VIN, t.Make, t.Model, t.`Year` FROM CAR c JOIN CAR_TYPE t USING(CarTypeID)"),
                           packages=run("SELECT * FROM SERVICE_PACKAGE ORDER BY CarAge"))


def load_appointment(aid):
    a = run("""SELECT a.*, c.FirstName, c.LastName, c.Email, k.Color, t.Make, t.Model, t.`Year`, p.PackageName,
               TIMESTAMPDIFF(MINUTE, a.DropOffTime, a.PickUpTime) AS minutes
               FROM APPOINTMENT a JOIN CUSTOMER c USING(CustomerID) JOIN CAR k USING(VIN)
               JOIN CAR_TYPE t USING(CarTypeID) JOIN SERVICE_PACKAGE p USING(PackageID)
               WHERE a.ApptID=%s""", (aid,), one=True)
    lines = run("""SELECT l.*, t.Description, (l.ActualLaborHours*l.LaborRate) AS labor_charge,
                   (l.ActualLaborHours*l.LaborRate+l.PartCharge) AS line_total
                   FROM SERVICE_LINE l JOIN TASK t USING(TaskID) WHERE l.ApptID=%s ORDER BY l.LineNo""", (aid,))
    return a, lines


@app.route("/appointments/<int:aid>")
def appointment(aid):
    a, lines = load_appointment(aid)
    est = run("""SELECT COALESCE(SUM(t.LaborHours*pt.Quantity),0) AS h FROM PACKAGE_TASK pt
                 JOIN TASK t USING(TaskID) WHERE pt.PackageID=%s""", (a["PackageID"],), one=True)["h"]
    return render_template("appointment.html", a=a, lines=lines, est=est,
                           total=sum(l["line_total"] for l in lines),
                           tasks=run("SELECT * FROM TASK ORDER BY Description"))


@app.route("/appointments/<int:aid>/reschedule", methods=["POST"])
def reschedule(aid):
    run("UPDATE APPOINTMENT SET ScheduledDateTime=%s WHERE ApptID=%s", (dt(request.form["when"]), aid), write=True)
    flash("Appointment rescheduled.")
    return redirect(url_for("appointment", aid=aid))


@app.route("/appointments/<int:aid>/dropoff", methods=["POST"])
def dropoff(aid):
    run("UPDATE APPOINTMENT SET DropOffTime=NOW() WHERE ApptID=%s", (aid,), write=True)
    flash("Drop-off time recorded.")
    return redirect(url_for("appointment", aid=aid))


@app.route("/appointments/<int:aid>/pickup", methods=["POST"])
def pickup(aid):
    run("UPDATE APPOINTMENT SET PickUpTime=NOW() WHERE ApptID=%s", (aid,), write=True)
    flash("Pick-up time recorded.")
    return redirect(url_for("service_bill", aid=aid))


def next_line(aid):
    return run("SELECT COALESCE(MAX(LineNo),0)+1 AS n FROM SERVICE_LINE WHERE ApptID=%s", (aid,), one=True)["n"]


@app.route("/appointments/<int:aid>/addpackage", methods=["POST"])
def add_package_lines(aid):
    a, lines = load_appointment(aid)
    if lines:
        flash("This appointment already has service lines.")
        return redirect(url_for("appointment", aid=aid))
    items = run("""SELECT pt.TaskID, pt.Quantity, t.LaborHours, pa.UnitPrice
                   FROM PACKAGE_TASK pt JOIN TASK t ON t.TaskID=pt.TaskID
                   LEFT JOIN PART_REPLACEMENT pr ON pr.TaskID=t.TaskID
                   LEFT JOIN PART pa ON pa.PartNo=pr.PartNo WHERE pt.PackageID=%s""", (a["PackageID"],))
    for i in items:
        run("INSERT INTO SERVICE_LINE VALUES (%s,%s,%s,%s,%s,%s,%s,FALSE)",
            (aid, next_line(aid), i["TaskID"], i["Quantity"], i["LaborHours"] * i["Quantity"],
             request.form["rate"], (i["UnitPrice"] or 0) * i["Quantity"]), write=True)
    flash("Package tasks added as service lines.")
    return redirect(url_for("appointment", aid=aid))


@app.route("/appointments/<int:aid>/addline", methods=["POST"])
def add_line(aid):
    f = request.form
    run("INSERT INTO SERVICE_LINE VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
        (aid, next_line(aid), f["task"], f["qty"], f["hours"], f["rate"], f["part"], 1 if f.get("addon") else 0),
        write=True)
    flash("Service line added.")
    return redirect(url_for("appointment", aid=aid))


@app.route("/appointments/<int:aid>/lines/<int:ln>/delete", methods=["POST"])
def delete_line(aid, ln):
    run("DELETE FROM SERVICE_LINE WHERE ApptID=%s AND LineNo=%s", (aid, ln), write=True)
    return redirect(url_for("appointment", aid=aid))


@app.route("/appointments/<int:aid>/bill")
def service_bill(aid):
    a, lines = load_appointment(aid)
    return render_template("service_bill.html", a=a, lines=lines, total=sum(l["line_total"] for l in lines))


#APPLICATION 3: STATISTICS
@app.route("/stats")
def stats():
    start, end = request.args.get("start"), request.args.get("end")
    rows = None
    if start and end:
        rows = run("""SELECT t.Make, t.Model, t.`Year`, COUNT(*) AS cars_sold,
                      SUM(s.SoldPrice - s.DealerCost) AS profit
                      FROM SALE s JOIN CAR c USING(VIN) JOIN CAR_TYPE t USING(CarTypeID)
                      WHERE s.SaleDate BETWEEN %s AND %s
                      GROUP BY t.CarTypeID, t.Make, t.Model, t.`Year` ORDER BY profit DESC""", (start, end))
    return render_template("stats.html", rows=rows, start=start, end=end)


if __name__ == "__main__":
    app.run(debug=True, port=5001)
