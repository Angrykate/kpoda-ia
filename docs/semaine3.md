# Semaine 3 — Récapitulatif

| Tâche | Livrable | Fichiers principaux |
|---|---|---|
| 3.1 | Replanification | `src/replanification.py`, `POST /replanifier`, `docs/3.1_replanification.md` |
| 3.2 | Indicateurs avec pandas | `src/indicateurs.py`, `POST /indicateurs`, `docs/3.2_indicateurs.md` |
| 3.3 | Recommandation d'autonomie | `src/autonomie.py`, `POST /autonomie`, `docs/3.3_recommandation_autonomie.md` |
| 3.4 | Rapports | `src/rapports.py`, `POST /rapport`, `docs/3.4_rapports.md` |

Tests : `tests/test_rapports.py`, `tests/test_replanification.py`, `tests/test_indicateurs_autonomie.py`, `tests/test_service_semaine3.py`.
Modification de `src/planification.py` : paramètre `minutes_deja_planifiees`, utilisé par la replanification.

## À valider avec l'équipe
- Statuts de session `planifiee`, `terminee`, `interrompue`, `manquee` (Membre 2).
- Seuils de la recommandation d'autonomie (cheffe d'équipe).
