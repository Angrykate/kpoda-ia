"""Replanification (tâche 3.1).

Quand des sessions prévues n'ont pas été menées à terme (statut « manquee » ou
« interrompue »), le module propose de nouveaux créneaux pour le travail restant.

Principes :
  - la proposition est calculée par les règles du planificateur (tâche 2.3), pas par le modèle ;
  - les sessions déjà prévues dans le futur ne sont jamais déplacées : on cherche
    uniquement dans les créneaux restés libres, en respectant la pause et la limite journalière ;
  - le résultat a toujours le statut « en_attente_de_validation » : rien n'est appliqué
    sans validation de l'utilisateur.
"""
from datetime import datetime, timedelta

from .planification import planifier

STATUTS_A_REPLANIFIER = ("manquee", "interrompue")
STATUTS_TACHE_CLOSE = ("terminee", "abandonnee")


def _dt(texte):
    return datetime.fromisoformat(texte)


def _minutes(debut, fin):
    return int((_dt(fin) - _dt(debut)).total_seconds() // 60)


def _fmt(dt):
    return f"{dt:%d/%m} à {dt.hour} h {dt.minute:02d}"


def _reste_session(s):
    """Minutes de travail à refaire pour une session manquée ou interrompue."""
    prevu = s.get("duree_prevue_min") or _minutes(s["debut"], s["fin"])
    if s.get("statut") == "interrompue":
        prevu -= int(s.get("duree_reelle_min") or 0)
    return max(int(prevu), 0)


def _retirer_occupation(creneaux, occupees, marge):
    """Retire des créneaux les plages déjà occupées (avec `marge` minutes de pause autour)."""
    libres = [[_dt(c["debut"]), _dt(c["fin"])] for c in creneaux]
    for debut_o, fin_o in occupees:
        debut_o, fin_o = debut_o - timedelta(minutes=marge), fin_o + timedelta(minutes=marge)
        suivants = []
        for d, f in libres:
            if fin_o <= d or debut_o >= f:
                suivants.append([d, f])
                continue
            if d < debut_o:
                suivants.append([d, debut_o])
            if fin_o < f:
                suivants.append([fin_o, f])
        libres = suivants
    return [{"debut": d.isoformat(timespec="minutes"), "fin": f.isoformat(timespec="minutes")}
            for d, f in sorted(libres) if f > d]


def replanifier(taches, sessions, disponibilites, maintenant, session_max=90, pause=10,
                max_minutes_jour=360, bloc_min=15):
    """Propose de nouveaux créneaux pour les sessions manquées ou interrompues.

    `taches` : tâches du plan (id, titre, priorite, echeance, statut, depend_de).
    `sessions` : sessions existantes (id, tache_id, debut, fin, statut, et si possible
    duree_prevue_min / duree_reelle_min). Statuts : planifiee, terminee, interrompue, manquee.
    `disponibilites` : créneaux libres de l'utilisateur ({"debut", "fin"}).
    `maintenant` : date et heure courantes (texte ISO) ; on ne replanifie rien avant.

    Retourne {"replanification": objet conforme au schéma ou None,
              "non_replanifiees": [...], "message": texte}.
    """
    t_par_id = {t["id"]: t for t in taches}
    now = _dt(maintenant)
    ouvertes = {t["id"] for t in taches if t.get("statut", "a_faire") not in STATUTS_TACHE_CLOSE}

    # 1. Sessions à refaire : passées, manquées ou interrompues, tâche encore ouverte.
    ratees = [s for s in sessions
              if s.get("statut") in STATUTS_A_REPLANIFIER and _dt(s["fin"]) <= now
              and s["tache_id"] in ouvertes and _reste_session(s) > 0]
    if not ratees:
        return {"replanification": None, "non_replanifiees": [],
                "message": "Aucune session manquée ou interrompue à replanifier."}
    ratees.sort(key=lambda s: s["debut"])

    reste, anciennes = {}, {}
    for s in ratees:
        reste[s["tache_id"]] = reste.get(s["tache_id"], 0) + _reste_session(s)
        anciennes.setdefault(s["tache_id"], []).append(s)

    # 2. Ce qui est déjà prévu dans le futur reste en place.
    futures = [s for s in sessions if s.get("statut") in (None, "planifiee")
               and _dt(s["fin"]) > now]
    deja = {}
    for s in futures:
        j = _dt(s["debut"]).date()
        deja[j] = deja.get(j, 0) + _minutes(s["debut"], s["fin"])
    occupees = [(_dt(s["debut"]), _dt(s["fin"])) for s in futures]

    # 3. Créneaux libres à partir de maintenant, hors sessions déjà prévues.
    futurs = []
    for c in disponibilites:
        d, f = max(_dt(c["debut"]), now), _dt(c["fin"])
        if f > d:
            futurs.append({"debut": d.isoformat(timespec="minutes"), "fin": f.isoformat(timespec="minutes")})
    libres = _retirer_occupation(futurs, occupees, pause)

    # 4. Le planificateur place le travail restant.
    a_placer = [{"id": tid, "titre": t_par_id[tid].get("titre", tid), "duree_minutes": reste[tid],
                 "priorite": t_par_id[tid].get("priorite", "moyenne"),
                 "echeance": t_par_id[tid].get("echeance"),
                 "statut": "a_faire",
                 "depend_de": [d for d in t_par_id[tid].get("depend_de", []) if d in reste]}
                for tid in reste]
    if not libres:
        planning = {"sessions": [], "non_planifiees": [
            {"tache_id": t["id"], "reste_minutes": t["duree_minutes"], "raison": "aucun créneau libre"}
            for t in a_placer], "avertissements": []}
    else:
        planning = planifier(a_placer, libres, session_max, pause, max_minutes_jour, bloc_min,
                             minutes_deja_planifiees=deja)

    # 5. Mise en forme : un ancien créneau est associé, dans l'ordre, à chaque nouvelle session.
    propositions, compteur = [], {}
    for s in planning["sessions"]:
        tid = s["tache_id"]
        i = compteur.get(tid, 0)
        compteur[tid] = i + 1
        ancien = anciennes[tid][i] if i < len(anciennes[tid]) else None
        titre = t_par_id[tid].get("titre", tid)
        debut = _dt(s["debut"])
        if ancien:
            raison = (f"La session du {_fmt(_dt(ancien['debut']))} n'a pas été menée à terme ; "
                      f"premier créneau libre : {_fmt(debut)}.")
        else:
            raison = f"Travail restant sur « {titre} » : créneau libre le {_fmt(debut)}."
        propositions.append({
            "tache_id": tid,
            "ancien_creneau": ({"debut": ancien["debut"], "fin": ancien["fin"]} if ancien else None),
            "nouveau_creneau": {"debut": s["debut"], "fin": s["fin"]},
            "raison": raison})

    avertissements = list(planning["avertissements"])
    # Une tâche qui en précède une autre, déjà prévue plus tôt, crée un ordre incohérent.
    fin_nouvelle = {}
    for s in planning["sessions"]:
        fin_nouvelle[s["tache_id"]] = max(fin_nouvelle.get(s["tache_id"], _dt(s["fin"])), _dt(s["fin"]))
    for s in futures:
        for dep in t_par_id.get(s["tache_id"], {}).get("depend_de", []):
            if dep in fin_nouvelle and _dt(s["debut"]) < fin_nouvelle[dep]:
                avertissements.append(
                    f"« {t_par_id[s['tache_id']].get('titre', s['tache_id'])} » est prévue avant la fin "
                    f"de « {t_par_id[dep].get('titre', dep)} », dont elle dépend : à revoir.")
                break
    non_repl = planning["non_planifiees"]
    for n in non_repl:
        avertissements.append(
            f"Il reste {n['reste_minutes']} minutes à replanifier pour « "
            f"{t_par_id.get(n['tache_id'], {}).get('titre', n['tache_id'])} » ({n['raison']}).")

    if not propositions:
        return {"replanification": None, "non_replanifiees": non_repl,
                "message": "Aucun créneau libre n'a pu être trouvé pour le travail restant."}

    noms = sorted({t_par_id[tid].get("titre", tid) for tid in reste})
    motif = ("Sessions non menées à terme : " + ", ".join(f"« {n} »" for n in noms) + ".")
    replan = {"statut": "en_attente_de_validation", "motif": motif,
              "propositions": propositions, "avertissements": avertissements}
    return {"replanification": replan, "non_replanifiees": non_repl,
            "message": f"{len(propositions)} nouvelle(s) session(s) proposée(s), à valider."}
