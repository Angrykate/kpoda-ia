"""Rapports quotidien, hebdomadaire et parental (tâche 3.4).

Le rapport est assemblé par du code, sans modèle d'IA : les chiffres viennent de
`indicateurs.py`, les phrases de règles simples. Ainsi rien n'est inventé et le résultat
est identique à chaque appel. Le format est celui de `schemas/rapport.schema.json`.

  - quotidien    : une journée (`debut`) ;
  - hebdomadaire : 7 jours à partir de `debut`, comparés à la semaine précédente ;
  - parental     : `nb_semaines` semaines à partir de `debut`, avec la tendance sur la période.

Un pourcentage est None quand il n'y a rien à mesurer (jamais 0).
"""
import pandas as pd

from .indicateurs import indicateurs_par_semaine, indicateurs_periode, tendance

TYPES = ("quotidien", "hebdomadaire", "parental")
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
NOMS = {"taches_terminees_pct": "tâches terminées",
        "sessions_menees_a_terme_pct": "sessions menées à terme"}
SEUIL_BON, SEUIL_FAIBLE = 80.0, 50.0


def _periode(type_, debut, nb_semaines):
    d = pd.Timestamp(debut).normalize()
    if type_ == "quotidien":
        f = d
    elif type_ == "hebdomadaire":
        f = d + pd.Timedelta(days=6)
    else:
        f = d + pd.Timedelta(days=7 * int(nb_semaines) - 1)
    return d, f


def _dans(df, col, d, f):
    if df.empty or col not in df.columns:
        return df.iloc[0:0]
    dates = pd.to_datetime(df[col]).dt.normalize()
    return df[(dates >= d) & (dates <= f)]


def _frame(donnees):
    return pd.DataFrame(list(donnees or []))


def _pluriel(n, mot):
    return f"{n} {mot}" + ("s" if n > 1 else "")


def _tendances(type_, taches, sessions, reports, d, f, nb_semaines):
    if type_ == "quotidien":
        return []
    if type_ == "hebdomadaire":
        table = indicateurs_par_semaine(taches, sessions, reports, d - pd.Timedelta(days=7), 2)
        comparaison = "par rapport à la semaine précédente"
    else:
        table = indicateurs_par_semaine(taches, sessions, reports, d, nb_semaines)
        comparaison = "entre le début et la fin de la période"
    phrases = []
    for col, nom in NOMS.items():
        valeurs = table[col].dropna().tolist()
        if len(valeurs) < 2:
            continue
        sens = tendance(table[col])
        if sens != "stable":
            phrases.append(f"Part des {nom} en {sens} {comparaison}.")
    if not phrases and any(len(table[c].dropna()) >= 2 for c in NOMS):
        phrases.append(f"Résultats stables {comparaison}.")
    return phrases


def _difficultes(ind, sessions_periode, reports_periode):
    diff = []
    n = ind["reports_nombre"]
    if n >= 2:
        jours = pd.to_datetime(reports_periode["ancienne_date"]).dt.dayofweek.value_counts()
        phrase = f"{n} reports"
        if jours.iloc[0] >= 2:
            phrase += f", dont {jours.iloc[0]} le {JOURS[int(jours.index[0])]}"
        diff.append(phrase + ".")
    if not sessions_periode.empty:
        rates = int(sessions_periode["statut"].isin(["manquee", "interrompue"]).sum())
        if rates:
            diff.append(f"{_pluriel(rates, 'session')} manquée{'s' if rates > 1 else ''} ou interrompue{'s' if rates > 1 else ''}.")
    t = ind["taches_terminees_pct"]
    if t is not None and t < SEUIL_FAIBLE:
        diff.append("Moins de la moitié des tâches prévues sont terminées.")
    return diff


def _resume(type_, d, f, ind, nb_semaines):
    cadre = {"quotidien": f"Journée du {d.strftime('%d/%m/%Y')}",
             "hebdomadaire": f"Semaine du {d.strftime('%d/%m')} au {f.strftime('%d/%m/%Y')}",
             "parental": f"Sur {_pluriel(int(nb_semaines), 'semaine')} ({d.strftime('%d/%m')} au {f.strftime('%d/%m/%Y')})"}[type_]
    t, s, r = ind["taches_terminees_pct"], ind["sessions_menees_a_terme_pct"], ind["reports_nombre"]
    if t is None and s is None and r == 0:
        return f"{cadre} : aucune tâche ni session à mesurer sur cette période."
    morceaux = []
    if t is not None:
        morceaux.append(f"{t:g} % des tâches terminées")
    if s is not None:
        morceaux.append(f"{s:g} % des sessions menées à terme")
    morceaux.append("aucun report" if r == 0 else _pluriel(r, "report"))
    mesures = [v for v in (t, s) if v is not None]
    if mesures:
        moy = sum(mesures) / len(mesures)
        bilan = ("bons résultats" if moy >= SEUIL_BON and r <= 1 else
                 "résultats à soutenir" if moy < SEUIL_FAIBLE else "résultats corrects")
        return f"{cadre} : {', '.join(morceaux)} ({bilan})."
    return f"{cadre} : {', '.join(morceaux)}."


def construire_rapport(type_, taches, sessions, reports, debut, nb_semaines=4):
    """Retourne un rapport conforme à `rapport.schema.json` (dict)."""
    if type_ not in TYPES:
        raise ValueError(f"type de rapport inconnu : {type_} (attendu : {', '.join(TYPES)})")
    if type_ == "parental" and not 1 <= int(nb_semaines) <= 26:
        raise ValueError("nb_semaines doit être entre 1 et 26")
    d, f = _periode(type_, debut, nb_semaines)
    ind = indicateurs_periode(taches, sessions, reports, d, f)
    s = _dans(_frame(sessions), "debut", d, f)
    r = _dans(_frame(reports), "ancienne_date", d, f)
    return {"type": type_,
            "periode": {"debut": d.date().isoformat(), "fin": f.date().isoformat()},
            "indicateurs": ind,
            "tendances": _tendances(type_, taches, sessions, reports, d, f, nb_semaines),
            "difficultes": _difficultes(ind, s, r),
            "resume": _resume(type_, d, f, ind, nb_semaines)}
