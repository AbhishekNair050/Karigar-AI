"""Regional read-backs for the primary workshop conversation."""

from .db import day
from .language import rupees


def localize(result, pending, locale):
    if locale == "en-IN":
        return
    mr = locale == "mr-IN"
    card = result.get("card") or {}
    intent = result["intent"]
    message = None
    if result["saved"] and pending:
        d = pending["data"]
        if pending["kind"] == "CREATE_JOB":
            who = d["customer"] + " · " + d["vehicle"]
            total = rupees(d["total"])
            message = (
                f"{who} चे काम नोंदवले. एकूण बिल {total} रुपये."
                if mr
                else f"{who} का जॉब सेव हो गया है। कुल बिल {total} रुपये है।"
            )
        elif pending["kind"] in ("RECORD_PAYMENT", "UPDATE_JOB"):
            balance = rupees(d["balance"])
            message = (
                f"नोंद जतन केली. {balance} रुपये बाकी आहेत."
                if mr
                else f"अपडेट सेव हो गया है। {balance} रुपये बाकी हैं।"
            )
    elif (
        intent in ("CREATE_JOB", "UPDATE_DRAFT")
        and card.get("customer")
        and card.get("vehicle")
        and not card.get("repair")
    ):
        who = card["customer"] + " · " + card["vehicle"]
        message = (
            f"{who} — कोणती दुरुस्ती करायची आहे?" if mr else f"{who} में क्या ठीक करना है?"
        )
    elif intent in ("CREATE_JOB", "UPDATE_DRAFT") and all(
        k in card
        for k in (
            "customer",
            "vehicle",
            "repair",
            "total",
            "delivery",
            "labour",
            "parts",
        )
    ):
        due = card["delivery"].replace("T", " ")
        if due == day(1) + " 18:00":
            due = "उद्या संध्याकाळी" if mr else "कल शाम"
        who = card["customer"] + " · " + card["vehicle"]
        p, l, total = (rupees(card[k]) for k in ("parts", "labour", "total"))
        repair = card["repair"]
        message = (
            f"{who}, {repair}. पार्ट {p}, मजुरी {l}, एकूण {total} रुपये. डिलिव्हरी {due}. नोंद करू का?"
            if mr
            else f"{who}, {repair}। पार्ट {p}, लेबर {l}, कुल {total} रुपये हैं। डिलीवरी {due}। जॉब सेव कर दूँ?"
        )
    elif intent in ("RECORD_PAYMENT", "UPDATE_JOB") and card.get("amount"):
        who = card["customer"] + " · " + card["vehicle"] + " · " + card["status"]
        amount, balance = rupees(card["amount"]), rupees(card["balance"])
        method = card["method"]
        message = (
            f"{who}. {method} ने {amount} रुपये मिळाले. {balance} रुपये बाकी. नोंद करू का?"
            if mr
            else f"{who}। {method} से {amount} रुपये मिले। {balance} रुपये बाकी हैं। अपडेट कर दूँ?"
        )
    elif intent == "QUERY_BALANCE" and "balance" in card:
        who, balance = card["customer"], rupees(card["balance"])
        message = (
            f"{who} यांचे {balance} रुपये बाकी आहेत."
            if mr
            else f"{who} जी के {balance} रुपये बाकी हैं।"
        )
    elif intent == "QUERY_SUMMARY":
        total = rupees(card["collections"])
        vehicles = ", ".join(j["vehicle"] for j in card["jobs"]) or "०"
        message = (
            f"आज {total} रुपये जमा झाले. प्रलंबित गाड्या: {vehicles}."
            if mr
            else f"आज {total} रुपये जमा हुए। लंबित गाड़ियाँ: {vehicles}।"
        )
    if message:
        result["message"] = message
