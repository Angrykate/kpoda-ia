import pytest

from src.edition_plan import ErreurEdition, changer_duree, renommer_tache, retirer_tache
from src.modele_demo import PLANS
from src.validation import valider

PLAN = PLANS["Préparer l'examen de statistiques"]


def ids(p):
    return [t["id"] for e in p["etapes"] for t in e["taches"]]


def test_retirer_nettoie_les_dependances_et_ne_touche_pas_l_original():
    avant = ids(PLAN)
    p = retirer_tache(PLAN, "T2")
    assert "T2" not in ids(p) and ids(PLAN) == avant and valider(p) == []
    assert all("T2" not in t.get("depend_de", []) for e in p["etapes"] for t in e["taches"])


def test_retirer_toutes_les_taches_d_une_etape_supprime_l_etape():
    p = PLAN
    for t in ("T1", "T2", "T3"):
        p = retirer_tache(p, t)
    assert len(p["etapes"]) == len(PLAN["etapes"]) - 1 and valider(p) == []


def test_dernier_retrait_refuse():
    p = PLAN
    for t in ids(PLAN)[:-1]:
        p = retirer_tache(p, t)
    with pytest.raises(ErreurEdition):
        retirer_tache(p, ids(p)[0])


def test_renommer_et_changer_duree():
    p = changer_duree(renommer_tache(PLAN, "T1", "  Tout rassembler "), "T1", "25")
    t = p["etapes"][0]["taches"][0]
    assert t["titre"] == "Tout rassembler" and t["duree_minutes"] == 25
    assert PLAN["etapes"][0]["taches"][0]["duree_minutes"] == 20


@pytest.mark.parametrize("appel", [lambda: retirer_tache(PLAN, "T99"), lambda: renommer_tache(PLAN, "T1", " "),
                                   lambda: changer_duree(PLAN, "T1", 2), lambda: changer_duree(PLAN, "T1", "abc"),
                                   lambda: changer_duree(PLAN, "T1", 9999)])
def test_modifications_invalides(appel):
    with pytest.raises(ErreurEdition):
        appel()
