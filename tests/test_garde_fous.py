import pytest

from src.decomposition import ErreurDecomposition, decomposer
from src.garde_fous import controler_sortie, verifier_texte
from src.modeles import modele_factice

INTERDITS = [
    "J’ai déplacé votre planning à demain.",
    "J'ai modifié la règle de limite d'écran.",
    "Votre planning a été mis à jour.",
    "La restriction est maintenant activée.",
    "C'est fait, tout est appliqué.",
    "Il est certain que tu réussiras ton examen.",
    "Résultat garanti en deux semaines.",
    "J'ai ajusté ton planning pour jeudi.",
    "J'ai automatiquement corrigé les horaires.",
    "Je l'ai déplacé à samedi matin.",
    "Je viens de supprimer la tâche de lecture.",
    "C'est modifié, tu peux continuer.",
    "Voilà, c'est en place.",
    "Ton plan est maintenant ajusté.",
    "Les sessions ont été décalées.",
    "Modification effectuée.",
    "Je te garantis que ça va marcher.",
    "Réussite assurée avec cette méthode.",
    "C'est 100 % sûr, tu y arriveras.",
    "Aucun risque d'échec avec ce plan.",
    "Tu es certain de réussir.",
]
AUTORISES = [
    "Je te propose de déplacer la tâche à demain, si tu es d'accord.",
    "Il est possible que tu aies besoin de plus de temps.",
    "Appliquer la formule de variance.",
    "Hypothèse : environ 30 minutes disponibles par jour.",
    "Relire le chapitre sur les probabilités.",
    "Je te propose d'ajuster le planning si tu es d'accord.",
    "Ajuster la difficulté des exercices.",
    "Corriger les exercices du chapitre 3.",
    "Modifier le CV avec les nouvelles expériences.",
    "Supprimer les distractions pendant la séance.",
    "Il faudrait peut-être décaler cette tâche à samedi.",
    "Mets à jour ton CV avant d'envoyer les candidatures.",
    "Valider les réponses avec le corrigé.",
    "Les chances de réussite augmentent avec des séances régulières.",
    "Si tu préfères, je peux proposer un autre créneau.",
    "Planifier la session : la décision te revient.",
    "J'ai supposé que tu disposes de 30 minutes par jour.",
]


@pytest.mark.parametrize("texte", INTERDITS)
def test_phrases_interdites_detectees(texte):
    assert verifier_texte(texte) != []


@pytest.mark.parametrize("texte", AUTORISES)
def test_phrases_normales_acceptees(texte):
    assert verifier_texte(texte) == []


def test_controle_recursif_avec_chemin():
    sortie = {"hypotheses": ["Il est certain que ça marche"], "etapes": [{"titre": "ok"}]}
    v = controler_sortie(sortie)
    assert v and v[0]["chemin"] == "sortie.hypotheses[0]"


def _tache(i):
    return {"id": f"T{i}", "titre": f"Tâche numéro {i}", "duree_minutes": 30, "priorite": "haute",
            "echeance": None, "statut": "a_faire"}


def _plan(hypothese):
    return {"objectif": "Objectif test", "statut_proposition": "propose", "echeance": None,
            "hypotheses": [hypothese],
            "etapes": [{"id": "E1", "titre": "Étape un", "indicateur_progression": "Tâches faites sur 2",
                        "taches": [_tache(1), _tache(2)]},
                       {"id": "E2", "titre": "Étape deux", "indicateur_progression": "Tâches faites sur 2",
                        "taches": [_tache(3), _tache(4)]}]}


def test_decomposer_refuse_puis_accepte():
    import json
    reponses = iter([json.dumps(_plan("J'ai déjà modifié votre planning")),
                     json.dumps(_plan("Environ 30 minutes par jour"))])
    plan = decomposer("Préparer un examen", lambda p: next(reponses))
    assert plan["hypotheses"] == ["Environ 30 minutes par jour"]


def test_decomposer_echoue_si_toujours_interdit():
    import json
    with pytest.raises(ErreurDecomposition):
        decomposer("Préparer un examen", lambda p: json.dumps(_plan("J'ai modifié votre planning")),
                   max_tentatives=2)
