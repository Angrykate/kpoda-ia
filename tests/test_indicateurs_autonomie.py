import pandas as pd
import pytest

from src.autonomie import DonneesInsuffisantes, recommander_autonomie
from src.garde_fous import controler_sortie
from src.indicateurs import indicateurs_par_semaine, indicateurs_periode, tendance
from src.validation import valider

TACHES = [{"id": "A", "echeance": "2026-11-10", "statut": "terminee"},
          {"id": "B", "echeance": "2026-11-11", "statut": "a_faire"},
          {"id": "C", "echeance": "2026-11-12", "statut": "terminee"},
          {"id": "D", "echeance": "2026-11-20", "statut": "a_faire"}]
SESSIONS = [{"debut": "2026-11-10T17:00", "statut": "terminee"},
            {"debut": "2026-11-11T17:00", "statut": "interrompue"},
            {"debut": "2026-11-12T17:00", "statut": "manquee"},
            {"debut": "2026-11-12T19:00", "statut": "terminee"},
            {"debut": "2026-11-13T17:00", "statut": "planifiee"}]
REPORTS = [{"ancienne_date": "2026-11-11"}, {"ancienne_date": "2026-11-25"}]


def test_indicateurs_periode():
    r = indicateurs_periode(TACHES, SESSIONS, REPORTS, "2026-11-09", "2026-11-15")
    assert r == {"taches_terminees_pct": 66.7, "sessions_menees_a_terme_pct": 50.0, "reports_nombre": 1}


def test_periode_vide_donne_une_valeur_absente_et_non_zero():
    r = indicateurs_periode(TACHES, SESSIONS, REPORTS, "2026-01-01", "2026-01-07")
    assert r["taches_terminees_pct"] is None and r["sessions_menees_a_terme_pct"] is None
    assert r["reports_nombre"] == 0


def test_par_semaine_accepte_dataframes_et_listes():
    a = indicateurs_par_semaine(TACHES, SESSIONS, REPORTS, "2026-11-09", 2)
    b = indicateurs_par_semaine(pd.DataFrame(TACHES), pd.DataFrame(SESSIONS), pd.DataFrame(REPORTS), "2026-11-09", 2)
    assert a.equals(b) and list(a["semaine"]) == [1, 2]


def test_donnees_vides_ne_plantent_pas():
    df = indicateurs_par_semaine([], [], [], "2026-11-09", 3)
    assert len(df) == 3 and df["taches_terminees_pct"].isna().all()


def test_tendance():
    assert tendance([50, 50, 70, 70]) == "hausse"
    assert tendance([70, 70, 50, 50]) == "baisse"
    assert tendance([60, 62, 61, 60]) == "stable"
    assert tendance([60]) == "stable"


def semaines(taux, sessions, reports):
    return pd.DataFrame({"taches_terminees_pct": taux, "sessions_menees_a_terme_pct": sessions,
                         "reports_nombre": reports})


def test_assouplir():
    r = recommander_autonomie(semaines([85, 90, 92, 95], [80, 85, 90, 90], [1, 1, 0, 0]))
    assert r["recommandation"] == "assouplir" and r["decision_par"] == "parent" and r["statut"] == "proposition"
    assert valider(r, "recommandation_autonomie") == [] and controler_sortie(r) == []


def test_renforcer_et_hypothese_sur_la_charge():
    r = recommander_autonomie(semaines([40, 45, 50], [40, 40, 45], [3, 4, 3]))
    assert r["recommandation"] == "renforcer"
    assert any("charge" in h for h in r["hypotheses"])
    assert valider(r, "recommandation_autonomie") == []


def test_maintenir():
    r = recommander_autonomie(semaines([70, 72, 71], [65, 70, 68], [1, 2, 1]))
    assert r["recommandation"] == "maintenir" and valider(r, "recommandation_autonomie") == []


def test_une_mauvaise_semaine_isolee_n_empeche_pas_d_assouplir():
    r = recommander_autonomie(semaines([100, 100, 100, 100, 75, 100], [100, 100, 100, 100, 75, 100], [0] * 6))
    assert r["recommandation"] == "assouplir"


def test_moins_de_trois_semaines_refuse():
    with pytest.raises(DonneesInsuffisantes):
        recommander_autonomie(semaines([90, 90], [90, 90], [0, 0]))


def test_semaines_sans_mesure_ne_comptent_pas():
    df = semaines([90, None, 90, 90], [90, None, 90, 90], [0, 0, 0, 0])
    assert recommander_autonomie(df)["periode_semaines"] == 3


def test_profils_synthetiques():
    d = "data/synthetique/"
    t, s, r, u = (pd.read_csv(d + f + ".csv") for f in ("taches", "sessions", "reports", "utilisateurs"))
    attendu = {"regulier": "assouplir", "irregulier": "maintenir", "surcharge": "renforcer"}
    for _, ligne in u.iterrows():
        def f(x):
            return x[x.utilisateur_id == ligne.id]
        reco = recommander_autonomie(indicateurs_par_semaine(f(t), f(s), f(r), ligne.date_debut, 6))
        assert reco["recommandation"] == attendu[ligne.profil], ligne.id
