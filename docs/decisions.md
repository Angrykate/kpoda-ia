# Décisions

| Date | Décision | Raison |
|---|---|---|
| 2026-11-06 | Sortie de l'IA en JSON validé par schéma | Contrat clair avec les autres modules |
| 2026-11-06 | `statut_proposition` toujours « propose » | L'IA propose, l'humain valide |
| 2026-11-06 | Durée d'une tâche : 5 à 480 minutes | Éviter les tâches irréalistes |
| 2026-11-06 | Modèle appelé via une fonction texte → texte | Changer de modèle sans toucher au reste |
| 2026-11-06 | Échéance à `null` si inconnue | Ne pas inventer de dates |
| 2026-12-08 | Consigne v2 par défaut (`decomposition_v2.txt`) | Mesurée : 3 plans valides du premier coup sur Gemini, sans « X » ni achat non demandé. La v1 reste disponible pour comparer ; la v3 est expérimentale |
| 2026-12-08 | Dialogue : le code tient l'historique, plafonne à 4 questions et garde des questions par règles en secours | Le modèle n'a pas de mémoire ; le module doit marcher hors connexion |
| 2026-12-08 | Aucune demande de modification du plan n'est confiée au modèle | L'assistant n'affirme jamais avoir modifié un plan : seul l'humain modifie (`src/edition_plan.py`) |
| 2026-12-08 | Un seul client pour les services compatibles OpenAI (Groq, OpenRouter, OpenAI, OVH) | Changer de fournisseur = changer l'adresse, la clé et le nom du modèle |

## À valider avec les Membres 1 et 2 (au plus tard à J5)
- Noms des champs communs (statuts des tâches : `a_faire`, `en_cours`, `terminee`, `abandonnee`).
- Format des dates (AAAA-MM-JJ) et des durées (minutes).
- Identifiants : texte `E1`/`T1`, ou numériques côté base de données.
