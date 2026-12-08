"""Contrôles de qualité d'un plan (en plus du schéma et des garde-fous).

Le schéma dit si le JSON a la bonne forme. Ces contrôles regardent si le plan est utilisable.
Ils sont nés des défauts mesurés lors de la comparaison des modèles (docs/1.1).

  - erreurs : le plan est refusé, le modèle doit le refaire (indicateur incomplet comme « X »,
    plan trop pauvre, titres de tâches en double) ;
  - avertissements : le plan est gardé mais signalé (achat non demandé, tâches répétitives,
    habitude sans répétition). C'est à l'humain d'en juger.
"""
import re
import unicodedata

MIN_ETAPES = 2
MIN_TACHES = 4

_PLACEHOLDER = re.compile(r"(\bx\b|\bn\b|\.\.\.|…|a completer|a definir|\[.*?\]|\{.*?\}|\?\?|\btbd\b|\bxx+\b)")
_ACHAT = re.compile(r"\b(acheter|achat|achete|commander|payer|investir|louer|s'abonner|abonnement)\b")
_HABITUDE = re.compile(r"(regulier|habitude|chaque|quotidien|sport|activite physique|course a pied|"
                       r"musculation|natation|lecture|lire|pratiquer|s'entrainer|entrainement|"
                       r"reprendre|routine|marcher|marche)")
_RECURRENCE = re.compile(r"(semaine|seance|fois|chaque|jour|regulier|repet|routine|hebdo)")


_SUR = re.compile(r"\bsur\b\s*(\d+)?")


def _norm(texte):
    texte = str(texte).replace("’", "'").lower()
    texte = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in texte if not unicodedata.combining(c)).strip()


def _taches(plan):
    return [t for e in plan.get("etapes", []) for t in e.get("taches", [])]


def controler_plan(plan, objectif=""):
    """Retourne {"erreurs": [...], "avertissements": [...]} (listes de phrases lisibles)."""
    erreurs, avertissements = [], []
    taches = _taches(plan)
    etapes = plan.get("etapes", [])

    for e in etapes:
        indic = _norm(e.get("indicateur_progression", ""))
        if _PLACEHOLDER.search(indic):
            erreurs.append(f"l'indicateur de l'étape {e.get('id')} est incomplet "
                           f"(« {e.get('indicateur_progression')} ») : donne de vrais nombres")
            continue
        # « X sur N » : N doit être un nombre, et le nombre de tâches de l'étape
        for m in _SUR.finditer(indic):
            if m.group(1) is None:
                erreurs.append(f"l'indicateur de l'étape {e.get('id')} dit « sur » sans nombre "
                               f"(« {e.get('indicateur_progression')} ») : écris par exemple « sur "
                               f"{len(e.get('taches', []))} »")
            elif int(m.group(1)) != len(e.get("taches", [])):
                avertissements.append(f"indicateur de l'étape {e.get('id')} : « sur {m.group(1)} » "
                                      f"alors que l'étape compte {len(e.get('taches', []))} tâche(s)")

    if len(etapes) < MIN_ETAPES or len(taches) < MIN_TACHES:
        erreurs.append(f"plan trop pauvre ({len(etapes)} étape(s), {len(taches)} tâche(s)) : "
                       f"prévois au moins {MIN_ETAPES} étapes et {MIN_TACHES} tâches")

    titres = [_norm(t.get("titre", "")) for t in taches]
    doublons = sorted({t for t in titres if t and titres.count(t) > 1})
    if doublons:
        erreurs.append(f"titres de tâches en double : {doublons[:3]}")

    obj = _norm(objectif)
    if not _ACHAT.search(obj):
        achats = [t["titre"] for t in taches if _ACHAT.search(_norm(t.get("titre", "")))]
        if achats:
            avertissements.append(f"achat ou dépense non demandé : {achats[:3]}")

    if len(taches) >= 4:
        verbes = [t.split()[0] for t in titres if t]
        verbe, n = max(((v, verbes.count(v)) for v in set(verbes)), key=lambda x: x[1])
        if n >= 3 and n / len(verbes) >= 0.5:
            avertissements.append(f"plan répétitif : {n} tâches sur {len(verbes)} commencent par « {verbe} »")

    # la répétition peut apparaître dans le titre d'une tâche ou d'une étape (« Semaine 1 : ... »)
    textes = titres + [_norm(e.get("titre", "")) for e in etapes]
    if obj and _HABITUDE.search(obj) and not any(_RECURRENCE.search(t) for t in textes):
        avertissements.append("objectif d'habitude sans répétition : aucune séance répétée ou répartie sur plusieurs semaines")

    return {"erreurs": erreurs, "avertissements": avertissements}
