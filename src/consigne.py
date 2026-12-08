"""Outils communs aux échanges en texte libre avec le modèle (dialogue, présentation, questions)."""
import re
from pathlib import Path

from .confidentialite import masquer
from .garde_fous import verifier_texte

DOSSIER = Path(__file__).resolve().parent.parent / "prompts"


def remplir(nom, **valeurs):
    """Lit prompts/<nom>.txt et remplace {cle} par les valeurs, en une seule passe.

    Une valeur qui contiendrait elle-même « {autre} » n'est donc jamais remplacée."""
    texte = (DOSSIER / f"{nom}.txt").read_text(encoding="utf-8")
    return re.sub(r"\{(\w+)\}", lambda m: str(valeurs.get(m.group(1), m.group(0))), texte)


def propre(texte):
    """Masque les données identifiantes (e-mail, téléphone...) avant tout envoi au modèle."""
    return masquer(texte)


def texte_acceptable(texte, longueur_max):
    """Contrôles communs sur un texte libre du modèle : non vide, pas de JSON, pas trop long,
    aucune action prétendue ni certitude (garde-fous)."""
    if not isinstance(texte, str):
        return False
    t = texte.strip()
    if not t or len(t) > longueur_max or "{" in t or "```" in t:
        return False
    return not verifier_texte(t)
