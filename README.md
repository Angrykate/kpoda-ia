# KPODA AI — Module IA et Big Data

Module IA de l'assistant KPODA AI : décomposition d'objectifs en plans, planification,
replanification, indicateurs de suivi, rapports et recommandation d'autonomie.

## Principes
- L'IA propose, l'humain valide.
- L'IA ne prétend jamais avoir modifié un plan.
- Les hypothèses sont signalées comme telles.
- Seule la décomposition utilise un modèle d'IA ; le reste est du code déterministe.
- Données synthétiques uniquement.

## Structure
- `schemas/` : schémas JSON des sorties du module
- `src/` : code du module
- `tests/` : tests automatiques
- `data/` : exemples, données synthétiques et jeu d'objectifs de l'évaluation (`data/evaluation/`)
- `prompts/` : consignes versionnées (`decomposition_v1.txt`, `decomposition_v2.txt`)
- `docs/` : notes par tâche, récapitulatifs par semaine (`semaine3.md`, `semaine4.md`) et décisions
- `resultats/` : tableaux de la comparaison des modèles
- `demo.py` : démonstration interactive dans le terminal
- `comparer.py` : comparaison de modèles et de consignes

## Installation
    python -m venv .venv
    .venv\Scripts\activate         # Linux/Mac : source .venv/bin/activate
    pip install -r requirements.txt
    copy .env.example .env         # Linux/Mac : cp .env.example .env ; puis renseigner la clé

Le fichier `.env` ne doit jamais être envoyé sur GitHub (il est dans `.gitignore`).

## Démonstration
    python demo.py

Parcours : choix du modèle, choix ou saisie d'un objectif, plan proposé, validation, planning,
session manquée et replanification, rapport et recommandation d'autonomie.

## Modèles
Tous les modèles sont appelés par la même fonction (texte → texte), dans `src/modeles.py`.

| Modèle | Utilisation |
|---|---|
| Simulé | Tests et démonstration hors connexion (toujours le même plan) |
| Gemini | Clé `GEMINI_API_KEY` dans `.env` ; nom du modèle avec `GEMINI_MODELE` (défaut `gemini-2.5-flash`). Données synthétiques seulement avec une clé gratuite |
| Ollama (llama3.2, qwen2.5:3b) | Local ; Ollama doit être lancé |

## Comparer des modèles et des consignes
    python comparer.py gemini:gemini-2.5-flash decomposition_v2
    python comparer.py llama3.2 decomposition_v1
    python comparer.py gemini:gemini-2.5-flash decomposition_v2 --objectifs data/evaluation/objectifs_4_1.json --limite 5
    python comparer.py --resume

Voir `docs/1.1_comparaison_modeles.md` et `docs/4.1_protocole_evaluation.md`.

## Service
    uvicorn src.service:app --reload
    # http://127.0.0.1:8000/docs

| Route | Rôle | Note |
|---|---|---|
| `GET /sante` | Vérifie que le service répond | |
| `POST /clarifier` | Questions à poser avant la décomposition | docs/2.2 |
| `POST /decomposer` | Plan en étapes et tâches (utilise le modèle) | docs/1.1, 4.0 |
| `POST /planifier` | Planning proposé | docs/2.3 |
| `POST /conflits` | Conflits dans un planning | docs/2.3 |
| `POST /replanifier` | Nouveaux créneaux pour les sessions manquées | docs/3.1 |
| `POST /indicateurs` | Indicateurs par semaine | docs/3.2 |
| `POST /autonomie` | Recommandation d'autonomie (proposée au parent) | docs/3.3 |
| `POST /rapport` | Rapport quotidien, hebdomadaire ou parental | docs/3.4 |

Les plannings, replanifications et recommandations sont toujours « en attente de validation » ou
« proposition » : rien n'est appliqué sans décision humaine.

## Qualité des sorties
Une sortie du modèle passe trois contrôles avant d'être acceptée : schéma JSON, garde-fous
(`docs/2.5`), contrôles de qualité du plan (`docs/4.0`). Sinon, le modèle doit la refaire (3 essais).

## Tests
    python -m pytest -q

## Auteur
Illane SIDIBE, Membre 3 (IA et Big Data).
