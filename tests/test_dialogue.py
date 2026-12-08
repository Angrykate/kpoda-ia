import pytest

from src.dialogue import MAX_QUESTIONS, question_suivante
from src.modeles import ErreurModele


def modele_fixe(*reponses):
    liste, vus = list(reponses), []

    def m(prompt):
        vus.append(prompt)
        r = liste.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    m.vus = vus
    return m


def test_question_du_modele_acceptee():
    m = modele_fixe("Quelle est la date de ton examen ?")
    r = question_suivante("Préparer l'examen de statistiques", [], m)
    assert r == {"question": "Quelle est la date de ton examen ?", "termine": False, "source": "modele"}


def test_historique_et_objectif_envoyes_au_modele():
    m = modele_fixe("Combien d'heures peux-tu y consacrer ?")
    hist = [{"question": "Quelle est la date ?", "reponse": "Le 15 janvier"}]
    question_suivante("Préparer l'examen", hist, m)
    assert "Le 15 janvier" in m.vus[0] and "Préparer l'examen" in m.vus[0] and "Quelle est la date ?" in m.vus[0]


def test_termine_par_le_modele():
    assert question_suivante("Préparer l'examen", [], modele_fixe("TERMINE")) == \
        {"question": None, "termine": True, "source": "modele"}


def test_plafond_sans_appeler_le_modele():
    hist = [{"question": f"Q{i} ?", "reponse": "x"} for i in range(MAX_QUESTIONS)]
    m = modele_fixe()  # lèverait IndexError s'il était appelé
    r = question_suivante("Préparer l'examen", hist, m)
    assert r["termine"] and r["source"] == "plafond" and m.vus == []


@pytest.mark.parametrize("reponse", ["Voici un plan complet", "", "Q" * 250 + " ?",
                                     "J'ai modifié ton planning, tu as une date ?", '{"a": 1}'])
def test_reponse_inutilisable_secours_par_regles(reponse):
    r = question_suivante("Apprendre le piano", [], modele_fixe(reponse))
    assert r["source"] == "regles" and r["question"].endswith("?")


def test_question_deja_posee_refusee():
    hist = [{"question": "Pour quand veux-tu y arriver ?", "reponse": "juin"}]
    r = question_suivante("Apprendre le piano", hist, modele_fixe("Pour quand veux-tu y arriver ?"))
    assert r["source"] == "regles" and r["question"] != "Pour quand veux-tu y arriver ?"


def test_modele_hors_ligne_secours():
    r = question_suivante("Apprendre le piano", [], modele_fixe(ErreurModele("pas de réseau")))
    assert r["source"] == "regles" and not r["termine"]


def test_dialogue_complet_hors_ligne_se_termine():
    hist = []
    for _ in range(10):
        r = question_suivante("Apprendre le piano", hist, modele_fixe(ErreurModele("x")))
        if r["termine"]:
            break
        hist.append({"question": r["question"], "reponse": "d'ici 3 mois, 30 minutes par jour"})
    assert r["termine"] and len(hist) <= MAX_QUESTIONS


def test_donnees_identifiantes_masquees():
    m = modele_fixe("TERMINE")
    question_suivante("Préparer l'examen", [{"question": "Ton contact ?", "reponse": "jean@exemple.com"}], m)
    assert "jean@exemple.com" not in m.vus[0]
