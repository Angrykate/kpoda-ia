"""Indicateurs d'avancement calculés avec pandas (tâche 3.2).

Trois indicateurs, calculés par semaine ou sur une période :
  - taches_terminees_pct : part des tâches dont l'échéance tombe dans la période
    et qui sont terminées ;
  - sessions_menees_a_terme_pct : part des sessions passées menées à terme
    (les sessions encore « planifiee » ne comptent pas) ;
  - reports_nombre : nombre de reports dont l'ancienne date tombe dans la période.

Ils portent les mêmes noms que dans le schéma `rapport.schema.json`.
Une valeur est absente (None / NaN) quand la période ne contient rien à mesurer :
on ne la remplace jamais par 0, qui voudrait dire « tout a échoué ».
"""
import pandas as pd

COLONNES = ["semaine", "debut", "fin", "taches_terminees_pct",
            "sessions_menees_a_terme_pct", "reports_nombre"]


def _frame(donnees, colonnes):
    df = donnees.copy() if isinstance(donnees, pd.DataFrame) else pd.DataFrame(list(donnees or []))
    for c in colonnes:
        if c not in df.columns:
            df[c] = pd.Series(dtype="object")
    return df


def _pct(partie, total):
    return round(100 * partie / total, 1) if total else None


def indicateurs_periode(taches, sessions, reports, debut, fin):
    """Indicateurs entre deux dates incluses (texte AAAA-MM-JJ). Données : listes ou DataFrames."""
    d, f = pd.Timestamp(debut).normalize(), pd.Timestamp(fin).normalize()
    t = _frame(taches, ["echeance", "statut"])
    s = _frame(sessions, ["debut", "statut"])
    r = _frame(reports, ["ancienne_date"])

    t = t[(pd.to_datetime(t["echeance"]).dt.normalize() >= d) & (pd.to_datetime(t["echeance"]).dt.normalize() <= f)]
    s = s[(pd.to_datetime(s["debut"]).dt.normalize() >= d) & (pd.to_datetime(s["debut"]).dt.normalize() <= f)]
    s = s[s["statut"] != "planifiee"]
    r = r[(pd.to_datetime(r["ancienne_date"]).dt.normalize() >= d) & (pd.to_datetime(r["ancienne_date"]).dt.normalize() <= f)]

    return {"taches_terminees_pct": _pct((t["statut"] == "terminee").sum(), len(t)),
            "sessions_menees_a_terme_pct": _pct((s["statut"] == "terminee").sum(), len(s)),
            "reports_nombre": int(len(r))}


def indicateurs_par_semaine(taches, sessions, reports, debut, nb_semaines):
    """Un tableau pandas, une ligne par semaine de 7 jours à partir de `debut`."""
    lignes = []
    depart = pd.Timestamp(debut).normalize()
    for i in range(int(nb_semaines)):
        d = depart + pd.Timedelta(days=7 * i)
        f = d + pd.Timedelta(days=6)
        ind = indicateurs_periode(taches, sessions, reports, d, f)
        lignes.append({"semaine": i + 1, "debut": d.date().isoformat(), "fin": f.date().isoformat(), **ind})
    return pd.DataFrame(lignes, columns=COLONNES)


def tendance(valeurs, seuil=5.0):
    """« hausse », « stable » ou « baisse » : moyenne de la 2e moitié moins celle de la 1re.

    Les valeurs absentes sont ignorées. Moins de 2 valeurs : « stable » (rien à comparer).
    """
    v = pd.Series(valeurs, dtype="float64").dropna().tolist()
    if len(v) < 2:
        return "stable"
    m = len(v) // 2
    ecart = sum(v[-m:]) / m - sum(v[:m]) / m
    return "hausse" if ecart >= seuil else "baisse" if ecart <= -seuil else "stable"
