"""Dialogue de clarification (pilier 1, assistant conversationnel).

Le code tient l'historique et le renvoie au modèle à chaque appel (le modèle n'a pas de mémoire).
À chaque tour, le modèle propose UNE question adaptée à l'objectif et aux réponses déjà données,
ou répond TERMINE quand l'information suffit. Le code garde la main :

  - nombre de questions plafonné (`MAX_QUESTIONS`) ;
  - la question du modèle est contrôlée (courte, se termine par « ? », pas déjà posée, sans promesse
    interdite) ; sinon, ou si le modèle est indisponible, on utilise les questions par règles
    (src/clarification.py), qui fonctionnent hors connexion ;
  - les données identifiantes sont masquées avant l'envoi.

Le sujet reste l'organisation : ce n'est pas un chatbot généraliste.
"""
from .clarification import questions_clarification
from .consigne import propre, remplir, texte_acceptable
from .modeles import ErreurModele

MAX_QUESTIONS = 4
LONGUEUR_QUESTION = 200
MARQUEURS_FIN = ("termine", "aucune question")


def _norm(texte):
    from .controles_plan import _norm as norm
    return norm(texte).rstrip(" ?.!")


def _formater(historique):
    if not historique:
        return "(aucun)"
    return "\n".join(f"Question : {h['question']}\nRéponse de l'élève : {h['reponse']}" for h in historique)


def _question_du_modele(reponse, historique):
    """Retourne la question, \"\" si le modèle dit que c'est terminé, ou None si la réponse est inutilisable."""
    if not isinstance(reponse, str) or not reponse.strip():
        return None
    ligne = next((l.strip(" -*\"«»") for l in reponse.splitlines() if l.strip()), "")
    if _norm(ligne) in MARQUEURS_FIN:
        return ""
    if not ligne.endswith("?") or not texte_acceptable(ligne, LONGUEUR_QUESTION):
        return None
    if _norm(ligne) in {_norm(h["question"]) for h in historique}:
        return None
    return ligne


def _question_par_regles(objectif, historique):
    """Question de secours : règles de src/clarification.py, en tenant compte des réponses déjà données."""
    texte = objectif + " " + " ".join(h["reponse"] for h in historique)
    deja = {_norm(h["question"]) for h in historique}
    for q in questions_clarification(texte, max_questions=4):
        if _norm(q) not in deja:
            return q
    return ""


def question_suivante(objectif, historique, modele, maximum=MAX_QUESTIONS):
    """Retourne {"question": texte ou None, "termine": bool, "source": "modele" | "regles" | "plafond"}.

    `historique` : liste de {"question", "reponse"} (réponses de l'élève, éventuellement vides)."""
    historique = [{"question": h["question"], "reponse": h.get("reponse", "")} for h in historique]
    if len(historique) >= maximum:
        return {"question": None, "termine": True, "source": "plafond"}
    consigne = remplir("dialogue", objectif=propre(objectif),
                       historique=propre(_formater(historique)), restant=maximum - len(historique))
    try:
        question = _question_du_modele(modele(consigne), historique)
    except ErreurModele:
        question = None
    except Exception:                    # connexion coupée, délai dépassé : on continue hors connexion
        question = None
    if question is None:
        question, source = _question_par_regles(objectif, historique), "regles"
    else:
        source = "modele"
    if not question:
        return {"question": None, "termine": True, "source": source}
    return {"question": question, "termine": False, "source": source}
