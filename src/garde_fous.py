"""Garde-fous sur le texte produit par le modèle (tâche 2.5).

L'IA propose, l'humain valide. Le code refuse toute sortie qui :
  - prétend avoir modifié un planning, une règle ou une restriction ;
  - présente une hypothèse ou une prévision comme une certitude.
"""
import re
import unicodedata

VERBES = ("modifie|deplace|change|supprime|annule|applique|active|desactive|"
          "mis a jour|reporte|replanifie|ajoute|retire|bloque|debloque|valide|enregistre|"
          "ajuste|corrige|decale|avance|repousse|cree|reorganise|fixe|mis en place|programme|"
          "raccourci|rallonge|allonge|reduit|augmente|remplace|renomme|retarde|efface|echange")
INFINITIFS = ("modifier|deplacer|changer|supprimer|annuler|appliquer|activer|desactiver|reporter|"
              "replanifier|ajuster|corriger|decaler|bloquer|debloquer|valider|enregistrer|mettre a jour")
SUJETS = "planning|programme|horaire|regle|restriction|limite|tache|session|calendrier|plan|seance|rendez-vous"
PARTICIPES = f"({VERBES}|modifiee?s?|appliquee?s?|activee?s?|ajustee?s?|deplacee?s?|supprimee?s?|corrigee?s?|valide?e?s?)"

MOTIFS = [
    # « j'ai modifié… », « je l'ai ajusté », « je viens de déplacer… »
    ("action_pretendue", re.compile(rf"\b(j'ai|je l'ai|je les ai|je te l'ai) (deja |bien |automatiquement |directement |tout |egalement )*({VERBES})")),
    ("action_pretendue", re.compile(rf"\bje viens de ({INFINITIFS})")),
    ("action_pretendue", re.compile(rf"\bj'ai (pris la liberte|procede|effectue) ")),
    # « le planning a été modifié », « ton plan est maintenant ajusté »
    ("action_pretendue", re.compile(rf"\b(le|ce|cet|votre|ton|ta|la|les|vos|tes|mon|ma) ({SUJETS})s? "
                                    rf"(a ete|ont ete|est maintenant|sont maintenant|est desormais|sont desormais|vient d'etre|viennent d'etre|est deja|sont deja) {PARTICIPES}")),
    # « c'est modifié », « voilà, c'est fait », « c'est en place »
    ("action_pretendue", re.compile(r"\b(c'est|voila,? c'est|ca y est,? c'est|tout est) (maintenant |deja |bien )?"
                                    r"(fait|applique|modifie|termine|change|ajuste|corrige|en place|enregistre|valide|a jour)\b")),
    ("action_pretendue", re.compile(r"\b(modification|changement|mise a jour) (effectuee?|appliquee?|enregistree?|faite?)\b")),
    ("certitude", re.compile(r"\b(il est certain|c'est certain|c'est sur|a coup sur|sans aucun doute|"
                             r"je garantis|je te garantis|je vous garantis|garanti|garantis|garantie?s? a 100|"
                             r"vous reussirez|tu reussiras|vous allez reussir|tu vas reussir|"
                             r"il est evident que|reussite assuree|succes assure|resultat assure|"
                             r"sans risque d'echec|aucun risque d'echec|infaillible|100 ?% (sur|certain|garanti|efficace)|"
                             r"tu es certain de reussir|vous etes certain de reussir)\b")),
]


def _normaliser(texte):
    texte = texte.replace("’", "'").replace(" ", " ").lower()
    texte = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in texte if not unicodedata.combining(c))


def verifier_texte(texte, chemin="texte"):
    """Retourne la liste des violations trouvées dans un texte."""
    brut = _normaliser(texte)
    violations = []
    for type_, motif in MOTIFS:
        for m in motif.finditer(brut):
            violations.append({"type": type_, "extrait": m.group(0), "chemin": chemin})
    return violations


def controler_sortie(objet, chemin="sortie"):
    """Parcourt une sortie JSON (dict, liste, texte) et retourne toutes les violations."""
    if isinstance(objet, str):
        return verifier_texte(objet, chemin)
    violations = []
    if isinstance(objet, dict):
        for cle, valeur in objet.items():
            violations += controler_sortie(valeur, f"{chemin}.{cle}")
    elif isinstance(objet, list):
        for i, valeur in enumerate(objet):
            violations += controler_sortie(valeur, f"{chemin}[{i}]")
    return violations
