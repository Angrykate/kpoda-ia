from fastapi.testclient import TestClient

from src.service import app

client = TestClient(app)
TACHES = [{"id": "T1", "titre": "Exercices", "priorite": "haute", "statut": "a_faire", "echeance": "2026-11-10"}]
DISPO = [{"debut": "2026-11-17T17:00", "fin": "2026-11-17T20:00"}]


def test_replanifier():
    s = [{"id": "S1", "tache_id": "T1", "debut": "2026-11-16T17:00", "fin": "2026-11-16T18:30", "statut": "manquee"}]
    r = client.post("/replanifier", json={"taches": TACHES, "sessions": s, "disponibilites": DISPO,
                                          "maintenant": "2026-11-17T09:00"})
    assert r.status_code == 200
    assert r.json()["replanification"]["statut"] == "en_attente_de_validation"


def test_replanifier_rien_a_faire():
    s = [{"id": "S1", "tache_id": "T1", "debut": "2026-11-16T17:00", "fin": "2026-11-16T18:30", "statut": "terminee"}]
    r = client.post("/replanifier", json={"taches": TACHES, "sessions": s, "disponibilites": DISPO,
                                          "maintenant": "2026-11-17T09:00"})
    assert r.status_code == 200 and r.json()["replanification"] is None


def test_replanifier_donnees_invalides():
    r = client.post("/replanifier", json={"taches": TACHES, "sessions": [{"id": "S1"}], "disponibilites": DISPO,
                                          "maintenant": "bientôt"})
    assert r.status_code == 422


def test_indicateurs():
    r = client.post("/indicateurs", json={"taches": TACHES, "sessions": [], "reports": [],
                                          "debut": "2026-11-09", "nb_semaines": 2})
    assert r.status_code == 200
    semaines = r.json()["par_semaine"]
    assert len(semaines) == 2 and semaines[0]["taches_terminees_pct"] == 0.0
    assert semaines[0]["sessions_menees_a_terme_pct"] is None


def test_autonomie_donnees_insuffisantes():
    r = client.post("/autonomie", json={"debut": "2026-11-09", "nb_semaines": 2})
    assert r.status_code == 422 and "au moins 3" in r.json()["detail"]


def test_autonomie():
    taches = [{"id": f"T{i}", "echeance": f"2026-11-{10 + 7 * (i // 2)}", "statut": "terminee"} for i in range(6)]
    sessions = [{"debut": f"2026-11-{10 + 7 * k}T17:00", "statut": "terminee"} for k in range(3)]
    r = client.post("/autonomie", json={"taches": taches, "sessions": sessions, "reports": [],
                                        "debut": "2026-11-09", "nb_semaines": 3})
    assert r.status_code == 200 and r.json()["recommandation"] == "assouplir"
