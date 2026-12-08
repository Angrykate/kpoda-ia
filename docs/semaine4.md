# Semaine 4 — Préparation

| Sujet | Livrable | Fichiers |
|---|---|---|
| Consigne améliorée | Prompt v2 | `prompts/decomposition_v2.txt` |
| Contrôles de qualité | Refus et avertissements | `src/controles_plan.py`, `docs/4.0_controles_plan_et_prompt_v2.md` |
| Garde-fous | Variantes ajoutées | `src/garde_fous.py`, `docs/2.5_garde_fous.md` |
| 3.4 | Rapports | `src/rapports.py`, `POST /rapport`, `docs/3.4_rapports.md` |
| Appels Gemini | Attente et nouvel essai (429, 503) | `src/modeles.py` |
| 4.1 | Jeu de 28 objectifs et protocole | `data/evaluation/objectifs_4_1.json`, `docs/4.1_protocole_evaluation.md` |

## À faire avec une clé
1. `python comparer.py gemini:<modèle> decomposition_v2` : comparer à la v1 sur les 3 objectifs.
2. Si la v2 est meilleure : en faire la consigne par défaut (`PROMPT`) et le noter dans `docs/decisions.md`.
3. Lancer l'évaluation 4.1 sur les modèles retenus.

## À valider
- `null` accepté pour les pourcentages du rapport (Membre 2).
- Seuils des contrôles (au moins 2 étapes et 4 tâches).

## Ajouts du 8 décembre
- Contrôle de cohérence des indicateurs ; consigne v2 par défaut ; consigne v3 expérimentale.
- Tâches chronométrées planifiées d'une traite quand un créneau assez long existe.
- Assistant conversationnel : dialogue, présentation du plan, questions sur le plan (docs/5.1).
- Modification du plan avant validation (`src/edition_plan.py`).
- Client compatible OpenAI : Groq, OpenRouter, OpenAI, OVH (à essayer avec de vraies clés).
- Démonstration : 8 objectifs, dialogue, explication, modification, heures libres, avertissements de replanification.
