"""Démonstration interactive du module IA, dans le terminal.

    python demo.py

Ce n'est pas l'application finale : seulement le module IA, présenté étape par étape.
Données synthétiques uniquement. Pour Gemini, la clé doit être dans le fichier .env
(GEMINI_API_KEY=...).
"""
import csv
import os
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from src.autonomie import DonneesInsuffisantes, recommander_autonomie
from src.decomposition import ErreurDecomposition, decomposer
from src.dialogue import MAX_QUESTIONS, question_suivante
from src.edition_plan import ErreurEdition, changer_duree, renommer_tache, retirer_tache
from src.explication import presenter_plan, repondre_question
from src.indicateurs import indicateurs_par_semaine
from src.modele_demo import modele_demo
from src.modeles import ErreurModele, FOURNISSEURS, modele_fournisseur, modele_gemini, modele_ollama
from src.planification import planifier
from src.rapports import construire_rapport
from src.replanification import replanifier

DONNEES = Path(__file__).resolve().parent / "data" / "synthetique"
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]

MODELES = [("Modèle de démonstration (hors connexion : plans écrits à l'avance, pas une vraie IA)", "simule"),
           ("Gemini (en ligne, clé GEMINI_API_KEY dans .env)", "gemini"),
           ("Groq (en ligne, clé GROQ_API_KEY dans .env)", "groq"),
           ("OpenRouter (en ligne, clé OPENROUTER_API_KEY dans .env)", "openrouter"),
           ("Llama 3.2 (sur l'ordinateur, via Ollama, lent)", "llama3.2"),
           ("Qwen 2.5 3B (sur l'ordinateur, via Ollama, lent)", "qwen2.5:3b")]
EN_LIGNE = ("gemini", "groq", "openrouter")

PROPOSITIONS = ["Préparer l'examen de statistiques",
                "Trouver un stage de deux mois",
                "Reprendre une activité physique régulière",
                "Apprendre les bases de Python",
                "Mieux dormir en semaine",
                "Organiser l'anniversaire surprise d'un ami",
                "Faire mes devoirs régulièrement",
                "Lire un livre de 200 pages en un mois"]

ELEVES = [("Élève sérieux et régulier", "regulier_01"),
          ("Élève irrégulier", "irregulier_01"),
          ("Élève surchargé de travail", "surcharge_01")]

CONSEILS = {"assouplir": "donner un peu plus de liberté à l'enfant",
            "maintenir": "ne rien changer pour le moment",
            "renforcer": "encadrer davantage l'enfant"}

INTRO = """KPODA AI - démonstration du module IA

Cette démonstration montre, étape par étape, ce que fait le module IA :
  1. il comprend un objectif et propose un plan ;
  2. il propose un planning dans les créneaux libres ;
  3. il propose un nouveau créneau si une session est manquée ;
  4. il prépare un rapport et un conseil pour le parent.

Règle de base : l'IA PROPOSE, c'est l'humain qui VALIDE. Rien n'est appliqué sans accord.
Ce n'est pas l'application finale, seulement le module IA, avec des données fictives.
(Ctrl+C pour quitter à tout moment.)"""


def creer_modele(code, ecrire=print):
    """Retourne la fonction texte -> texte du modèle choisi (peut lever ErreurModele)."""
    if code == "simule":
        return modele_demo()
    if code == "gemini":
        def attendre(secondes):
            ecrire(f"     Limite gratuite de Gemini atteinte : attente de {secondes:.0f} s avant de réessayer...")
            time.sleep(secondes)
        return modele_gemini(os.environ.get("GEMINI_MODELE", "gemini-2.5-flash"), pause=attendre)
    if code in FOURNISSEURS:
        def attendre_f(secondes):
            ecrire(f"     Limite gratuite atteinte : attente de {secondes:.0f} s avant de réessayer...")
            time.sleep(secondes)
        return modele_fournisseur(code, pause=attendre_f)
    return modele_ollama(code)


def quand(iso):
    d = datetime.fromisoformat(iso)
    return f"{JOURS[d.weekday()]} {d:%d/%m} à {d:%H:%M}"


def demander(lire, ecrire, question, valides):
    """Pose la question jusqu'à obtenir une réponse valide."""
    while True:
        reponse = lire(question).strip().lower()
        if reponse in valides:
            return reponse
        ecrire(f"  Réponse attendue : {' ou '.join(valides)}")


def oui(lire, ecrire, question):
    return demander(lire, ecrire, f"{question} (o = oui, n = non) : ", ["o", "n"]) == "o"


COMPTEUR = {"n": 0}


def etape(ecrire, numero, titre, explication):
    """Affiche l'en-tête d'une étape. Les numéros se suivent selon les étapes réellement affichées."""
    COMPTEUR["n"] += 1
    numero = COMPTEUR["n"]
    ecrire(f"\n{'=' * 70}\nÉTAPE {numero} : {titre}\n  Ce que fait le module : {explication}\n{'=' * 70}")


def nombres(n):
    return [str(i) for i in range(1, n + 1)]


def choisir_modele(lire, ecrire, fabrique):
    while True:
        etape(ecrire, 1, "CHOIX DU MODÈLE D'IA",
              "il appelle un modèle d'IA pour rédiger le plan. On peut en changer sans rien modifier d'autre.")
        for i, (nom, _) in enumerate(MODELES, 1):
            ecrire(f"  {i}. {nom}")
        n = int(demander(lire, ecrire, "Numéro du modèle : ", nombres(len(MODELES))))
        nom, code = MODELES[n - 1]
        try:
            return nom, code, fabrique(code)
        except ErreurModele as e:
            ecrire(f"  Ce modèle n'est pas utilisable : {e}")


def choisir_objectif(lire, ecrire):
    etape(ecrire, 2, "CHOIX DE L'OBJECTIF",
          "c'est ce que l'élève veut accomplir. Le module le transformera en plan.")
    for i, o in enumerate(PROPOSITIONS, 1):
        ecrire(f"  {i}. {o}")
    libre = len(PROPOSITIONS) + 1
    ecrire(f"  {libre}. Écrire mon propre objectif")
    n = int(demander(lire, ecrire, "Numéro de l'objectif : ", nombres(libre)))
    if n < libre:
        return PROPOSITIONS[n - 1]
    while True:
        objectif = lire("Votre objectif : ").strip()
        if len(objectif) >= 3:
            return objectif
        ecrire("  L'objectif doit contenir au moins 3 caractères.")


def clarifier(lire, ecrire, objectif, modele, code):
    """Dialogue de clarification : une question à la fois, le modèle tient compte des réponses précédentes.

    Retourne la liste des précisions données (peut être vide). Une réponse vide arrête le dialogue."""
    ecrire(f"\nAvant de faire le plan, le module peut poser jusqu'à {MAX_QUESTIONS} questions, une à la fois, "
           "pour mieux comprendre l'objectif.")
    if code == "simule":
        ecrire("  (Le modèle de démonstration ne sait pas dialoguer : les questions sont posées par des règles du code.)")
    if not oui(lire, ecrire, "Voulez-vous répondre à ces questions ?"):
        return []
    historique = []
    while True:
        r = question_suivante(objectif, historique, modele)
        if r["termine"]:
            break
        origine = "posée par le modèle" if r["source"] == "modele" else "posée par les règles du code"
        ecrire(f"\n  Question ({origine}) : {r['question']}")
        reponse = lire("  Votre réponse (Entrée pour arrêter) : ").strip()
        if not reponse:
            break
        historique.append({"question": r["question"], "reponse": reponse})
    if historique:
        ecrire(f"  {len(historique)} réponse(s) envoyée(s) au modèle avec l'objectif.")
    else:
        ecrire("  Pas de précision : le plan sera fait avec l'objectif seul.")
    return [f"{h['question']} {h['reponse']}" for h in historique]


def afficher_plan(plan, ecrire):
    numeros = {t["id"]: i for i, t in enumerate((t for e in plan["etapes"] for t in e["taches"]), 1)}
    ecrire(f"\nPLAN PROPOSÉ POUR : {plan['objectif']}")
    if plan.get("hypotheses"):
        ecrire("\nCe que le modèle a supposé (à vérifier par l'humain) :")
        for h in plan["hypotheses"]:
            ecrire(f"  - {h}")
    numero = 0
    for i, e in enumerate(plan["etapes"], 1):
        ecrire(f"\nÉtape {i} : {e['titre']}")
        ecrire(f"   L'avancement se mesure ainsi : {e['indicateur_progression']}")
        for t in e["taches"]:
            numero += 1
            apres = ""
            if t.get("depend_de"):
                apres = ", après la tâche " + " et ".join(str(numeros[d]) for d in t["depend_de"])
            ecrire(f"   {numero}. {t['titre']}\n        ({t['duree_minutes']} min, priorité {t['priorite']}{apres})")


def decomposition(lire, ecrire, nom, code, objectif, modele, precisions=None):
    etape(ecrire, 3, "LE MODÈLE PROPOSE UN PLAN",
          "il envoie l'objectif au modèle, puis vérifie la réponse (forme, promesses interdites, qualité). "
          "Si elle est mauvaise, il la redemande.")
    if code == "simule":
        ecrire("  Note : ce modèle n'est pas une vraie IA. Il renvoie un plan écrit à l'avance (adapté aux objectifs\n"
               "  proposés, général pour un objectif libre) et n'utilise pas vos réponses. Pour voir un vrai modèle,\n"
               "  choisissez un modèle en ligne ou local.")
    elif code in EN_LIGNE:
        ecrire("  Patience : ce service répond en quelques secondes, mais peut attendre jusqu'à 1 minute si la limite gratuite est atteinte.")
    else:
        ecrire("  Patience : un modèle sur l'ordinateur met souvent 2 à 5 minutes.")
    appels = {"n": 0}

    def compte(prompt):
        appels["n"] += 1
        ecrire(f"  Essai {appels['n']} : envoi au modèle, en attente de la réponse...")
        return modele(prompt)

    avertissements = []
    debut = time.time()
    try:
        plan = decomposer(objectif, compte, avertissements=avertissements, precisions=precisions)
    except (ErreurDecomposition, ErreurModele) as e:
        ecrire(f"\n  Pas de plan : {e}")
        return None
    except Exception as e:                      # connexion, délai dépassé...
        ecrire(f"\n  Erreur pendant l'appel au modèle : {e}")
        return None
    ecrire(f"  Plan accepté après {appels['n']} essai(s), en {time.time() - debut:.0f} s.")
    afficher_plan(plan, ecrire)
    for a in avertissements:
        ecrire(f"\n  ! Attention (signalé par le module, à juger par l'humain) : {a}")
    return plan


def expliquer(ecrire, plan, modele):
    r = presenter_plan(plan, modele)
    origine = ("rédigée par le modèle" if r["source"] == "modele"
               else "écrite par le code, car le modèle n'a pas pu ou n'a pas su la rédiger")
    ecrire(f"\n  EN QUELQUES MOTS ({origine}) :\n  {r['texte']}")


def modifier(lire, ecrire, plan):
    """Permet à l'humain de retirer, renommer ou changer la durée d'une tâche. Retourne le plan modifié."""
    while True:
        ecrire("\n  Que voulez-vous faire ?\n    1. Retirer une tâche\n    2. Renommer une tâche"
               "\n    3. Changer la durée d'une tâche\n    4. Terminer les modifications")
        choix = demander(lire, ecrire, "Votre choix : ", ["1", "2", "3", "4"])
        if choix == "4":
            return plan
        taches = [t for e in plan["etapes"] for t in e["taches"]]
        n = int(demander(lire, ecrire, "Numéro de la tâche : ", nombres(len(taches))))
        tache = taches[n - 1]
        try:
            if choix == "1":
                plan = retirer_tache(plan, tache["id"])
            elif choix == "2":
                plan = renommer_tache(plan, tache["id"], lire("  Nouveau titre : "))
            else:
                plan = changer_duree(plan, tache["id"], lire("  Nouvelle durée en minutes (5 à 480) : "))
        except ErreurEdition as e:
            ecrire(f"  Modification refusée : {e}")
            continue
        ecrire("  Modification faite. Voici le plan à jour :")
        afficher_plan(plan, ecrire)


def valider_plan(lire, ecrire, plan, modele):
    """Menu de validation : accepter, modifier, poser une question ou refuser. Retourne le plan accepté ou None."""
    while True:
        ecrire("\nQue voulez-vous faire de ce plan ?\n  1. L'accepter\n  2. Le modifier"
               "\n  3. Poser une question sur ce plan\n  4. Le refuser")
        choix = demander(lire, ecrire, "Votre choix : ", ["1", "2", "3", "4"])
        if choix == "1":
            return plan
        if choix == "4":
            return None
        if choix == "2":
            plan = modifier(lire, ecrire, plan)
        else:
            question = lire("  Votre question sur le plan : ").strip()
            r = repondre_question(plan, question, modele)
            origine = {"modele": "réponse du modèle", "regles": "réponse écrite par le code",
                       "refus": "réponse du code (le module ne modifie jamais le plan et reste sur le sujet)"}[r["source"]]
            ecrire(f"\n  ({origine})\n  {r['reponse']}")


def creneaux(aujourdhui, heures=3, jours=14):
    """Créneaux fictifs : chaque jour à partir de 17 h, sur `heures` heures, à partir de demain."""
    fin = f"{17 + heures:02d}:00"
    return [{"debut": f"{aujourdhui + timedelta(days=i):%Y-%m-%d}T17:00",
             "fin": f"{aujourdhui + timedelta(days=i):%Y-%m-%d}T{fin}"} for i in range(1, jours + 1)]


def planning(lire, ecrire, plan, aujourdhui):
    etape(ecrire, 4, "LE MODULE PROPOSE UN PLANNING",
          "il place les tâches dans les créneaux libres, dans le bon ordre, avec des pauses.")
    h = lire("  Combien d'heures libres par jour l'élève a-t-il, à partir de 17 h ? (1 à 6, Entrée = 3) : ").strip()
    heures = int(h) if h.isdigit() and 1 <= int(h) <= 6 else 3
    ecrire(f"  On suppose que l'élève est libre chaque jour de 17 h à {17 + heures} h.\n")
    taches = [t for e in plan["etapes"] for t in e["taches"]]
    noms = {t["id"]: t["titre"] for t in taches}
    dispos = creneaux(aujourdhui, heures)
    res = planifier(taches, dispos)
    jour, deja = None, set()
    for s in res["sessions"][:10]:
        if s["debut"][:10] != jour:
            jour = s["debut"][:10]
            d = date.fromisoformat(jour)
            ecrire(f"  {JOURS[d.weekday()].capitalize()} {d:%d/%m}")
        suite = " (suite)" if s["tache_id"] in deja else ""
        deja.add(s["tache_id"])
        ecrire(f"     {s['debut'][11:]} - {s['fin'][11:]}   {noms[s['tache_id']]}{suite}")
    if len(res["sessions"]) > 10:
        ecrire(f"  ... et {len(res['sessions']) - 10} autre(s) session(s) les jours suivants")
    for a in res.get("avertissements", []):
        ecrire(f"  ! {a}")
    ecrire("\n  Ce planning est une PROPOSITION (« en attente de validation »).")
    return taches, [dict(s, statut="planifiee") for s in res["sessions"]], dispos


def session_manquee(lire, ecrire, taches, sessions, dispos):
    etape(ecrire, 5, "UNE SESSION EST MANQUÉE",
          "il cherche un nouveau créneau libre pour la session non faite, sans toucher aux autres.")
    premiere = sessions[0]
    nom = next(t["titre"] for t in taches if t["id"] == premiere["tache_id"])
    ecrire(f"  Imaginons que la session « {nom} », prévue {quand(premiere['debut'])}, n'a pas eu lieu.\n")
    sessions = [dict(premiere, statut="manquee")] + sessions[1:]
    res = replanifier(taches, sessions, dispos, f"{premiere['debut'][:10]}T21:00")
    if not res["replanification"]:
        ecrire(f"  {res['message']}")
        return
    for p in res["replanification"]["propositions"]:
        ecrire(f"  Nouveau créneau proposé : {quand(p['nouveau_creneau']['debut'])}")
    for a in res["replanification"].get("avertissements", []):
        ecrire(f"  ! {a}")
    ecrire("\n  C'est une PROPOSITION : l'élève ou le parent doit la valider.")


def lire_csv(nom, utilisateur):
    with (DONNEES / nom).open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["utilisateur_id"] == utilisateur]


def suivi(lire, ecrire):
    etape(ecrire, 6, "RAPPORT ET CONSEIL POUR LE PARENT",
          "il calcule l'avancement d'un élève sur 6 semaines, écrit un rapport, puis propose un conseil au parent.")
    ecrire("  Important : cette étape utilise des données FICTIVES d'élèves, sans lien avec le plan ci-dessus.\n")
    for i, (nom, _) in enumerate(ELEVES, 1):
        ecrire(f"  {i}. {nom}")
    n = int(demander(lire, ecrire, "Numéro de l'élève : ", nombres(len(ELEVES))))
    nom, utilisateur = ELEVES[n - 1]
    taches, sessions, reports = (lire_csv(f, utilisateur) for f in ("taches.csv", "sessions.csv", "reports.csv"))
    debut = date.fromisoformat(min(t["echeance"] for t in taches))
    debut = (debut - timedelta(days=debut.weekday())).isoformat()
    nb = max(int(t["semaine"]) for t in taches)
    r = construire_rapport("parental", taches, sessions, reports, debut, nb)
    ecrire(f"\n  RAPPORT SUR : {nom}")
    ecrire(f"  {r['resume']}")
    for ligne in r["tendances"]:
        ecrire(f"  Évolution : {ligne}")
    if r["tendances"]:
        ecrire("    (L'évolution compare le début et la fin de la période : elle peut baisser un peu même quand le résultat global reste bon.)")
    for ligne in r["difficultes"]:
        ecrire(f"  Difficulté : {ligne}")
    try:
        reco = recommander_autonomie(indicateurs_par_semaine(taches, sessions, reports, debut, nb))
    except DonneesInsuffisantes as e:
        ecrire(f"\n  Pas de conseil possible : {e}")
        return
    ecrire(f"\n  CONSEIL PROPOSÉ AU PARENT : {reco['recommandation']} ({CONSEILS[reco['recommandation']]})")
    for raison in reco["raisons"]:
        ecrire(f"     Pourquoi : {raison}")
    for h in reco["hypotheses"]:
        ecrire(f"     À vérifier : {h}")
    ecrire("\n  C'est un avis proposé au parent : il décide, le module n'applique rien.")


def main(lire=input, ecrire=print, fabrique=None, aujourdhui=None):
    aujourdhui = aujourdhui or date.today()
    fabrique = fabrique or (lambda code: creer_modele(code, ecrire))
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    ecrire(INTRO)
    try:
        while True:
            COMPTEUR["n"] = 0
            nom, code, modele = choisir_modele(lire, ecrire, fabrique)
            objectif = choisir_objectif(lire, ecrire)
            precisions = clarifier(lire, ecrire, objectif, modele, code)
            ecrire(f"\nModèle choisi : {nom}\nObjectif : {objectif}")
            plan = decomposition(lire, ecrire, nom, code, objectif, modele, precisions)
            if plan:
                expliquer(ecrire, plan, modele)
                plan = valider_plan(lire, ecrire, plan, modele)
                if plan:
                    taches, sessions, dispos = planning(lire, ecrire, plan, aujourdhui)
                    if oui(lire, ecrire, "\nSimuler une session manquée ?"):
                        session_manquee(lire, ecrire, taches, sessions, dispos)
                else:
                    ecrire("  Plan refusé : rien n'est enregistré. L'humain a toujours le dernier mot.")
            if oui(lire, ecrire, "\nVoir un exemple de rapport et de conseil pour le parent ?"):
                suivi(lire, ecrire)
            if not oui(lire, ecrire, "\nRecommencer avec un autre objectif ou un autre modèle ?"):
                break
    except (KeyboardInterrupt, EOFError):
        ecrire("\nFin de la démonstration.")
        return
    ecrire("\nFin de la démonstration.")


if __name__ == "__main__":
    main()
