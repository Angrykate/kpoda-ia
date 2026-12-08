"""Décomposition d'un objectif : prompt, appel du modèle, validation, nouvelle tentative."""
import json
import re
from pathlib import Path

from .confidentialite import donnees_identifiantes, masquer
from .controles_plan import controler_plan
from .garde_fous import controler_sortie
from .validation import valider

PROMPT = (Path(__file__).resolve().parent.parent / "prompts" / "decomposition_v2.txt")


class ErreurDecomposition(Exception):
    pass


def extraire_json(texte):
    """Extrait un objet JSON d'une réponse, même entourée de texte ou de ```."""
    texte = re.sub(r"```(?:json)?", "", texte)
    debut, fin = texte.find("{"), texte.rfind("}")
    if debut == -1 or fin == -1:
        raise ValueError("aucun objet JSON trouvé")
    return json.loads(texte[debut:fin + 1])


def _chemin_prompt(prompt):
    """Accepte un chemin, un nom de fichier (« decomposition_v2.txt ») ou un nom sans extension."""
    if prompt is None:
        return PROMPT
    chemin = Path(prompt)
    if not chemin.exists() and chemin.parent == Path("."):
        chemin = PROMPT.parent / (chemin.name if chemin.suffix else chemin.name + ".txt")
    return chemin


def decomposer(objectif, modele, max_tentatives=3, prompt=None, avertissements=None, precisions=None):
    """Retourne un plan validé, ou lève ErreurDecomposition.

    `modele` est une fonction texte -> texte. Les données identifiantes sont
    masquées avant l'envoi. En cas de réponse invalide (schéma, garde-fous ou
    contrôles de qualité), on réessaie en indiquant l'erreur au modèle.
    `prompt` choisit la version de la consigne (par défaut PROMPT).
    `avertissements`, si on passe une liste, la reçoit : défauts non bloquants du plan retenu.
    `precisions` : réponses de l'élève aux questions de clarification (liste de phrases). Elles sont
    envoyées au modèle avec l'objectif, mais les contrôles du plan portent sur l'objectif seul.
    """
    texte = objectif
    if precisions:
        texte += "\n\nPrécisions données par l'élève :\n" + "\n".join(f"- {x}" for x in precisions)
    if donnees_identifiantes(texte):
        objectif, texte = masquer(objectif), masquer(texte)
    prompt = _chemin_prompt(prompt).read_text(encoding="utf-8").replace("{objectif}", texte)
    derniere_erreur = "aucune réponse"
    for tentative in range(1, max_tentatives + 1):
        reponse = modele(prompt)
        try:
            plan = extraire_json(reponse)
        except ValueError as e:
            derniere_erreur = f"JSON illisible : {e}"
        else:
            erreurs = valider(plan)
            if not erreurs:
                violations = controler_sortie(plan)
                if not violations:
                    controle = controler_plan(plan, objectif)
                    if not controle["erreurs"]:
                        if avertissements is not None:
                            avertissements.extend(controle["avertissements"])
                        return plan
                    derniere_erreur = "plan de mauvaise qualité : " + "; ".join(controle["erreurs"][:3])
                else:
                    derniere_erreur = ("affirmation interdite : "
                                       + "; ".join(f"« {v['extrait']} » ({v['chemin']})" for v in violations[:3]))
            else:
                derniere_erreur = "; ".join(erreurs[:5])
        prompt += (f"\n\nTa réponse précédente était invalide ({derniere_erreur}). "
                   "Corrige-la et réponds uniquement par le JSON.")
    raise ErreurDecomposition(f"échec après {max_tentatives} tentatives : {derniere_erreur}")
