import re
from datetime import datetime
from uuid import uuid4

from sqlalchemy import select

from . import provider
from .db import (
    Activity,
    Customer,
    Item,
    Job,
    Movement,
    Payment,
    day,
    job_data,
    log,
    now,
    snapshot,
)
from .language import MONEY, date_value, fields, money, normal, rupees

REQUIRED = ("customer", "vehicle", "repair", "parts", "labour", "delivery")


def answer(intent, message, card=None, saved=False):
    return {"intent": intent, "message": message, "card": card, "saved": saved}


def stage(c, kind, data, message, missing=None):
    c.pending = {
        "kind": kind,
        "data": data,
        "missing": missing or [],
        "token": str(uuid4()),
    }
    return answer(kind, message, data)


def create_preview(c, d, correct=False, changed=None):
    missing = [k for k in REQUIRED if d.get(k) is None]
    if missing:
        return stage(
            c,
            "CREATE_JOB",
            d,
            (
                f"What needs repairing on {d['customer']}'s {d['vehicle']}?"
                if missing[0] == "repair"
                else f"Please tell me the {missing[0]} for this job."
            ),
            missing,
        )
    d["total"] = d["parts"] + d["labour"]
    d["status"] = "Pending"
    due = (
        "kal shaam"
        if d["delivery"] == day(1) + "T18:00"
        else d["delivery"].replace("T", " ")
    )
    if correct and changed == {"labour"}:
        msg = f"Theek hai. Labour {rupees(d['labour'])} rupaye kar diya hai. Naya total {rupees(d['total'])} rupaye hai. Save kar doon?"
    else:
        repair = (
            "brake pad change"
            if d["repair"] == "Brake pad replacement"
            else d["repair"]
        )
        msg = f"{d['customer']} ji ki {d['vehicle'].split()[-1]} ka {repair} karna hai. Total {rupees(d['total'])} rupaye hain aur {due} delivery hai. Job save kar doon?"
    return stage(c, "CREATE_JOB", d, msg)


def validate_payment(j, amount, method, payments, separate=False):
    if not 0 < amount <= j["balance"]:
        raise ValueError("Payment must be positive and within the outstanding balance.")
    for recent in payments:
        if (
            recent["job_id"] == j["id"]
            and recent["amount"] == amount
            and recent["method"] == method
            and 0
            <= (
                datetime.fromisoformat(now()) - datetime.fromisoformat(recent["at"])
            ).total_seconds()
            < 60
            and not separate
        ):
            raise ValueError(
                "An identical payment was just recorded. For a second receipt, repeat with 'separate payment'."
            )


def update_preview(c, d, kind):
    j, amount, method = d["before"], d["amount"], d["method"]
    msg = f"{j['customer']} ji ki {j['vehicle'].split()[-1]} {d['status']} hai. "
    msg += (
        f"{rupees(j['total'])} mein se {rupees(amount)} rupaye {method} mil gaye hain aur {rupees(d['balance'])} rupaye baaki hain."
        if amount
        else "Delivery " + d["delivery"].replace("T", " ") + "."
    )
    return stage(
        c,
        kind,
        d,
        msg + " Update kar doon?",
    )


def latest(db):
    return db.scalars(
        select(Activity)
        .where(Activity.undone == 0, Activity.kind != "undo")
        .order_by(Activity.id.desc())
    ).first()


def execute(db, c, p):
    k, d = p["kind"], p["data"]
    if k == "CREATE_JOB":
        cust = db.scalars(
            select(Customer).where(Customer.name == d["customer"])
        ).first() or Customer(name=d["customer"])
        j = Job(customer=cust, **{key: d[key] for key in REQUIRED if key != "customer"})
        db.add(j)
        db.flush()
        c.reference = j.id
        log(
            db,
            "Repair job created",
            f"{cust.name} · {j.vehicle}",
            "job",
            {"created": j.id},
        )
        msg = f"{cust.name} ji ki {j.vehicle.split()[-1]} ka job save ho gaya hai. Total bill {rupees(j.parts + j.labour)} rupaye hai."
    elif k in ("UPDATE_JOB", "RECORD_PAYMENT"):
        j = db.get(Job, d["job_id"])
        if not j or job_data(j) != d["before"]:
            raise ValueError(
                "Job changed since the preview. Cancel and request a fresh update."
            )
        rev = {"job": j.id, "status": j.status, "delivery": j.delivery}
        if d["amount"]:
            pay = Payment(job_id=j.id, amount=d["amount"], method=d["method"])
            db.add(pay)
            db.flush()
            rev["payment"] = pay.id
        j.status, j.delivery, j.modified = d["status"], d["delivery"], now()
        detail = f"{j.customer.name} · {j.vehicle} · {j.status}"
        if d["amount"]:
            detail += f" · {rupees(d['amount'])} rupaye {d['method']}"
        log(
            db,
            "Payment recorded" if d["amount"] else "Repair job updated",
            detail,
            "payment" if d["amount"] else "job",
            rev,
        )
        msg = f"{j.customer.name} ji ka update save ho gaya. {rupees(d['balance'])} rupaye baaki hain."
    elif k == "UPDATE_INVENTORY":
        rev = []
        for change in d["changes"]:
            item = db.get(Item, change["id"])
            if item.quantity != change["before"]:
                raise ValueError("Stock changed. Cancel and request a fresh preview.")
        for change in d["changes"]:
            item = db.get(Item, change["id"])
            delta = change["after"] - item.quantity
            rev.append({"id": item.id, "delta": delta})
            item.quantity = change["after"]
            db.add(Movement(item_id=item.id, delta=delta))
        log(
            db,
            "Stock updated",
            ", ".join(x["name"] for x in d["changes"]),
            "inventory",
            {"stock": rev},
        )
        msg = "Stock quantities saved."
    elif k == "UNDO_ACTION":
        a = latest(db)
        if not a or a.id != d["id"] or not a.reverse:
            raise ValueError("Workshop records changed. Request undo again.")
        rev = a.reverse
        if "created" in rev:
            db.delete(db.get(Job, rev["created"]))
            c.reference = None
        if "job" in rev:
            j = db.get(Job, rev["job"])
            j.status, j.delivery, j.modified = rev["status"], rev["delivery"], now()
            if rev.get("payment"):
                db.delete(db.get(Payment, rev["payment"]))
        for x in rev.get("stock", []):
            db.get(Item, x["id"]).quantity -= x["delta"]
            db.add(Movement(item_id=x["id"], delta=-x["delta"]))
        a.undone = 1
        log(db, "Update reversed", a.title, "undo")
        msg = "Last workshop update reversed."
    else:
        raise ValueError("Please complete the preview first.")
    c.pending = None
    receipt = (
        {
            "code": f"JOB-{c.reference:04}",
            "customer": d["customer"],
            "total": d["total"],
        }
        if k == "CREATE_JOB"
        else None
    )
    return answer("CONFIRM_ACTION", msg, receipt, saved=True)


def stock(db, c, s):
    changes = []
    for clause in re.split(r"\b(?:aur|and|aani)\b|और|आणि|[,;]", s):
        items = [i for i in db.scalars(select(Item)) if i.name.lower() in clause]
        nums = re.findall(r"\d+(?:\.\d+)?", clause)
        if len(items) != 1 or len(nums) != 1 or "." in nums[0]:
            raise ValueError("Please give one whole quantity per named stock item.")
        item = items[0]
        qty = int(nums[0])
        if re.search(r"used|use|consumed|deduct", clause):
            after = item.quantity - qty
        elif re.search(r"left|set|bach|remain", clause):
            after = qty
        else:
            raise ValueError("Say whether the quantity was used or is left.")
        if not 0 <= after <= 100000 or any(x["id"] == item.id for x in changes):
            raise ValueError(
                "Invalid stock change. Check the available quantity and item name."
            )
        changes.append(
            {"id": item.id, "name": item.name, "before": item.quantity, "after": after}
        )
    summary = ", ".join(
        f"{x['name']} from {x['before']} to {x['after']}" for x in changes
    )
    return stage(
        c, "UPDATE_INVENTORY", {"changes": changes}, summary + ". Save stock changes?"
    )


def turn(db, c, raw, token=None, chosen=None):
    s = normal(raw)
    p = c.pending
    if re.search(r"\bcancel\b", s) and not re.search(r"cancel (?:the )?job", s):
        c.pending = None
        return answer("CANCEL_ACTION", "Draft cancelled.")
    if re.fullmatch(
        r"(?:haan|ha|han|yes|confirm|save|ok|okay)(?:[\s,]+(?:haan|save|karo|it|please|confirm))*[.! ]*",
        s,
    ):
        if not p:
            return answer(
                "CONFIRM_ACTION", "There is no update waiting for confirmation."
            )
        if token != p["token"]:
            return answer(
                "CONFIRM_ACTION",
                "Please review the current preview before confirming.",
                p["data"],
            )
        if p["missing"]:
            return answer(
                p["kind"], "I still need " + ", ".join(p["missing"]) + ".", p["data"]
            )
        return execute(db, c, p)
    if re.search(
        r"(?:^|\s)(?:minus|negative)\b|[-−]\s*\d|\d+\.\d{3,}",
        re.sub(r"\b(?:\d{4}-\d{2}-\d{2}|job-\d+)\b", "", s),
    ):
        raise ValueError(
            "Please repeat the amount. Use a positive value and at most two decimal places."
        )
    if p and p["kind"] == "CHOOSE_JOB":
        options = p["data"]["options"]
        matches = [o for o in options if o["code"].lower() in s]
        if not matches:
            named = [
                o
                for o in options
                if any(
                    re.search(r"\b" + re.escape(w) + r"\b", s)
                    for w in normal(o["customer"]).split()
                )
            ]
            vehicles = [o for o in options if normal(o["vehicle"]).split()[-1] in s]
            matches = [o for o in (named or options) if o in (vehicles or options)]
        if len(matches) != 1:
            return answer(
                "QUERY_JOB", "Please say the vehicle or exact job ID.", p["data"]
            )
        c.pending = None
        return turn(db, c, p["data"]["original"], chosen=matches[0]["id"])
    f = fields(s)
    if p and p["kind"] == "CREATE_JOB":
        key = next(iter(p["missing"]), None)
        if key and not f:
            if key in ("parts", "labour") and re.fullmatch(MONEY, s):
                f[key] = money(s)
            elif key in ("customer", "vehicle", "repair") and len(raw) <= 100:
                f[key] = raw.strip().title()
        if not f:
            return answer(
                "UPDATE_DRAFT",
                "Please repeat the field and its value, or say cancel.",
                p["data"],
            )
        result = create_preview(c, {**p["data"], **f}, True, set(f))
        result["intent"] = "UPDATE_DRAFT"
        return result
    if p and p["kind"] == "CLARIFY_PAYMENT":
        combined = p["data"]["original"] + " " + raw
        c.pending = None
        return turn(db, c, combined, chosen=p["data"]["job_id"])
    if (
        p
        and p["kind"] in ("RECORD_PAYMENT", "UPDATE_JOB")
        and re.search(r"\d|cash|upi", s)
    ):
        d = p["data"]
        nums = re.findall(MONEY, s)
        if len(nums) > 1:
            raise ValueError("Repeat one payment amount and method.")
        corrected = nums[0] if nums else rupees(d["amount"])
        method = "cash" if "cash" in s else "upi" if "upi" in s else d["method"]
        if not method or not d["amount"]:
            return answer(
                "UPDATE_DRAFT", "Please cancel and give the revised update.", d
            )
        amount = money(corrected)
        method = "Cash" if method.lower() == "cash" else "UPI"
        validate_payment(
            d["before"],
            amount,
            method,
            snapshot(db)["payments"],
            "separate payment" in s,
        )
        revised = {
            **d,
            "amount": amount,
            "method": method,
            "balance": d["before"]["balance"] - amount,
        }
        return update_preview(c, revised, p["kind"])
    if p:
        return answer(
            p["kind"], "Please confirm this preview or say cancel.", p["data"]
        )
    if re.search(r"undo|galat record|wrong payment", s):
        a = latest(db)
        if not a or not a.reverse or ("payment" in s and a.kind != "payment"):
            return answer(
                "UNDO_ACTION", "There is no eligible latest update to reverse."
            )
        return stage(
            c,
            "UNDO_ACTION",
            {"id": a.id, "activity": a.title, "detail": a.detail},
            f"Undo {a.title}, {a.detail}? Please confirm.",
        )
    if re.search(r"\b(?:used|use|left|stock|inventory|bach\w*|deduct)\b", s):
        if re.search(r"\d", s):
            return stock(db, c, s)
        items = snapshot(db)["items"]
        return answer(
            "QUERY_INVENTORY",
            ", ".join(f"{i['name']} {i['quantity']}" for i in items),
            {"items": items},
        )
    receipt = re.search(r"\b(?:cash|upi|paid|received|payment|diye|mil gaye)\b", s)
    arrived_for_work = (
        "vehicle" in f
        and ("parts" in f or "labour" in f)
        and re.search(
            r"\b(?:is here|has arrived|came in|just arrived|was brought in)\b", s
        )
    )
    if (
        arrived_for_work
        and not receipt
        and not re.search(r"\b(?:status|balance|baaki|owe|how much)\b|\?", s)
    ):
        return create_preview(c, f)
    if not receipt and (
        ("repair" in f and not re.search(r"status|query|balance|baaki|owe", s))
        or re.search(r"new job|create job|open job|aayi hai", s)
    ):
        if any(
            k not in f for k in ("customer", "vehicle", "repair", "parts", "labour")
        ):
            extra, _ = provider.interpret(raw)
            f = {**extra, **f}
        return create_preview(c, f)
    data = snapshot(db)
    if re.search(
        r"collect(?:ion|ed)?\b|collections|summary|paisa aaya|pending jobs|pending gaadi|kaunsi gaadi|which (?:vehicles|bikes)|pending vehicles|pending repairs|tomorrow.s deliveries|deliveries tomorrow",
        s,
    ):
        if "delivery" in s or "deliveries" in s:
            when = (date_value(s) or day() + "T18:00")[:10]
            jobs = [
                j
                for j in data["jobs"]
                if j["delivery"][:10] == when
                and j["status"] not in ("Delivered", "Cancelled")
            ]
            return answer(
                "QUERY_JOB",
                f"{len(jobs)} deliveries. "
                + ", ".join(j["customer"] + " " + j["vehicle"] for j in jobs),
                {"jobs": jobs},
            )
        jobs = [j for j in data["jobs"] if j["status"] in ("Pending", "In Progress")]
        total = sum(
            x["amount"]
            for x in data["payments"]
            if x["at"][:10] == day() and ("cash" not in s or x["method"] == "Cash")
        )
        return answer(
            "QUERY_SUMMARY",
            f"Aaj {rupees(total)} rupaye collection hua. Pending gaadi: "
            + (", ".join(j["vehicle"] for j in jobs) or "koi nahi")
            + ".",
            {"collections": total, "jobs": jobs},
        )
    if re.search(r"sabse zyada|owes most|highest balance", s):
        sums = {}
        for j in data["jobs"]:
            if j["status"] != "Cancelled":
                sums[j["customer"]] = sums.get(j["customer"], 0) + j["balance"]
        name = max(sums, key=sums.get) if sums else ""
        return answer(
            "QUERY_BALANCE",
            f"{name} · {rupees(sums.get(name, 0))} rupaye baaki.",
            {"customer": name, "balance": sums.get(name, 0)},
        )
    status = next(
        (
            v
            for k, v in [
                ("deliver ho", "Delivered"),
                ("delivered", "Delivered"),
                ("ready", "Ready"),
                ("in progress", "In Progress"),
                ("mark pending", "Pending"),
                ("mark cancelled", "Cancelled"),
                ("cancel job", "Cancelled"),
            ]
            if k in s
        ),
        None,
    )
    method = "Cash" if "cash" in s else "UPI" if "upi" in s else None
    payment = bool(receipt)
    if payment and "repair" in f and re.search(r"\bfor\b", s):
        # In a receipt, "for brake pad replacement" describes the work.
        payer = fields(re.split(r"\bfor\b", s, maxsplit=1)[0]).get("customer")
        if payer:
            f["customer"] = payer
        else:
            f.pop("customer", None)
    balance = bool(re.search(r"baaki|balance|owe", s))
    if not (status or payment or balance or "status" in s or "delivery" in s):
        extra, query = provider.interpret(raw)
        if query:
            commands = {
                "today_summary": "today summary",
                "today_cash": "cash collection",
                "tomorrow_deliveries": "deliveries tomorrow",
                "highest_balance": "highest balance",
                "inventory": "inventory",
            }
            return turn(db, c, commands[query])
        return (
            create_preview(c, {**extra, **f})
            if extra
            else answer(
                "UNKNOWN",
                "Try a repair job, payment, stock update or today's collection. Please repeat with the customer and vehicle.",
            )
        )
    jobs = data["jobs"]
    names = [
        j["customer"]
        for j in jobs
        if any(
            re.search(r"\b" + re.escape(w) + r"\b", s)
            for w in normal(j["customer"]).split()
        )
    ]
    if chosen:
        jobs = [j for j in jobs if j["id"] == chosen]
    elif names or f.get("vehicle") or f.get("customer"):
        jobs = [
            j
            for j in jobs
            if (not names or j["customer"] in names)
            and (
                not f.get("customer") or f["customer"].lower() in j["customer"].lower()
            )
            and (not f.get("vehicle") or j["vehicle"] == f["vehicle"])
        ]
    elif re.search(
        r"^(?:customer\b|uska\b|usne\b|uski\b|wahi\b|his\b|her\b|it\b|that\b|paid\b|record\b|payment\b|received\b|\d|cash\b|upi\b|kitne\b|balance\b|how much\b|delivery\b|status\b|ready\b)",
        s,
    ):
        jobs = [j for j in jobs if j["id"] == c.reference]
    else:
        jobs = []
    if len(jobs) > 1:
        return stage(
            c,
            "CHOOSE_JOB",
            {"original": raw, "options": jobs},
            "Which job? "
            + " ya ".join(
                j["customer"] + " " + j["vehicle"] + " " + j["code"] for j in jobs
            ),
            ["vehicle or job ID"],
        )
    if not jobs:
        return answer(
            "QUERY_JOB",
            "I could not match a job. Please repeat with the customer's name and vehicle.",
        )
    j = jobs[0]
    c.reference = j["id"]
    if balance and not payment:
        return answer(
            "QUERY_BALANCE",
            f"{j['customer']} ji ke {rupees(j['balance'])} rupaye baaki hain.",
            {"customer": j["customer"], "balance": j["balance"]},
        )
    if not status and not payment and not f.get("delivery"):
        return answer(
            "QUERY_JOB", f"{j['customer']} ji ki {j['vehicle']} {j['status']} hai.", j
        )
    amount = 0
    if payment:
        nums = re.findall(MONEY, s)
        if len(nums) > 1:
            raise ValueError("Please repeat a single payment amount.")
        if not method or not nums:
            missing = [] if nums else ["amount"]
            if not method:
                missing.append("method")
            return stage(
                c,
                "CLARIFY_PAYMENT",
                {"job_id": j["id"], "original": raw, "customer": j["customer"]},
                "Please give the payment "
                + " and ".join(missing)
                + ". Use cash or UPI.",
                missing,
            )
        amount = money(nums[0])
        validate_payment(j, amount, method, data["payments"], "separate payment" in s)
    d = {
        "job_id": j["id"],
        "before": j,
        "customer": j["customer"],
        "vehicle": j["vehicle"],
        "amount": amount,
        "method": method,
        "status": status or j["status"],
        "balance": j["balance"] - amount,
        "delivery": f.get("delivery", j["delivery"]),
    }
    return update_preview(
        c, d, "UPDATE_JOB" if status or not payment else "RECORD_PAYMENT"
    )
