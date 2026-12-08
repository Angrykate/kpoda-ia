import json

import pytest

import demo
from src.controles_plan import controler_plan
from src.decomposition import decomposer
from src.garde_fous import controler_sortie
from src.modele_demo import modele_demo, plan_general
from src.validation import valider


@pytest.mark.parametrize("objectif", demo.PROPOSITIONS)
def test_chaque_objectif_propose_a_un_plan_complet_et_propre(objectif):
    avert = []
    plan = decomposer(objectif, modele_demo(), avertissements=avert)
    assert plan["objectif"] == objectif
    assert valider(plan) == [] and controler_sortie(plan) == []
    assert controler_plan(plan, objectif) == {"erreurs": [], "avertissements": []}
    assert avert == []


@pytest.mark.parametrize("objectif", ["Réussir mon permis de conduire", "Étudier", "Faire du sport tous les jours",
                                      "Apprendre le piano en trois mois"])
def test_plan_general_valide_pour_objectif_libre(objectif):
    plan = decomposer(objectif, modele_demo())
    assert plan["objectif"] == objectif[:80]
    assert "Plan général" in plan["hypotheses"][0]


def test_dependances_et_indicateurs_coherents():
    for objectif in demo.PROPOSITIONS:
        plan = json.loads(modele_demo()(f"Objectif de l'utilisateur :\n{objectif}"))
        ids = [t["id"] for e in plan["etapes"] for t in e["taches"]]
        assert len(ids) == len(set(ids))
        for e in plan["etapes"]:
            assert e["indicateur_progression"].endswith(f"sur {len(e['taches'])}")
            for t in e["taches"]:
                assert all(d in ids and ids.index(d) < ids.index(t["id"]) for d in t["depend_de"])


def test_les_precisions_ne_changent_pas_le_choix_du_plan():
    plan = decomposer("Trouver un stage de deux mois", modele_demo(), precisions=["Pour quand ? en juin"])
    assert plan["objectif"] == "Trouver un stage de deux mois"


def test_precisions_ne_declenchent_pas_le_controle_habitude():
    # « chaque jour » dans une question de clarification ne doit pas faire croire à une habitude
    vus = []

    def modele(prompt):
        vus.append(prompt)
        return modele_demo()(prompt)

    avert = []
    decomposer("Préparer l'examen de statistiques", modele, avertissements=avert,
               precisions=["Combien de temps peux-tu y consacrer chaque jour ? 2 heures"])
    assert "Précisions données par l'élève" in vus[0] and "2 heures" in vus[0]
    assert avert == []


def test_donnees_identifiantes_masquees_dans_les_precisions():
    vus = []

    def modele(prompt):
        vus.append(prompt)
        return modele_demo()(prompt)

    decomposer("Préparer un exposé", modele, precisions=["Mon e-mail est jean@exemple.com"])
    assert "jean@exemple.com" not in vus[0]


def test_modele_demo_ne_repond_qu_a_la_decomposition():
    import pytest
    from src.modeles import ErreurModele
    with pytest.raises(ErreurModele):
        modele_demo()("Pose une question sur le plan")
