import pytest
from fastapi.testclient import TestClient

from src.garde_fous import controler_sortie
from src.rapports import construire_rapport
from src.service import app
from src.validation import valider

client = TestClient(app)


def t(i, ech, statut):
    return {"id": f"T{i}", "echeance": ech, "statut": statut}


def s(i, debut, statut):
    return {"id": f"S{i}", "debut": debut, "statut": statut}


# semaine précédente (2-8 nov) : 1/2 ; semaine du 9 au 15 nov : 3/4, deux reports le mercredi
TACHES = [t(1, "2026-11-03", "terminee"), t(2, "2026-11-04", "a_faire"),
          t(3, "2026-11-09", "terminee"), t(4, "2026-11-10", "terminee"),
          t(5, "2026-11-11", "terminee"), t(6, "2026-11-12", "a_faire")]
SESSIONS = [s(1, "2026-11-10T17:00", "terminee"), s(2, "2026-11-11T17:00", "manquee"),
            s(3, "2026-11-12T17:00", "terminee"), s(4, "2026-11-13T17:00", "terminee"),
            s(5, "2026-11-04T17:00", "manquee")]
REPORTS = [{"id": "R1", "ancienne_date": "2026-11-11"}, {"id": "R2", "ancienne_date": "2026-11-11"}]


def test_rapport_hebdomadaire_conforme_au_schema():
    r = construire_rapport("hebdomadaire", TACHES, SESSIONS, REPORTS, "2026-11-09")
    assert valider(r, "rapport") == []
    assert r["periode"] == {"debut": "2026-11-09", "fin": "2026-11-15"}
    assert r["indicateurs"]["taches_terminees_pct"] == 75.0
    assert r["indicateurs"]["sessions_menees_a_terme_pct"] == 75.0
    assert r["indicateurs"]["reports_nombre"] == 2
    assert any("en hausse" in x and "semaine précédente" in x for x in r["tendances"])
    assert any("2 reports, dont 2 le mercredi" in x for x in r["difficultes"])
    assert any("1 session manquée" in x for x in r["difficultes"])
    assert "75 % des tâches terminées" in r["resume"]
    assert controler_sortie(r) == []


def test_rapport_quotidien():
    r = construire_rapport("quotidien", TACHES, SESSIONS, REPORTS, "2026-11-10")
    assert r["periode"] == {"debut": "2026-11-10", "fin": "2026-11-10"}
    assert r["indicateurs"]["taches_terminees_pct"] == 100.0
    assert r["tendances"] == [] and valider(r, "rapport") == []


def test_rapport_parental_sur_plusieurs_semaines():
    r = construire_rapport("parental", TACHES, SESSIONS, REPORTS, "2026-11-02", nb_semaines=2)
    assert r["periode"] == {"debut": "2026-11-02", "fin": "2026-11-15"}
    assert "2 semaines" in r["resume"] and valider(r, "rapport") == []
    assert any("hausse" in x for x in r["tendances"])


def test_periode_vide_pas_de_zero_inventé():
    r = construire_rapport("hebdomadaire", [], [], [], "2026-11-09")
    assert r["indicateurs"]["taches_terminees_pct"] is None
    assert r["indicateurs"]["sessions_menees_a_terme_pct"] is None
    assert r["indicateurs"]["reports_nombre"] == 0
    assert r["tendances"] == [] and r["difficultes"] == []
    assert "aucune tâche ni session" in r["resume"] and valider(r, "rapport") == []


def test_faible_taux_signale():
    r = construire_rapport("quotidien", [t(1, "2026-11-10", "a_faire")], [], [], "2026-11-10")
    assert any("Moins de la moitié" in x for x in r["difficultes"])
    assert "résultats à soutenir" in r["resume"]


def test_type_inconnu():
    with pytest.raises(ValueError):
        construire_rapport("mensuel", [], [], [], "2026-11-09")


def test_donnees_synthetiques_tous_types():
    import csv
    from pathlib import Path
    d = Path(__file__).resolve().parent.parent / "data" / "synthetique"
    lire = lambda n: list(csv.DictReader((d / n).open(encoding="utf-8")))
    taches, sessions, reports = lire("taches.csv"), lire("sessions.csv"), lire("reports.csv")
    for type_ in ("quotidien", "hebdomadaire", "parental"):
        r = construire_rapport(type_, taches, sessions, reports, "2026-09-07", nb_semaines=4)
        assert valider(r, "rapport") == [] and controler_sortie(r) == []


def test_service_rapport():
    rep = client.post("/rapport", json={"type": "hebdomadaire", "taches": TACHES, "sessions": SESSIONS,
                                        "reports": REPORTS, "debut": "2026-11-09"})
    assert rep.status_code == 200 and rep.json()["type"] == "hebdomadaire"


def test_service_rapport_erreurs():
    assert client.post("/rapport", json={"type": "mensuel", "debut": "2026-11-09"}).status_code == 422
    assert client.post("/rapport", json={"type": "quotidien", "debut": "bientôt"}).status_code == 422
