from src.garde_fous import controler_sortie
from src.replanification import replanifier
from src.validation import valider

MAINTENANT = "2026-11-17T09:00"
TACHES = [
    {"id": "T1", "titre": "Exercices", "priorite": "haute", "echeance": "2026-11-20", "statut": "a_faire", "depend_de": []},
    {"id": "T2", "titre": "Résumé", "priorite": "moyenne", "statut": "a_faire", "depend_de": ["T1"]},
]
DISPO = [{"debut": f"2026-11-{j}T17:00", "fin": f"2026-11-{j}T20:00"} for j in (17, 18, 19)]


def sess(id_, tache, debut, fin, statut, **kw):
    return {"id": id_, "tache_id": tache, "debut": debut, "fin": fin, "statut": statut, **kw}


def test_session_manquee_replanifiee():
    s = [sess("S1", "T1", "2026-11-16T17:00", "2026-11-16T18:30", "manquee")]
    r = replanifier(TACHES, s, DISPO, MAINTENANT)["replanification"]
    assert r["statut"] == "en_attente_de_validation"
    p = r["propositions"][0]
    assert p["tache_id"] == "T1" and p["ancien_creneau"]["debut"] == "2026-11-16T17:00"
    assert p["nouveau_creneau"]["debut"] >= MAINTENANT
    assert valider(r, "replanification") == [] and controler_sortie(r) == []


def test_rien_a_replanifier():
    s = [sess("S1", "T1", "2026-11-16T17:00", "2026-11-16T18:30", "terminee")]
    res = replanifier(TACHES, s, DISPO, MAINTENANT)
    assert res["replanification"] is None and "Aucune" in res["message"]


def test_session_interrompue_ne_replanifie_que_le_reste():
    s = [sess("S1", "T1", "2026-11-16T17:00", "2026-11-16T18:30", "interrompue",
              duree_prevue_min=90, duree_reelle_min=60)]
    p = replanifier(TACHES, s, DISPO, MAINTENANT)["replanification"]["propositions"][0]
    debut, fin = p["nouveau_creneau"]["debut"], p["nouveau_creneau"]["fin"]
    assert (int(fin[11:13]) * 60 + int(fin[14:])) - (int(debut[11:13]) * 60 + int(debut[14:])) == 30


def test_les_sessions_futures_ne_sont_pas_deplacees_ni_chevauchees():
    s = [sess("S1", "T1", "2026-11-16T17:00", "2026-11-16T18:30", "manquee"),
         sess("S2", "T2", "2026-11-17T17:00", "2026-11-17T18:00", "planifiee")]
    p = replanifier(TACHES, s, DISPO, MAINTENANT)["replanification"]["propositions"][0]
    # S2 occupe 17h-18h le 17/11 : la nouvelle session commence après la pause de 10 min
    assert p["nouveau_creneau"]["debut"] >= "2026-11-17T18:10"


def test_ordre_incoherent_signale():
    s = [sess("S1", "T1", "2026-11-16T17:00", "2026-11-16T18:30", "manquee"),
         sess("S2", "T2", "2026-11-17T17:00", "2026-11-17T18:00", "planifiee")]
    r = replanifier(TACHES, s, DISPO, MAINTENANT)["replanification"]
    assert any("dépend" in a for a in r["avertissements"])


def test_aucun_creneau_libre():
    s = [sess("S1", "T1", "2026-11-16T17:00", "2026-11-16T18:30", "manquee")]
    res = replanifier(TACHES, s, [{"debut": "2026-11-10T17:00", "fin": "2026-11-10T20:00"}], MAINTENANT)
    assert res["replanification"] is None and res["non_replanifiees"]


def test_tache_terminee_ou_abandonnee_ignoree():
    t = [dict(TACHES[0], statut="abandonnee"), TACHES[1]]
    s = [sess("S1", "T1", "2026-11-16T17:00", "2026-11-16T18:30", "manquee")]
    assert replanifier(t, s, DISPO, MAINTENANT)["replanification"] is None


def test_limite_journaliere_respectee():
    s = [sess("S1", "T1", "2026-11-16T17:00", "2026-11-16T18:30", "manquee"),
         sess("S2", "T2", "2026-11-17T10:00", "2026-11-17T15:30", "planifiee")]  # 330 min déjà le 17
    dispo = [{"debut": "2026-11-17T16:00", "fin": "2026-11-17T20:00"},
             {"debut": "2026-11-18T17:00", "fin": "2026-11-18T20:00"}]
    p = replanifier(TACHES, s, dispo, MAINTENANT)["replanification"]["propositions"]
    assert all(x["nouveau_creneau"]["debut"].startswith("2026-11-18") or
               x["nouveau_creneau"]["fin"] <= "2026-11-17T16:30" for x in p)
