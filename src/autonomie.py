"""Recommandation d'autonomie (tâche 3.3).

À partir des indicateurs hebdomadaires, le module PROPOSE au parent de maintenir,
d'assouplir ou de renforcer l'encadrement. Le parent décide : le résultat a le statut
« proposition » et `decision_par` vaut « parent ».

Les seuils ci-dessous sont PROVISOIRES : à valider avec l'équipe et, si possible,
avec des parents. Ils sont regroupés ici pour être changés en un seul endroit.
"""
import pandas as pd

from .indicateurs import tendance

MIN_SEMAINES = 3            # en dessous, on ne recommande rien (imposé par le schéma)
ASSOUPLIR_TAUX = 80         # % de tâches terminées
ASSOUPLIR_SESSIONS = 75     # % de sessions menées à terme
ASSOUPLIR_REPORTS = 1.5     # reports par semaine, au plus
RENFORCER_TAUX = 50         # en dessous de ce % : renforcer
RENFORCER_TAUX_BAISSE = 65  # en dessous de ce % ET en baisse : renforcer
RENFORCER_REPORTS = 3       # reports par semaine, à partir de là : renforcer


class DonneesInsuffisantes(ValueError):
    pass


def recommander_autonomie(par_semaine):
    """`par_semaine` : tableau de `indicateurs_par_semaine` (DataFrame ou liste de dicts)."""
    df = par_semaine if isinstance(par_semaine, pd.DataFrame) else pd.DataFrame(par_semaine)
    utiles = df.dropna(subset=["taches_terminees_pct", "sessions_menees_a_terme_pct"])
    n = len(utiles)
    if n < MIN_SEMAINES:
        raise DonneesInsuffisantes(
            f"{n} semaine(s) exploitable(s) : il en faut au moins {MIN_SEMAINES} pour proposer quoi que ce soit.")

    taux = round(float(utiles["taches_terminees_pct"].mean()), 1)
    sessions = round(float(utiles["sessions_menees_a_terme_pct"].mean()), 1)
    reports = round(float(utiles["reports_nombre"].mean()), 1)
    t_taux = tendance(utiles["taches_terminees_pct"])
    recent = float(utiles["taches_terminees_pct"].tail(n // 2).mean())  # moitié la plus récente
    t_sessions = tendance(utiles["sessions_menees_a_terme_pct"])
    t_reports = {"hausse": "hausse", "baisse": "baisse", "stable": "stable"}[
        tendance(utiles["reports_nombre"], seuil=0.5)]

    raisons, hypotheses = [], ["Les semaines observées sont représentatives de la période."]
    if (taux < RENFORCER_TAUX or reports >= RENFORCER_REPORTS
            or (taux < RENFORCER_TAUX_BAISSE and t_taux == "baisse")):
        reco = "renforcer"
        if taux < RENFORCER_TAUX or taux < RENFORCER_TAUX_BAISSE:
            raisons.append(f"Seulement {taux:g} % des tâches sont terminées sur {n} semaines.")
        if reports >= RENFORCER_REPORTS:
            raisons.append(f"Les reports sont fréquents : {reports:g} par semaine en moyenne.")
        if t_taux == "baisse":
            raisons.append("Le taux de tâches terminées est en baisse.")
        hypotheses.append("Un faible taux peut venir d'une charge trop élevée et non d'un manque "
                          "d'effort : à vérifier avant de renforcer l'encadrement.")
    elif (taux >= ASSOUPLIR_TAUX and sessions >= ASSOUPLIR_SESSIONS
          and reports <= ASSOUPLIR_REPORTS
          and not (t_taux == "baisse" and recent < ASSOUPLIR_TAUX)):
        reco = "assouplir"
        raisons.append(f"{taux:g} % des tâches sont terminées sur {n} semaines"
                       + (", en progression." if t_taux == "hausse" else "."))
        raisons.append(f"{sessions:g} % des sessions sont menées à terme, avec {reports:g} report(s) par semaine.")
    else:
        reco = "maintenir"
        raisons.append(f"Les résultats sont intermédiaires : {taux:g} % de tâches terminées, "
                       f"{sessions:g} % de sessions menées à terme.")
        raisons.append(f"{reports:g} report(s) par semaine en moyenne : rien ne justifie de changer le cadre.")

    return {"statut": "proposition", "decision_par": "parent", "recommandation": reco,
            "periode_semaines": int(n),
            "indicateurs": [
                {"nom": "taux de tâches terminées", "valeur": taux, "tendance": t_taux},
                {"nom": "sessions menées à terme", "valeur": sessions, "tendance": t_sessions},
                {"nom": "reports par semaine", "valeur": reports, "tendance": t_reports}],
            "raisons": raisons, "hypotheses": hypotheses}
