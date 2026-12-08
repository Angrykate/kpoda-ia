import json

import pytest

from src.controles_plan import controler_plan
from src.decomposition import ErreurDecomposition, decomposer


def tache(i, titre=None):
    return {"id": f"T{i}", "titre": titre or f"Tâche différente {i}", "duree_minutes": 30,
            "priorite": "haute", "echeance": None, "statut": "a_faire"}


def plan(titres=("Lire le cours", "Faire des exercices", "Rédiger une fiche", "Passer un test blanc"),
         indicateur="Tâches faites sur 2", objectif="Préparer l'examen"):
    t = [tache(i + 1, x) for i, x in enumerate(titres)]
    return {"objectif": objectif, "statut_proposition": "propose", "echeance": None, "hypotheses": ["30 min par jour"],
            "etapes": [{"id": "E1", "titre": "Un", "indicateur_progression": indicateur, "taches": t[:2]},
                       {"id": "E2", "titre": "Deux", "indicateur_progression": indicateur, "taches": t[2:]}]}


def test_plan_correct_sans_erreur():
    r = controler_plan(plan(), "Préparer l'examen")
    assert r == {"erreurs": [], "avertissements": []}


@pytest.mark.parametrize("ind", ["Séances faites sur X", "Chapitres relus sur N", "à compléter",
                                 "Étapes [à définir]", "Progression ..."])
def test_indicateur_incomplet_refuse(ind):
    assert controler_plan(plan(indicateur=ind))["erreurs"]


def test_plan_trop_pauvre():
    p = plan()
    p["etapes"] = p["etapes"][:1]
    assert any("trop pauvre" in e for e in controler_plan(p)["erreurs"])


def test_titres_en_double():
    r = controler_plan(plan(titres=("Lire le cours", "Faire des exercices", "lire le cours", "Passer un test")))
    assert any("double" in e for e in r["erreurs"])


def test_achat_non_demande_avertit_mais_ne_refuse_pas():
    p = plan(titres=("Acheter un tapis de course", "Marcher 20 minutes", "Noter ses séances", "Faire le bilan"))
    r = controler_plan(p, "Faire plus de sport")
    assert r["erreurs"] == [] and any("achat" in a for a in r["avertissements"])


def test_achat_demande_pas_d_avertissement():
    p = plan(titres=("Acheter un cahier", "Lire", "Écrire", "Relire"))
    assert not any("achat" in a for a in controler_plan(p, "Acheter un cahier et organiser mes notes")["avertissements"])


def test_plan_repetitif():
    p = plan(titres=("Réviser le chapitre 1", "Réviser le chapitre 2", "Réviser le chapitre 3", "Faire un test"))
    assert any("répétitif" in a for a in controler_plan(p, "Préparer l'examen")["avertissements"])


def test_habitude_sans_recurrence():
    p = plan(titres=("Choisir un sport", "Prévoir des vêtements", "Faire un essai", "Dresser le bilan"))
    r = controler_plan(p, "Reprendre une activité physique régulière")
    assert any("habitude" in a for a in r["avertissements"])


def test_habitude_avec_recurrence_ok():
    p = plan(titres=("Séance 1 de la semaine 1", "Séance 2 de la semaine 1", "Séance de la semaine 2", "Bilan"))
    r = controler_plan(p, "Reprendre une activité physique régulière")
    assert not any("habitude" in a for a in r["avertissements"])


def test_decomposer_refuse_x_puis_accepte():
    reponses = iter([json.dumps(plan(indicateur="Séances sur X")), json.dumps(plan())])
    vus = []

    def modele(prompt):
        vus.append(prompt)
        return next(reponses)

    assert decomposer("Préparer l'examen", modele)["etapes"]
    assert "incomplet" in vus[1]            # l'erreur est renvoyée au modèle


def test_decomposer_echoue_si_plan_toujours_pauvre():
    p = plan()
    p["etapes"] = p["etapes"][:1]
    with pytest.raises(ErreurDecomposition):
        decomposer("Préparer l'examen", lambda _: json.dumps(p), max_tentatives=2)


def test_decomposer_renvoie_les_avertissements():
    p = plan(titres=("Réviser le chapitre 1", "Réviser le chapitre 2", "Réviser le chapitre 3", "Faire un test"))
    avert = []
    decomposer("Préparer l'examen", lambda _: json.dumps(p), avertissements=avert)
    assert any("répétitif" in a for a in avert)


def test_choix_de_la_version_du_prompt():
    vus = []

    def modele(prompt):
        vus.append(prompt)
        return json.dumps(plan())

    decomposer("Préparer l'examen", modele, prompt="decomposition_v2")
    decomposer("Préparer l'examen", modele, prompt="decomposition_v1.txt")
    assert "Règles de qualité" in vus[0] and "Règles de qualité" not in vus[1]
    assert "Préparer l'examen" in vus[0] and "{objectif}" not in vus[0]


def test_habitude_repetition_dans_le_titre_des_etapes():
    p = plan(titres=("Marcher d'un bon pas", "Faire des étirements", "Alterner marche et course", "Monter des escaliers"))
    p["etapes"][0]["titre"] = "Semaine 1 : Remise en route"
    p["etapes"][1]["titre"] = "Semaine 2 : Renforcement progressif"
    r = controler_plan(p, "Reprendre une activité physique régulière")
    assert not any("habitude" in a for a in r["avertissements"])


def test_indicateur_sur_sans_nombre_refuse():
    r = controler_plan(plan(indicateur="Tâches terminées sur le total"))
    assert any("sans nombre" in e for e in r["erreurs"])


def test_indicateur_sur_nombre_different_avertit():
    r = controler_plan(plan(indicateur="Tâches faites sur 5"))
    assert r["erreurs"] == [] and any("sur 5" in a for a in r["avertissements"])
