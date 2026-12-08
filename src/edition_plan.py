"""Modification d'un plan par l'humain avant validation (cahier des charges, §5.2).

L'IA propose, l'élève (ou le parent) peut retirer une tâche, la renommer ou changer sa durée.
Ces fonctions ne modifient jamais le plan reçu : elles renvoient une copie, revalidée par le schéma.
Retirer une tâche nettoie les dépendances qui la citaient et supprime les étapes devenues vides.
"""
import copy

from .validation import valider

DUREE_MIN, DUREE_MAX = 5, 480


class ErreurEdition(ValueError):
    pass


def _trouver(plan, tache_id):
    for e in plan["etapes"]:
        for t in e["taches"]:
            if t["id"] == tache_id:
                return t
    raise ErreurEdition(f"tâche introuvable : {tache_id}")


def _verifier(plan):
    erreurs = valider(plan)
    if erreurs:
        raise ErreurEdition("plan invalide après modification : " + "; ".join(erreurs[:3]))
    return plan


def retirer_tache(plan, tache_id):
    neuf = copy.deepcopy(plan)
    _trouver(neuf, tache_id)
    for e in neuf["etapes"]:
        e["taches"] = [t for t in e["taches"] if t["id"] != tache_id]
        for t in e["taches"]:
            if "depend_de" in t:
                t["depend_de"] = [d for d in t["depend_de"] if d != tache_id]
    neuf["etapes"] = [e for e in neuf["etapes"] if e["taches"]]
    if not neuf["etapes"]:
        raise ErreurEdition("un plan doit garder au moins une tâche")
    return _verifier(neuf)


def renommer_tache(plan, tache_id, titre):
    titre = (titre or "").strip()
    if not titre or len(titre) > 200:
        raise ErreurEdition("le titre doit contenir entre 1 et 200 caractères")
    neuf = copy.deepcopy(plan)
    _trouver(neuf, tache_id)["titre"] = titre
    return _verifier(neuf)


def changer_duree(plan, tache_id, minutes):
    try:
        minutes = int(minutes)
    except (TypeError, ValueError):
        raise ErreurEdition("la durée doit être un nombre de minutes") from None
    if not DUREE_MIN <= minutes <= DUREE_MAX:
        raise ErreurEdition(f"la durée doit être comprise entre {DUREE_MIN} et {DUREE_MAX} minutes")
    neuf = copy.deepcopy(plan)
    _trouver(neuf, tache_id)["duree_minutes"] = minutes
    return _verifier(neuf)
