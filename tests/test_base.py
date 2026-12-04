# Tests de base : chat, connexion au dashboard, suivi des ventes.
# Lancer depuis la racine du projet :  python -m pytest tests -q
# Base SQLite temporaire, aucun appel a OpenAI, aucun email envoye.
import os, sys, tempfile, types, uuid

_db = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = "sqlite:///" + _db.replace("\\", "/")
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ["SUPERADMIN_PASSWORD"] = "mot-de-passe-de-test-superadmin"
os.environ["REPORTS_AUTO"] = "0"

SENT = []
_fake = types.ModuleType("resend")
_fake.api_key = None
_fake.Emails = type("E", (), {"send": staticmethod(lambda p: SENT.append(p) or {"id": "t"})})
sys.modules["resend"] = _fake
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest
from fastapi.testclient import TestClient
import chatbot

TOKEN, PWD = "boutique_test", "bon-mot-de-passe"
SEEN = {}


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    chatbot._RATE.clear()
    SENT.clear()
    def fake_ai(messages, shop_mode):
        SEEN["last"] = messages
        return "Bonjour, je peux vous aider.", [], ""
    monkeypatch.setattr(chatbot, "ask_assistant", fake_ai)
    monkeypatch.setattr(chatbot, "detect_visitor_language", lambda *a, **k: "fr")
    db = chatbot.SessionLocal()
    if not db.query(chatbot.Client).filter(chatbot.Client.token == TOKEN).first():
        db.add(chatbot.Client(token=TOKEN, business_name="Boutique Test", system_prompt="Boutique de test.",
                              admin_password=chatbot.hash_password(PWD), client_email="test@example.com"))
        db.commit()
    db.close()
    yield


api = TestClient(chatbot.app)


def chat(message="bonjour", token=TOKEN, conv=None, ip="10.0.0.1"):
    return api.post("/chat", json={"message": message, "client_token": token, "conversation_id": conv},
                    headers={"x-forwarded-for": ip})


# ── /chat ──
def test_chat_repond():
    r = chat()
    assert r.status_code == 200 and r.json()["conversation_id"]


def test_chat_refuse_token_inconnu():
    SEEN.clear()
    assert chat(token="inconnu").status_code == 404
    assert "last" not in SEEN          # aucun appel a l'IA


def test_chat_coupe_les_messages_trop_longs():
    chat("a" * 10000)
    visiteur = [m["content"] for m in SEEN["last"] if m["role"] == "user"]
    assert len(visiteur[-1]) <= 1500


def test_chat_limite_par_ip():
    codes = [chat(ip="10.0.0.9").status_code for _ in range(101)]
    assert codes[-1] == 429 and codes[0] == 200


def test_chat_ne_reprend_pas_la_conversation_d_un_autre_client():
    other = "autre_" + uuid.uuid4().hex[:6]
    db = chatbot.SessionLocal()
    db.add(chatbot.Client(token=other, business_name="Autre", admin_password="x"))
    db.commit(); db.close()
    conv = chat(token=other).json()["conversation_id"]
    assert chat(conv=conv).json()["conversation_id"] != conv


# ── /admin/login ──
def login(pwd, ip="10.0.1.1", token=TOKEN):
    return api.post("/admin/login", json={"client_token": token, "password": pwd}, headers={"x-forwarded-for": ip})


def test_login_ok_et_mauvais_mot_de_passe():
    assert login(PWD).status_code == 200
    assert login("faux").status_code == 401


def test_login_bloque_apres_10_essais_sur_un_compte():
    codes = [login("faux%d" % i, ip="10.0.2.%d" % i).status_code for i in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429


def test_login_bloque_apres_20_essais_depuis_une_ip():
    codes = [login("faux", ip="10.0.3.3", token="x%d" % i).status_code for i in range(21)]
    assert codes[-1] == 429


def test_superadmin_sans_mot_de_passe():
    assert api.get("/superadmin/demos").status_code == 401
    assert api.get("/superadmin/demos", headers={"X-Superadmin-Password": "mot-de-passe-de-test-superadmin"}).status_code == 200


# ── /track-order ──
def conversation_avec_message():
    conv = chat(ip="10.0.4.%d" % (uuid.uuid4().int % 250)).json()["conversation_id"]
    return conv


def order(conv, ref, total):
    return api.post("/track-order", json={"client_token": TOKEN, "conversation_id": conv,
                                          "order_id": ref, "total": total}).json().get("attributed", "ERREUR")


def test_commande_normale_attribuee_une_seule_fois_par_conversation():
    conv = conversation_avec_message()
    assert order(conv, "A-" + conv, 59) is True
    assert order(conv, "B-" + conv, 59) is False


def test_commande_sans_conversation_ou_montant_absurde_refusee():
    assert order(str(uuid.uuid4()), "X1", 50) is False
    assert order(conversation_avec_message(), "X2", 999999) is False
    assert order(conversation_avec_message(), "X3", -5) == "ERREUR"   # refusee (400)


def test_commande_anormale_signalee():
    for i in range(5):
        order(conversation_avec_message(), "N%d-%s" % (i, uuid.uuid4().hex[:4]), 50)
    SENT.clear()
    assert order(conversation_avec_message(), "BIG-" + uuid.uuid4().hex[:4], 900) is True
    assert any("inhabituelle" in m["subject"] for m in SENT)


# ── OpenAI en panne ──
def test_openai_en_panne_propose_de_laisser_ses_coordonnees(monkeypatch):
    def panne(messages, shop_mode):
        raise RuntimeError("OpenAI indisponible")
    monkeypatch.setattr(chatbot, "ask_assistant", panne)
    r = chat("vous livrez en Belgique ?", ip="10.0.5.1")
    assert r.status_code == 200
    assert "indisponible" in r.json()["reply"]
    assert any("OpenAI" in m["subject"] for m in SENT)          # Gianluca est prevenu
    conv = r.json()["conversation_id"]
    SENT.clear()
    r2 = chat("Marie 0612345678", conv=conv, ip="10.0.5.1")       # le visiteur laisse son numero
    assert r2.status_code == 200
    assert any(m["to"] == ["test@example.com"] for m in SENT)    # la boutique recoit la demande


# ── Dashboard : pages de conversations et recherche ──
def test_dashboard_conversations_par_pages_et_recherche():
    token = "page_" + uuid.uuid4().hex[:6]
    db = chatbot.SessionLocal()
    db.add(chatbot.Client(token=token, business_name="Pages", admin_password=chatbot.hash_password(PWD)))
    db.commit(); db.close()
    for i in range(7):
        chat("question numero %d" % i, token=token, ip="10.0.6.%d" % i)
    chat("mon numero 0611223344", token=token, ip="10.0.6.99")
    h = {"X-Admin-Password": PWD}
    p1 = api.get("/admin/conversations?client_token=%s&limit=5" % token, headers=h).json()
    p2 = api.get("/admin/conversations?client_token=%s&limit=5&offset=5" % token, headers=h).json()
    assert len(p1) == 5 and len(p2) == 3
    assert not {c["id"] for c in p1} & {c["id"] for c in p2}
    found = api.get("/admin/conversations?client_token=%s&q=0611223344" % token, headers=h).json()
    assert len(found) == 1


# ── Rapport mensuel : jamais envoye deux fois ──
def test_rapport_mensuel_envoye_une_seule_fois(monkeypatch):
    token = "rap_" + uuid.uuid4().hex[:6]
    db = chatbot.SessionLocal()
    db.add(chatbot.Client(token=token, business_name="Rapport", admin_password="x", client_email="r@example.com"))
    db.commit()
    monkeypatch.setattr(chatbot, "period_summary", lambda *a: {"conversations": 3, "after_hours": 1, "leads": 0,
        "visitor_messages": 5, "value": {"orders": 0, "revenue": 0, "currency": "EUR", "product_clicks": 0, "add_to_cart": 0}})
    c = db.query(chatbot.Client).filter(chatbot.Client.token == token).first()
    assert chatbot.send_monthly_report(c, 2026, 11, db) == "envoye"
    assert chatbot.send_monthly_report(c, 2026, 11, db) == "deja envoye"
    assert sum(1 for m in SENT if m["to"] == ["r@example.com"]) == 1
    db.close()
