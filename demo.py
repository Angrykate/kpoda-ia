"""Démonstration interactive du module IA, dans le terminal.

    python demo.py

Parcours : choisir un modèle -> choisir ou écrire un objectif -> plan proposé -> validation
-> planning -> session manquée et replanification -> rapport et recommandation d'autonomie.

Ce n'est pas l'application finale : seulement le module IA. Données synthétiques uniquement.
Pour Gemini, la clé doit être dans le fichier .env (GEMINI_API_KEY=...).
"""
import csv
import os
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from src.autonomie import DonneesInsuffisantes, recommander_autonomie
from src.clarification import questions_clarification
from src.decomposition import ErreurDecomposition, decomposer
from src.indicateurs import indicateurs_par_semaine
from src.modeles import ErreurModele, modele_factice, modele_gemini, modele_ollama
from src.planification import planifier
from src.rapports import construire_rapport
from src.replanification import replanifier

DONNEES = Path(__file__).resolve().parent / "data" / "synthetique"
JOURS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]

MODELES = [("Modèle simulé (instantané, toujours le même plan)", "simule"),
           ("Gemini (en ligne, demande la clé dans .env)", "gemini"),
           ("Llama 3.2 (local, Ollama, lent)", "llama3.2"),
           ("Qwen 2.5 3B (local, Ollama, lent)", "qwen2.5:3b")]

PROPOSITIONS = ["Préparer l'examen de statistiques",
                "Trouver un stage de deux mois",
                "Reprendre une activité physique régulière",
                "Apprendre les bases de Python",
                "Mieux dormir en semaine",
                "Organiser l'anniversaire surprise d'un ami"]

PROFILS = [("Élève régulier", "regulier_01"), ("Élève irrégulier", "irregulier_01"),
           ("Élève en surcharge", "surcharge_01")]


def creer_modele(code):
    """Retourne la fonction texte -> texte du modèle choisi (peut lever ErreurModele)."""
    if code == "simule":
        return modele_factice()
    if code == "gemini":
        return modele_gemini(os.environ.get("GEMINI_MODELE", "gemini-2.5-flash"))
    return modele_ollama(code)


def quand(iso):
    d = datetime.fromisoformat(iso)
    return f"{JOURS[d.weekday()]} {d:%d/%m %H:%M}"


def demander(lire, ecrire, question, valides):
    """Pose la question jusqu'à une réponse valide (liste de textes)."""
    while True:
        reponse = lire(question).strip().lower()
        if reponse in valides:
            return reponse
        ecrire(f"  Réponse attendue : {' / '.join(valides)}")


def oui(lire, ecrire, question):
    return demander(lire, ecrire, f"{question} (o/n) ", ["o", "n"]) == "o"


def titre(ecrire, texte):
    ecrire(f"\n=== {texte} ===")


def choisir_modele(lire, ecrire, fabrique):
    while True:
        titre(ecrire, "1. Choix du modèle")
        for i, (nom, _) in enumerate(MODELES, 1):
            ecrire(f"  {i}. {nom}")
        n = int(demander(lire, ecrire, "Votre choix : ", [str(i) for i in range(1, len(MODELES) + 1)]))
        nom, code = MODELES[n - 1]
        try:
            return nom, fabrique(code)
        except ErreurModele as e:
            ecrire(f"  Modèle indisponible : {e}")


def choisir_objectif(lire, ecrire):
    titre(ecrire, "2. Objectif")
    for i, o in enumerate(PROPOSITIONS, 1):
        ecrire(f"  {i}. {o}")
    libre = len(PROPOSITIONS) + 1
    ecrire(f"  {libre}. Écrire mon propre objectif")
    n = int(demander(lire, ecrire, "Votre choix : ", [str(i) for i in range(1, libre + 1)]))
    if n < libre:
        return PROPOSITIONS[n - 1]
    while True:
        objectif = lire("Votre objectif : ").strip()
        if len(objectif) >= 3:
            return objectif
        ecrire("  L'objectif doit contenir au moins 3 caractères.")


def afficher_plan(plan, ecrire):
    ecrire(f"\nPlan proposé : {plan['objectif']}")
    for h in plan.get("hypotheses", []):
        ecrire(f"  Hypothèse : {h}")
    for e in plan["etapes"]:
        ecrire(f"\n  {e['id']} - {e['titre']}   [{e['indicateur_progression']}]")
        for t in e["taches"]:
            dep = f"  (après {', '.join(t['depend_de'])})" if t.get("depend_de") else ""
            ecrire(f"     {t['id']}  {t['titre']} - {t['duree_minutes']} min, priorité {t['priorite']}{dep}")


def decomposition(lire, ecrire, objectif, modele):
    titre(ecrire, "3. Plan proposé par le modèle")
    for q in questions_clarification(objectif):
        ecrire(f"  Question de clarification possible : {q}")
    appels = {"n": 0}

    def compte(prompt):
        appels["n"] += 1
        ecrire(f"  ... appel au modèle n° {appels['n']}")
        return modele(prompt)

    avertissements = []
    debut = time.time()
    try:
        plan = decomposer(objectif, compte, avertissements=avertissements)
    except (ErreurDecomposition, ErreurModele) as e:
        ecrire(f"\n  Pas de plan : {e}")
        return None
    except Exception as e:                      # connexion, délai dépassé...
        ecrire(f"\n  Erreur pendant l'appel au modèle : {e}")
        return None
    ecrire(f"  Plan reçu en {time.time() - debut:.0f} s, {appels['n']} tentative(s).")
    afficher_plan(plan, ecrire)
    for a in avertissements:
        ecrire(f"  ! Avertissement : {a}")
    return plan


def creneaux(aujourdhui, jours=10):
    """Créneaux fictifs : chaque jour de 17 h à 20 h, à partir de demain."""
    return [{"debut": f"{aujourdhui + timedelta(days=i):%Y-%m-%d}T17:00",
             "fin": f"{aujourdhui + timedelta(days=i):%Y-%m-%d}T20:00"} for i in range(1, jours + 1)]


def planning(lire, ecrire, plan, aujourdhui):
    titre(ecrire, "4. Planning proposé")
    taches = [t for e in plan["etapes"] for t in e["taches"]]
    noms = {t["id"]: t["titre"] for t in taches}
    dispos = creneaux(aujourdhui)
    res = planifier(taches, dispos)
    ecrire("  Créneaux libres supposés : tous les jours de 17 h à 20 h (exemple).")
    for s in res["sessions"][:8]:
        ecrire(f"  {quand(s['debut'])} -> {s['fin'][11:]}  {noms[s['tache_id']]}")
    if len(res["sessions"]) > 8:
        ecrire(f"  ... et {len(res['sessions']) - 8} autre(s) session(s)")
    for a in res.get("avertissements", []):
        ecrire(f"  ! {a}")
    ecrire("  Statut : en attente de validation. Rien n'est appliqué sans accord humain.")
    return taches, [dict(s, statut="planifiee") for s in res["sessions"]], dispos


def session_manquee(lire, ecrire, taches, sessions, dispos):
    titre(ecrire, "5. Session manquée et replanification")
    premiere = sessions[0]
    nom = next(t["titre"] for t in taches if t["id"] == premiere["tache_id"])
    ecrire(f"  Simulation : la session « {nom} » du {quand(premiere['debut'])} n'a pas eu lieu.")
    sessions = [dict(premiere, statut="manquee")] + sessions[1:]
    maintenant = f"{premiere['debut'][:10]}T21:00"
    res = replanifier(taches, sessions, dispos, maintenant)
    ecrire(f"  {res['message']}")
    if res["replanification"]:
        for p in res["replanification"]["propositions"]:
            ecrire(f"  Proposition : {quand(p['ancien_creneau']['debut'])} -> {quand(p['nouveau_creneau']['debut'])}")
            ecrire(f"    ({p['raison']})")
        ecrire("  Statut : en attente de validation.")


def lire_csv(nom, utilisateur):
    with (DONNEES / nom).open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["utilisateur_id"] == utilisateur]


def suivi(lire, ecrire):
    titre(ecrire, "6. Suivi : rapport et recommandation d'autonomie (données synthétiques)")
    for i, (nom, _) in enumerate(PROFILS, 1):
        ecrire(f"  {i}. {nom}")
    n = int(demander(lire, ecrire, "Profil : ", [str(i) for i in range(1, len(PROFILS) + 1)]))
    utilisateur = PROFILS[n - 1][1]
    taches, sessions, reports = (lire_csv(f, utilisateur) for f in ("taches.csv", "sessions.csv", "reports.csv"))
    debut = min(t["echeance"] for t in taches)
    debut = (date.fromisoformat(debut) - timedelta(days=date.fromisoformat(debut).weekday())).isoformat()
    nb = max(int(t["semaine"]) for t in taches)
    r = construire_rapport("parental", taches, sessions, reports, debut, nb)
    ecrire(f"\n  Rapport parental : {r['resume']}")
    for ligne in r["tendances"]:
        ecrire(f"    Tendance : {ligne}")
    for ligne in r["difficultes"]:
        ecrire(f"    Difficulté : {ligne}")
    try:
        reco = recommander_autonomie(indicateurs_par_semaine(taches, sessions, reports, debut, nb))
    except DonneesInsuffisantes as e:
        ecrire(f"\n  Recommandation impossible : {e}")
        return
    ecrire(f"\n  Recommandation d'autonomie : {reco['recommandation']} (proposition au parent, jamais appliquée seule)")
    for raison in reco["raisons"]:
        ecrire(f"    - {raison}")
    for h in reco["hypotheses"]:
        ecrire(f"    Hypothèse : {h}")


def main(lire=input, ecrire=print, fabrique=creer_modele, aujourdhui=None):
    aujourdhui = aujourdhui or date.today()
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    ecrire("KPODA AI - démonstration du module IA (données synthétiques)")
    ecrire("L'IA propose, l'humain valide. Ctrl+C pour quitter.")
    try:
        while True:
            nom, modele = choisir_modele(lire, ecrire, fabrique)
            objectif = choisir_objectif(lire, ecrire)
            ecrire(f"\nModèle : {nom}\nObjectif : {objectif}")
            plan = decomposition(lire, ecrire, objectif, modele)
            if plan:
                if oui(lire, ecrire, "\nValider ce plan et voir le planning ?"):
                    taches, sessions, dispos = planning(lire, ecrire, plan, aujourdhui)
                    if oui(lire, ecrire, "\nSimuler une session manquée ?"):
                        session_manquee(lire, ecrire, taches, sessions, dispos)
                else:
                    ecrire("  Plan refusé : rien n'est enregistré (l'humain a le dernier mot).")
            if oui(lire, ecrire, "\nVoir le suivi (rapport et autonomie) ?"):
                suivi(lire, ecrire)
            if not oui(lire, ecrire, "\nRecommencer (autre objectif ou autre modèle) ?"):
                break
    except (KeyboardInterrupt, EOFError):
        ecrire("\nFin de la démonstration.")
        return
    ecrire("\nFin de la démonstration.")


if __name__ == "__main__":
    main()
