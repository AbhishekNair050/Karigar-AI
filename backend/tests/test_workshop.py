from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from app import provider, speech
from app.db import Payment, day
from app.language import normal
from app.main import make_app
from fastapi.testclient import TestClient
from sqlalchemy import event

DEMO = "Sharma ji ki Activa aayi hai, brake pad change karna hai. 450 ka part aur 200 labour. Kal shaam delivery hai."


class Voice:
    def __init__(self, client):
        self.client = client
        self.id = str(uuid4())
        self.token = None

    def say(self, text, **overrides):
        body = {
            "session_id": self.id,
            "request_id": str(uuid4()),
            "token": self.token,
            "text": text,
        }
        r = self.client.post("/api/command", json=body | overrides)
        assert r.status_code == 200, r.text
        result = r.json()
        self.token = (result["pending"] or {}).get("token")
        return result

    def data(self):
        return self.client.get("/api/workshop").json()


@pytest.fixture
def workshop(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    url = "sqlite:///" + (tmp_path / "test.db").as_posix()
    with TestClient(make_app(url)) as client:
        yield Voice(client), url


def make_job(v):
    v.say(DEMO)
    v.say("Nahi, labour 250 hai.")
    assert v.say("Haan, save karo.")["saved"]


def test_primary_workflow_persistence(workshop):
    v, url = workshop
    base = v.data()
    first = v.say(DEMO)
    assert first["card"] == {
        "customer": "Sharma",
        "vehicle": "Honda Activa",
        "repair": "Brake pad replacement",
        "parts": 45000,
        "labour": 20000,
        "delivery": day(1) + "T18:00",
        "total": 65000,
        "status": "Pending",
    }
    assert len(v.data()["jobs"]) == len(base["jobs"])
    corrected = v.say("Nahi, labour 250 hai.")
    assert corrected["card"] == first["card"] | {"labour": 25000, "total": 70000}
    assert v.say("Haan, save karo.")["saved"]
    job = v.data()["jobs"][0]
    assert job["customer"] == "Sharma" and job["balance"] == 70000
    result = v.say("Sharma ji ki Activa ready hai aur 400 rupaye cash mil gaye.")
    assert result["card"]["balance"] == 30000
    assert v.data()["jobs"][0]["status"] == "Pending"
    assert v.say("Haan.")["saved"]
    assert v.data()["jobs"][0]["status"] == "Ready"
    assert (
        v.say("Sharma ji ke kitne paise baaki hain?")["message"]
        == "Sharma ji ke 300 rupaye baaki hain."
    )
    summary = v.say("Aaj kitna collection hua aur kaunsi gaadi pending hai?")
    assert summary["card"]["collections"] == base["metrics"]["collections"] + 40000
    assert all(
        j["status"] in ("Pending", "In Progress") for j in summary["card"]["jobs"]
    )
    with TestClient(make_app(url)) as second:
        assert second.get("/api/workshop").json()["jobs"][0]["code"] == job["code"]
        assert second.get("/api/workshop").json()["jobs"][0]["balance"] == 30000


def test_context_cancel_and_stale_confirmation(workshop):
    v, _ = workshop
    v.say(DEMO)
    old = v.token
    v.say("Kal nahi, parso.")
    assert v.say("Haan", token=old)["saved"] is False
    assert v.say("Uska labour 250 kar do.")["card"]["delivery"][:10] == day(2)
    assert v.say("Nahi, cancel karo.")["pending"] is None
    assert not v.say("Haan")["saved"]
    assert len(v.data()["jobs"]) == 0


def test_concurrent_confirmation(workshop):
    v, _ = workshop
    v.say(DEMO)
    payload = {"token": v.token, "session_id": v.id, "text": "Haan"}
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(
                lambda _: v.client.post(
                    "/api/command", json=payload | {"request_id": str(uuid4())}
                ).json(),
                range(2),
            )
        )
    assert sum(bool(r["saved"]) for r in results) == 1
    assert len(v.data()["jobs"]) == 1


def test_duplicate_retry(workshop):
    v, _ = workshop
    make_job(v)
    v.say("Customer ne five hundred cash diya.")
    req = str(uuid4())
    assert v.say("yes", request_id=req)["saved"]
    assert v.say("yes", request_id=req)["saved"]
    assert not v.say("yes")["saved"]
    assert v.data()["jobs"][0]["paid"] == 50000


def test_atomic_failure(workshop):
    v, _ = workshop
    make_job(v)
    v.say("Sharma ji ki Activa ready hai aur 400 rupaye cash mil gaye.")

    def fail(*_):
        raise ValueError("Injected payment failure")

    event.listen(Payment, "after_insert", fail)
    try:
        assert not v.say("haan")["saved"]
    finally:
        event.remove(Payment, "after_insert", fail)
    assert (
        v.data()["jobs"][0]["paid"] == 0 and v.data()["jobs"][0]["status"] == "Pending"
    )
    assert v.say("haan")["saved"]


def test_inventory_undo(workshop):
    v, _ = workshop
    v.say("4 brake pad left and 9 engine oil left")
    assert v.say("yes")["saved"]
    d = v.say("Do brake pad use hue aur teen engine oil ki bottle bachi hain.")
    assert [x["after"] for x in d["card"]["changes"]] == [2, 3]
    assert v.say("haan")["saved"]
    assert len(v.data()["movements"]) == 4
    v.say("Pichla update undo karo.")
    assert v.say("haan")["saved"]
    assert [i["quantity"] for i in v.data()["items"][:2]] == [4, 9]
    assert v.say("10 brake pad used")["pending"] is None


@pytest.mark.parametrize(
    "s,amount",
    [
        ("Dedh sau", 150),
        ("Do sau pachaas", 250),
        ("Paanch hazaar", 5000),
        ("दीडशे", 150),
        ("दोनशे", 200),
        ("three hundred", 300),
        ("२५०", 250),
    ],
)
def test_multilingual_numbers(s, amount):
    assert normal(s) == str(amount)


@pytest.mark.parametrize(
    "s",
    [
        "शर्मा जी की एक्टिवा ब्रेक पैड चेंज ४५० का पार्ट और लेबर २०० कल डिलीवरी",
        "शर्मा जी ची ॲक्टिव्हा ब्रेक पॅड बदल parts ४५० मजुरी दोनशे उद्या डिलिव्हरी",
        "Sharma's Activa brake pad replacement, parts 450 and labour two hundred tomorrow evening",
    ],
)
def test_language_intake(workshop, s):
    v, _ = workshop
    preview = v.say(s)
    assert preview["card"]["total"] == 65000
    assert preview["card"]["vehicle"] == "Honda Activa"


def test_ambiguous_and_followup(workshop):
    v, _ = workshop
    make_job(v)
    v.say(DEMO.replace("Activa", "Splendor"))
    v.say("yes")
    p = v.say("Sharma ji ki gaadi ka kya status hai?")
    assert len(p["card"]["options"]) == 2
    selected = v.say("Wahi Activa.")
    assert selected["card"]["vehicle"] == "Honda Activa"
    v.say("Sharma ji ki Activa delivery parso kar do.")
    v.say("yes")
    assert next(
        j
        for j in v.data()["jobs"]
        if j["customer"] == "Sharma" and j["vehicle"] == "Honda Activa"
    )["delivery"][:10] == day(2)


@pytest.mark.parametrize(
    "s",
    [
        "Sharma ji paid -10 cash",
        "Sharma ji paid 10000 cash",
        "Sharma ji paid 0 cash",
        "Sharma ji paid 10.123 cash",
        "Sharma ji delivery 2026-02-30",
    ],
)
def test_invalid_inputs(workshop, s):
    v, _ = workshop
    make_job(v)
    assert v.say(s)["pending"] is None
    assert v.data()["jobs"][0]["paid"] == 0


def test_keyless_missing_fields(workshop):
    v, _ = workshop
    assert v.client.get("/api/health").json()["mode"] == "Keyless"
    assert v.say(
        "Activa ka clutch plate replace karna hai, labour charge three hundred."
    )["pending"]["missing"]
    assert not v.say("yes")["saved"]
    assert len(v.data()["jobs"]) == 0


def test_provider_fallback(workshop, monkeypatch):
    v, _ = workshop
    monkeypatch.setenv("AI_PROVIDER", "openai-compatible")
    monkeypatch.setenv("OPENAI_API_KEY", "test-placeholder")

    def offline(*args, **kwargs):
        raise provider.httpx.ConnectError("offline")

    monkeypatch.setattr(provider.httpx, "post", offline)
    assert v.say("unrecognized request")["intent"] == "UNKNOWN"
    make_job(v)


def test_payment_clarification_correction_and_reversal(workshop):
    v, _ = workshop
    make_job(v)
    assert v.say("Sharma ji paid 100")["pending"]["missing"] == ["method"]
    assert v.say("UPI")["card"]["amount"] == 10000
    assert v.say("Nahi, 150 cash")["card"]["amount"] == 15000
    assert v.say("haan")["saved"]
    assert v.say("Sharma ji paid 150 cash")["pending"] is None
    assert v.say("Ye payment galat record hua hai.")["pending"]["kind"] == "UNDO_ACTION"
    assert v.say("haan")["saved"]
    assert v.data()["jobs"][0]["balance"] == 70000
    assert v.say("Ramesh paid 200 cash")["pending"] is None


def test_stale_concurrent_payment(workshop):
    v, _ = workshop
    make_job(v)
    other = Voice(v.client)
    v.say("Sharma ji paid 400 cash")
    other.say("Sharma ji paid 500 UPI")
    assert other.say("yes")["saved"]
    assert not v.say("yes")["saved"]
    assert v.data()["jobs"][0]["paid"] == 50000


def test_provider_validated_proposal(workshop, monkeypatch):
    v, _ = workshop
    monkeypatch.setenv("AI_PROVIDER", "openai-compatible")
    monkeypatch.setenv("OPENAI_API_KEY", "test-placeholder")

    def response(*args, **kwargs):
        assert kwargs["json"]["response_format"]["json_schema"]["strict"]
        return provider.httpx.Response(
            200,
            request=provider.httpx.Request("POST", "https://example.invalid"),
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"is_job_request":true,"customer":"Mohan","vehicle":"TVS XL","repair":"Wheel alignment","parts_rupees":0,"labour_rupees":300}'
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr(provider.httpx, "post", response)
    result = v.say("Book Mohan at the wheel alignment bay tomorrow")
    assert result["card"]["total"] == 30000
    assert len(v.data()["jobs"]) == 0
    assert v.say("confirm")["saved"]


def test_regional_readbacks_and_delivery(workshop):
    v, _ = workshop
    assert "मजुरी" in v.say(DEMO, locale="mr-IN")["message"]
    assert "नोंदवले" in v.say("होय", locale="mr-IN")["message"]
    assert "रुपये बाकी" in v.say("शर्मा जी के कितने पैसे बाकी हैं", locale="hi-IN")["message"]
    v.say("Activa deliver ho gayi.")
    assert v.say("haan")["saved"]
    assert v.data()["jobs"][0]["status"] == "Delivered"


def test_receipt_mentioning_repair(workshop):
    v, _ = workshop
    make_job(v)
    result = v.say("Sharma paid 400 cash for brake pad replacement")
    assert result["intent"] == "RECORD_PAYMENT"
    assert result["card"]["amount"] == 40000
    assert not result["saved"]


def test_local_recording_and_gemini_partial_intake(workshop, monkeypatch):
    v, _ = workshop
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "placeholder")
    transcript = (
        "Open job for Mohan's TVS XL, wheel alignment, parts 0, labour 300 tomorrow"
    )

    def generate(url, *, headers, json, timeout):
        assert url.endswith("/models/gemini-flash-latest:generateContent")
        assert headers == {"x-goog-api-key": "placeholder"}
        parts = json["contents"][0]["parts"]
        assert parts == [{"text": transcript}]
        output = '{"is_job_request":true,"customer":"Mohan","vehicle":"TVS XL","repair":"Wheel alignment","parts_rupees":0,"labour_rupees":300}'
        return provider.httpx.Response(
            200,
            request=provider.httpx.Request("POST", url),
            json={"candidates": [{"content": {"parts": [{"text": output}]}}]},
        )

    monkeypatch.setattr(provider.httpx, "post", generate)
    monkeypatch.setattr(speech, "transcribe", lambda audio, locale: transcript)
    import io
    import wave

    clip = io.BytesIO()
    with wave.open(clip, "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", ""))
        audio.writeframes(bytes(3200))
    response = v.client.post(
        "/api/transcribe?locale=mr-IN",
        content=clip.getvalue(),
        headers={"content-type": "audio/wav"},
    )
    assert response.json() == {"text": transcript}
    result = v.say(response.json()["text"])
    assert result["pending"]["missing"] == []
    assert result["card"]["vehicle"] == "TVS XL"
    assert result["card"]["total"] == 30000
    assert len(v.data()["jobs"]) == 0
