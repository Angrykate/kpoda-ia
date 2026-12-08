"""Présentation du plan en langage naturel et réponses aux questions sur le plan.

Le modèle rédige, le code garde la main :
  - le texte du modèle est contrôlé (garde-fous : jamais « j'ai modifié… », jamais de certitude ;
    pas de JSON, longueur limitée) ;
  - si le modèle échoue ou produit un texte refusé, le code écrit lui-même un texte à partir du plan
    (`source` = "regles") : le résultat est toujours disponible, même hors connexion ;
  - une demande de modification n'est jamais confiée au modèle : le plan ne change que par
    l'humain (src/edition_plan.py) ;
  - le sujet reste le plan et l'organisation (réponse HORS_SUJET sinon).
"""
import json
import re

from .consigne import propre, remplir, texte_acceptable
from .controles_plan import _norm

LONGUEUR_PRESENTATION = 1200
LONGUEUR_REPONSE = 700
LONGUEUR_QUESTION = 300

HORS_SUJET = ("Je ne réponds qu'aux questions sur ton plan et sur la façon de t'organiser "
              "(ordre, durées, étapes, difficulté). Pose-moi une question sur ton plan.")
REFUS_MODIFICATION = ("Je ne modifie jamais le plan moi-même : c'est toi qui décides. "
                      "Tu peux le changer toi-même avant de le valider (retirer une tâche, la renommer, "
                      "changer sa durée).")
_MODIFIER = re.compile(r"\b(supprime|supprimer|retire|retirer|enleve|enlever|change|changer|modifie|modifier|"
                       r"remplace|remplacer|ajoute|ajouter|deplace|deplacer|raccourcis|raccourcir|"
                       r"rallonge|rallonger|annule|annuler|efface|effacer)\b")


def plan_en_texte(plan):
    """Version courte du plan, lisible par le modèle (sans identifiants inutiles)."""
    lignes = [f"Objectif : {plan.get('objectif', '')}"]
    for i, e in enumerate(plan.get("etapes", []), 1):
        lignes.append(f"Étape {i} : {e.get('titre', '')} (avancement : {e.get('indicateur_progression', '')})")
        for t in e.get("taches", []):
            lignes.append(f"  - {t.get('titre', '')} ({t.get('duree_minutes', '?')} min, priorité {t.get('priorite', '?')})")
    return "\n".join(lignes)


def _duree_totale(plan):
    return sum(int(t.get("duree_minutes", 0)) for e in plan.get("etapes", []) for t in e.get("taches", []))


def _heures(minutes):
    h, m = divmod(int(minutes), 60)
    return f"{h} h {m:02d}" if m else f"{h} h"


def presentation_par_code(plan):
    """Présentation écrite par le code, sans modèle (secours)."""
    etapes = plan.get("etapes", [])
    nb_taches = sum(len(e.get("taches", [])) for e in etapes)
    noms = [e.get("titre", "") for e in etapes]
    enum = ", puis ".join(f"« {n} »" for n in noms)
    return (f"Pour « {plan.get('objectif', '')} », voici une proposition en {len(etapes)} étapes et "
            f"{nb_taches} tâches, à faire dans cet ordre : {enum}. "
            f"Cela représente environ {_heures(_duree_totale(plan))} de travail au total. "
            "C'est une proposition : tu peux la modifier, l'accepter ou la refuser.")


def presenter_plan(plan, modele):
    """Retourne {"texte": ..., "source": "modele" | "regles"}."""
    consigne = remplir("presentation_plan", plan=propre(plan_en_texte(plan)))
    try:
        texte = modele(consigne)
    except Exception:
        texte = None
    if texte_acceptable(texte, LONGUEUR_PRESENTATION):
        return {"texte": texte.strip(), "source": "modele"}
    return {"texte": presentation_par_code(plan), "source": "regles"}


def reponse_par_code(plan, question):
    """Réponse de secours à partir du plan, pour les questions les plus courantes."""
    q = _norm(question)
    etapes = plan.get("etapes", [])
    taches = [t for e in etapes for t in e.get("taches", [])]
    if re.search(r"combien (de temps|d'heures|de minutes)|duree|dure|longtemps", q):
        return (f"Au total, le plan représente environ {_heures(_duree_totale(plan))} de travail, "
                f"réparti sur {len(taches)} tâches.")
    if re.search(r"combien (de|d').*(etapes?|taches?)", q):
        return f"Le plan compte {len(etapes)} étapes et {len(taches)} tâches."
    if re.search(r"par quoi|commenc|premiere|debut|d'abord", q) and taches:
        return f"Le plan commence par « {taches[0]['titre']} » ({taches[0]['duree_minutes']} min)."
    if re.search(r"pourquoi|dans cet ordre|ordre|depend|avant", q):
        liees = [t for t in taches if t.get("depend_de")]
        if liees:
            t = liees[0]
            noms = {x["id"]: x["titre"] for x in taches}
            avant = ", ".join(f"« {noms[d]} »" for d in t["depend_de"] if d in noms)
            return (f"L'ordre suit les dépendances : par exemple, « {t['titre']} » vient après {avant}, "
                    "parce qu'elle s'appuie sur ce qui précède.")
        return "Les tâches sont rangées de la préparation vers la réalisation, puis le bilan."
    if re.search(r"difficile|dur\b|prioritaire|important", q):
        hautes = [t["titre"] for t in taches if t.get("priorite") == "haute"][:3]
        if hautes:
            return "Les tâches marquées en priorité haute sont : " + " ; ".join(f"« {h} »" for h in hautes) + "."
    if re.search(r"etapes?", q):
        return "Les étapes sont : " + " ; ".join(f"{i}. {e['titre']}" for i, e in enumerate(etapes, 1)) + "."
    return ("Je n'ai pas de réponse précise à cette question sans modèle d'IA. Tu peux me demander la durée "
            "totale, le nombre de tâches, par quoi commencer ou pourquoi cet ordre.")


def repondre_question(plan, question, modele):
    """Retourne {"reponse": ..., "source": "modele" | "regles" | "refus"}.

    "refus" : demande de modification (jamais exécutée) ou hors sujet."""
    question = (question or "").strip()[:LONGUEUR_QUESTION]
    if not question:
        return {"reponse": "Pose une question sur ton plan.", "source": "regles"}
    if _MODIFIER.search(_norm(question)):
        return {"reponse": REFUS_MODIFICATION, "source": "refus"}
    consigne = remplir("questions_plan", plan=propre(plan_en_texte(plan)), question=propre(question))
    try:
        texte = modele(consigne)
    except Exception:
        texte = None
    if isinstance(texte, str) and texte.strip().rstrip(".") == "HORS_SUJET":
        return {"reponse": HORS_SUJET, "source": "refus"}
    if texte_acceptable(texte, LONGUEUR_REPONSE):
        return {"reponse": texte.strip(), "source": "modele"}
    return {"reponse": reponse_par_code(plan, question), "source": "regles"}
