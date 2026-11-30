import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal

from .db import IST, day

ALIASES = {
    "aktiva": "activa",
    "brake pads": "brake pad",
    "break pad": "brake pad",
    "पैसे आले": "collection",
    "द्यायची": "delivery",
    "दिली": "delivered",
    "कितना पैसा आया": "collection",
    "शर्मांची": "sharma ji ki",
    "शर्मांचे": "sharma ji ke",
    "परवा": "parso",
    "परसों": "parso",
    "उद्या": "kal",
    "कल": "kal",
    "आज": "aaj",
    "शाम": "shaam",
    "संध्याकाळी": "shaam",
    "एक्टिवा": "activa",
    "ॲक्टिव्हा": "activa",
    "अ‍ॅक्टिव्हा": "activa",
    "एक्टिव्हा": "activa",
    "स्प्लेंडर": "splendor",
    "ब्रेक पैड": "brake pad",
    "ब्रेक पॅड": "brake pad",
    "ब्रेक पेड": "brake pad",
    "इंजन ऑयल": "engine oil",
    "शर्मा": "sharma",
    "जी": "ji",
    "की": "ki",
    "का": "ka",
    "के": "ke",
    "पार्ट": "part",
    "पार्ट्स": "parts",
    "मजुरी": "labour",
    "मजदूरी": "labour",
    "लेबर": "labour",
    "लेबल": "labour",
    "नकद": "cash",
    "कैश": "cash",
    "रोख": "cash",
    "यूपीआई": "upi",
    "रुपये": "rupaye",
    "रुपए": "rupaye",
    "रुपयांचा": "rupaye",
    "बाकी": "baaki",
    "पेंडिंग": "pending",
    "तयार": "ready",
    "तैयार": "ready",
    "रेडी": "ready",
    "मिले": "mile",
    "मिल": "mil",
    "डिलीवरी": "delivery",
    "डिलिव्हरी": "delivery",
    "गाड़ी": "gaadi",
    "गाडी": "gaadi",
    "कलेक्शन": "collection",
    "हाँ": "haan",
    "हां": "haan",
    "होय": "haan",
    "हो": "haan",
    "सेव": "save",
    "करो": "karo",
    "करा": "karo",
    "नहीं": "nahi",
    "नाही": "nahi",
    "रद्द": "cancel",
    "बदल": "change",
    "बदलना": "change",
    "चेंज": "change",
    "कितने": "kitne",
    "किती": "kitne",
    "पैसे": "paise",
    "सारांश": "summary",
    "काम": "repair",
    "कलपुर्जे": "parts",
    "दोनशे": "200",
    "दीडशे": "150",
    "डेढ़ सौ": "150",
    "ढाई सौ": "250",
    "पांच": "paanch",
    "पाँच": "paanch",
    "हज़ार": "hazaar",
    "हजार": "hazaar",
    "सौ": "sau",
    "दो": "do",
    "दोन": "do",
    "तीन": "teen",
    "पचास": "pachaas",
    "चार": "chaar",
    "सात": "saat",
    "सहा": "six",
    "पन्नास": "pachaas",
    "शंभर": "100",
    "वापरले": "used",
    "वापरली": "used",
    "बचे": "left",
    "उरले": "left",
    "इंजिन ऑइल": "engine oil",
    "मिळाले": "received",
    "ची": "ki",
    "शर्माजी": "sharma ji",
    "और": "aur",
    "आणि": "aur",
    "बची": "left",
    "यूज": "used",
    "यूज़": "used",
    "जमा": "collection",
    "वसुली": "collection",
    "वसूली": "collection",
    "संकलन": "collection",
    "पैसा आया": "paisa aaya",
    "प्रलंबित": "pending",
    "लंबित": "pending",
    "वाहने": "vehicles",
    "कोणती": "kaunsi",
    "कौनसी": "kaunsi",
    "कौन सी": "kaunsi",
    "डिलिवर": "delivered",
    "डिलीवर": "delivered",
    "स्थिती": "status",
    "स्थिति": "status",
    "स्टेटस": "status",
    "युपीआय": "upi",
    "यूपीआय": "upi",
    "पार्टचा": "part",
    "पार्ट्सचे": "parts",
    "ब्रेकपैड": "brake pad",
    "ऑइल": "oil",
    "दुरुस्ती": "repair",
    "झाली": "done",
    "मायनस": "minus",
    "माइनस": "minus",
    "सोडा": "cancel",
    "रद्द करा": "cancel",
}
ONES = {
    "zero": 0,
    "one": 1,
    "ek": 1,
    "two": 2,
    "do": 2,
    "three": 3,
    "teen": 3,
    "four": 4,
    "chaar": 4,
    "char": 4,
    "five": 5,
    "paanch": 5,
    "panch": 5,
    "six": 6,
    "seven": 7,
    "saat": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "pachaas": 50,
    "pachas": 50,
    "dhai": 2.5,
    "dedh": 1.5,
}
SCALES = {"sau": 100, "hundred": 100, "thousand": 1000, "hazaar": 1000, "hazar": 1000}
VEHICLES = {
    "activa": "Honda Activa",
    "splendor": "Hero Splendor",
    "jupiter": "TVS Jupiter",
    "pulsar": "Bajaj Pulsar",
    "access": "Suzuki Access",
    "classic": "Royal Enfield Classic",
    "fz": "Yamaha FZ",
    "dio": "Honda Dio",
    "shine": "Honda Shine",
}
REPAIRS = {
    "brake pad": "Brake pad replacement",
    "clutch plate": "Clutch plate replacement",
    "engine oil": "Engine oil change",
    "air filter": "Air filter replacement",
    "chain": "Chain adjustment",
    "general service": "General service",
    "brake service": "Brake service",
}
MONEY = r"(\d+(?:\.\d{1,2})?)(?![\d.])"


def normal(raw):
    s = (
        unicodedata.normalize("NFC", raw.lower())
        .replace("’", "'")
        .replace("₹", " ")
        .replace("−", "-")
    )
    s = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in s)
    for k in sorted(ALIASES, key=len, reverse=True):
        s = re.sub(r"(?<!\w)" + re.escape(k) + r"(?!\w)", ALIASES[k], s)
    s = re.sub(r"(?<=\d)\.(?!\d)", " ", s.replace("।", "."))
    s = re.sub(r"(?<=\d),(?=\d{2,3}(?:\D|$))", "", s)
    words = "|".join(ONES | SCALES)
    s = re.sub(r"\b(hundred|thousand) and (?=(?:" + words + r")\b)", r"\1 ", s)

    def convert(m):
        value = chunk = 0
        for token in m.group().strip().split():
            if token in ONES:
                chunk += ONES[token]
            elif SCALES[token] == 100:
                chunk = (chunk or 1) * 100
            else:
                value += (chunk or 1) * 1000
                chunk = 0
        return str(int(value + chunk)) + " "

    # 'do' is also a Hindi verb. Preserve it unless adjacent to a quantity or scale.
    s = re.sub(r"\bdo\b(?=\s*(?:[?.!,]|$))", "karo", s)
    return re.sub(
        r"\s+", " ", re.sub(r"\b(?:(?:" + words + r")\b\s*)+", convert, s)
    ).strip()


def date_value(s):
    if re.search(r"\b(yesterday|beeta kal|pichla kal)\b", s):
        raise ValueError("Please give a delivery date today or later.")
    found = re.findall(
        r"\b(?:day after tomorrow|tomorrow|today|parso|kal|aaj|monday|tuesday|wednesday|thursday|friday|saturday|sunday|\d{4}-\d{2}-\d{2})\b",
        s,
    )
    if len(set(found)) > 1 and not re.search(r"nahi|instead|not", s):
        raise ValueError("Which delivery date should I use?")
    if not found:
        return None
    token = found[-1]
    offsets = {
        "day after tomorrow": 2,
        "parso": 2,
        "kal": 1,
        "tomorrow": 1,
        "today": 0,
        "aaj": 0,
    }
    if token in offsets:
        d = day(offsets[token])
    elif token[0].isdigit():
        d = date.fromisoformat(token).isoformat()
        if d < day():
            raise ValueError("Delivery date has already passed.")
    else:
        idx = [
            "monday",
            "tuesday",
            "wednesday",
            "thursday",
            "friday",
            "saturday",
            "sunday",
        ].index(token)
        d = day((idx - datetime.now(IST).weekday()) % 7)
    return d + ("T09:00" if re.search(r"morning|subah|सकाळी|सुबह", s) else "T18:00")


def money(x):
    value = Decimal(x) * 100
    if value != value.to_integral() or not 0 <= value <= 100000000:
        raise ValueError(
            "Amount must be between zero and ten lakh rupees, with up to two decimal places."
        )
    return int(value)


def rupees(p):
    return f"{p // 100}" if p % 100 == 0 else f"{p / 100:.2f}"


def charge(s, label):
    # Prefer amount before label when a connective directly binds them.
    patterns = [
        MONEY
        + r"\s*(?:(?:rupaye|rupees?)\s+)?(?:ka|ke|for|is(?:\s+for)?)\s+(?:the\s+)?"
        + label,
        r"(?:^|[,.;]|\baur\b|\band\b)\s*" + MONEY + r"\s*" + label,
        label + r"\s*(?:(?:cost|charge|is|hai|to|charge is|rs|rupaye)\s*)*" + MONEY,
        MONEY + r"\s*" + label,
    ]
    for pattern in patterns:
        m = re.search(pattern, s)
        if m:
            return money(m.group(1))
    return None


def fields(s):
    found = {}
    for key, aliases in [("vehicle", VEHICLES), ("repair", REPAIRS)]:
        for k, v in aliases.items():
            if re.search(r"\b" + k + r"\b", s):
                found[key] = v
                break
    match = re.search(
        r"(?:^|\bfor |\bcustomer |\bname )([\w\u0900-\u097f]+(?: [\w\u0900-\u097f]+)?)(?:\s+ji\b|\s+(?:ki|ka)\s+(?:activa|splendor)|'s\b)",
        s,
    )
    simple = re.search(
        r"\b(?:customer(?: is)?|for)\s+(?!(?:ne|has|paid|gave|the|parts?|labour)\b)([a-z\u0900-\u097f]+)",
        s,
    )
    if match or simple:
        found["customer"] = re.sub(r"\s+ji$", "", (match or simple).group(1)).title()
    for k, label in [
        ("parts", r"(?:parts?|spares?)\b"),
        ("labour", r"(?:labou?r|labor)\b"),
    ]:
        n = charge(s, label)
        if n is not None:
            found[k] = n
    deadline = date_value(s)
    if deadline:
        found["delivery"] = deadline
    return found
