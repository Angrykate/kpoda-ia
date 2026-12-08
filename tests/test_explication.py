import pytest
from fastapi.testclient import TestClient

from src.explication import HORS_SUJET, presenter_plan, repondre_question
from src.modele_demo import PLANS
from src.service import app

PLAN = PLANS["Préparer l'examen de statistiques"]


def hors_ligne(prompt):
    raise ConnectionError("pas de réseau")


def test_presentation_du_modele_acceptee():
    r = presenter_plan(PLAN, lambda p: "Ton plan commence par préparer le terrain. C'est une proposition.")
    assert r["source"] == "modele"


@pytest.mark.parametrize("texte", ["J'ai modifié ton planning pour toi.", "Tu réussiras à coup sûr.",
                                   '{"plan": 1}', "", "x" * 2000])
def test_presentation_refusee_remplacee_par_le_code(texte):
    r = presenter_plan(PLAN, lambda p: texte)
    assert r["source"] == "regles" and "3 étapes" in r["texte"] and "proposition" in r["texte"]


def test_presentation_hors_ligne():
    assert presenter_plan(PLAN, hors_ligne)["source"] == "regles"


def test_reponse_du_modele_acceptee():
    r = repondre_question(PLAN, "Pourquoi commencer par rassembler les cours ?", lambda p: "Parce que tout le reste en dépend.")
    assert r == {"reponse": "Parce que tout le reste en dépend.", "source": "modele"}


def test_hors_sujet():
    r = repondre_question(PLAN, "Qui a gagné le match hier ?", lambda p: "HORS_SUJET")
    assert r == {"reponse": HORS_SUJET, "source": "refus"}


def test_demande_de_modification_jamais_envoyee_au_modele():
    appels = []
    r = repondre_question(PLAN, "Supprime la tâche 3 s'il te plaît", lambda p: appels.append(p) or "Fait.")
    assert r["source"] == "refus" and appels == [] and "moi-même" in r["reponse"]


def test_reponse_avec_action_pretendue_refusee():
    r = repondre_question(PLAN, "Combien de temps ça dure ?", lambda p: "J'ai raccourci le plan.")
    assert r["source"] == "regles" and "10 h 35" in r["reponse"]


@pytest.mark.parametrize("q,attendu", [("Combien d'étapes y a-t-il ?", "3 étapes"),
                                       ("Par quoi je commence ?", "Rassembler"),
                                       ("Pourquoi cet ordre ?", "dépendances")])
def test_reponses_de_secours(q, attendu):
    assert attendu in repondre_question(PLAN, q, hors_ligne)["reponse"]


def test_question_vide():
    assert repondre_question(PLAN, "  ", hors_ligne)["source"] == "regles"


def test_donnees_masquees_dans_la_question():
    vus = []
    repondre_question(PLAN, "Mon mail jean@exemple.com, pourquoi cet ordre ?", lambda p: vus.append(p) or "Ok")
    assert "jean@exemple.com" not in vus[0]


client = TestClient(app)


def test_route_dialogue():
    r = client.post("/dialogue", json={"objectif": "Apprendre le piano", "historique": []})
    assert r.status_code == 200 and {"question", "termine", "source"} <= set(r.json())


def test_route_dialogue_plafond():
    h = [{"question": f"Q{i} ?", "reponse": "x"} for i in range(2)]
    r = client.post("/dialogue", json={"objectif": "Apprendre le piano", "historique": h, "maximum": 2})
    assert r.json()["termine"] is True


def test_route_presenter_et_question():
    r = client.post("/presenter-plan", json={"plan": PLAN})
    assert r.status_code == 200 and r.json()["source"] in ("modele", "regles")
    r = client.post("/question-plan", json={"plan": PLAN, "question": "Combien de temps ça dure ?"})
    assert r.status_code == 200 and r.json()["reponse"]


def test_route_plan_invalide():
    assert client.post("/presenter-plan", json={"plan": {"x": 1}}).status_code == 422
