"""Modèle de démonstration : il ne réfléchit pas, il renvoie un plan écrit à l'avance.

Sert à montrer le fonctionnement du module hors connexion et sans clé. Les 6 objectifs proposés par
`demo.py` ont chacun un vrai plan écrit à la main. Pour un autre objectif, il renvoie un plan général
construit autour du texte saisi, en le disant dans les hypothèses. Ce n'est pas une IA : pour voir
un vrai modèle, utiliser Gemini ou un modèle local (Ollama).
"""
import json
import unicodedata

from .modeles import ErreurModele

MARQUEUR = "Objectif de l'utilisateur :"


def _norm(texte):
    texte = unicodedata.normalize("NFKD", texte.replace("’", "'").lower())
    return "".join(c for c in texte if not unicodedata.combining(c)).strip()


def _plan(objectif, hypotheses, etapes):
    """etapes : [(titre, intitulé de l'indicateur, [(titre, minutes, priorité, [numéros de tâches avant])])]."""
    n, sortie = 0, []
    for i, (titre, indicateur, taches) in enumerate(etapes, 1):
        liste = []
        for t_titre, minutes, priorite, avant in taches:
            n += 1
            liste.append({"id": f"T{n}", "titre": t_titre, "duree_minutes": minutes, "priorite": priorite,
                          "echeance": None, "statut": "a_faire", "depend_de": [f"T{a}" for a in avant]})
        sortie.append({"id": f"E{i}", "titre": titre, "indicateur_progression": f"{indicateur} sur {len(liste)}",
                       "taches": liste})
    return {"objectif": objectif, "statut_proposition": "propose", "echeance": None,
            "hypotheses": hypotheses, "etapes": sortie}


def _plans():
    p = {}
    p["Préparer l'examen de statistiques"] = _plan(
        "Préparer l'examen de statistiques",
        ["Tu as déjà les cours, les TD et d'anciens sujets", "Une séance de travail dure environ 1 heure, plusieurs fois par semaine"],
        [("Faire le point avant de réviser", "Tâches de préparation terminées", [
            ("Rassembler les cours, les TD et d'anciens sujets", 20, "haute", []),
            ("Lister les chapitres au programme", 15, "haute", [1]),
            ("Repérer les 3 chapitres les moins bien compris", 30, "haute", [2])]),
         ("Réviser les chapitres un par un", "Tâches de révision terminées", [
            ("Relire le premier chapitre difficile et écrire une fiche d'une page", 60, "haute", [3]),
            ("Refaire les exercices de ce chapitre sans regarder la correction", 60, "haute", [4]),
            ("Relire le deuxième chapitre difficile et écrire sa fiche", 60, "moyenne", [4]),
            ("Refaire les exercices du deuxième chapitre", 60, "moyenne", [6]),
            ("Reprendre le troisième chapitre difficile avec sa fiche", 60, "moyenne", [7])]),
         ("S'entraîner comme le jour de l'examen", "Tâches d'entraînement terminées", [
            ("Faire un ancien sujet en temps limité", 120, "haute", [5, 7, 8]),
            ("Corriger le sujet et noter chaque erreur", 60, "haute", [9]),
            ("Refaire les exercices ratés", 45, "haute", [10]),
            ("Parcourir toutes les fiches la veille de l'examen", 45, "moyenne", [11])])])
    p["Trouver un stage de deux mois"] = _plan(
        "Trouver un stage de deux mois",
        ["Tu cherches un stage dans ton domaine d'études", "Tu peux consacrer 1 à 2 heures par jour à cette recherche"],
        [("Préparer ses documents", "Documents prêts", [
            ("Mettre à jour le CV (formation, projets, compétences)", 60, "haute", []),
            ("Écrire une lettre de motivation de base", 90, "haute", [1]),
            ("Demander à un enseignant ou à un proche de relire les deux documents", 30, "moyenne", [1, 2])]),
         ("Trouver où postuler", "Étapes de recherche terminées", [
            ("Définir le domaine et la période de stage voulus", 20, "haute", []),
            ("Lister 15 organisations qui pourraient accueillir un stagiaire", 60, "haute", [4]),
            ("Trouver le contact (e-mail ou personne) de chaque organisation", 60, "moyenne", [5])]),
         ("Postuler", "Séries de candidatures envoyées", [
            ("Envoyer 5 candidatures personnalisées", 90, "haute", [3, 6]),
            ("Envoyer une deuxième série de 5 candidatures", 90, "haute", [7]),
            ("Envoyer une troisième série de 5 candidatures", 90, "moyenne", [8])]),
         ("Suivre et se préparer", "Étapes de suivi terminées", [
            ("Relancer par e-mail les organisations sans réponse après une semaine", 45, "moyenne", [8]),
            ("Préparer les réponses aux questions d'entretien", 60, "haute", [3]),
            ("S'entraîner à un entretien avec un proche", 45, "haute", [11])])])
    p["Reprendre une activité physique régulière"] = _plan(
        "Reprendre une activité physique régulière",
        ["Aucun matériel à acheter : marche et exercices au poids du corps",
         "Trois séances par semaine de 20 à 40 minutes ; en cas de problème de santé, demander l'avis d'un médecin"],
        [("Semaine 1 : reprendre doucement", "Séances de la semaine 1 faites", [
            ("Marcher d'un bon pas pendant 20 minutes (séance 1)", 20, "haute", []),
            ("Marcher 20 minutes et finir par 5 minutes d'étirements (séance 2)", 25, "haute", [1]),
            ("Faire 25 minutes de marche (séance 3)", 25, "moyenne", [2])]),
         ("Semaine 2 : allonger l'effort", "Séances de la semaine 2 faites", [
            ("Marcher 30 minutes en alternant pas normal et pas rapide (séance 1)", 30, "haute", [3]),
            ("Faire 10 minutes d'exercices au poids du corps puis 20 minutes de marche (séance 2)", 30, "haute", [4]),
            ("Faire 30 minutes de marche (séance 3)", 30, "moyenne", [5])]),
         ("Semaines 3 et 4 : installer l'habitude", "Étapes de l'habitude terminées", [
            ("Choisir 3 jours fixes dans la semaine pour bouger", 10, "haute", [6]),
            ("Semaine 3, séance 1 : 35 minutes de marche rapide", 35, "haute", [7]),
            ("Semaine 3, séance 2 : exercices au poids du corps et marche", 35, "haute", [8]),
            ("Semaine 3, séance 3 : 40 minutes de marche ou de course lente", 40, "moyenne", [9]),
            ("Dresser le bilan : noter ce qui a été facile ou difficile", 15, "moyenne", [10])])])
    p["Apprendre les bases de Python"] = _plan(
        "Apprendre les bases de Python",
        ["Tu débutes en programmation", "Une séance dure environ 1 heure, 3 à 4 fois par semaine"],
        [("Préparer son environnement", "Étapes de préparation terminées", [
            ("Installer Python et un éditeur de code", 45, "haute", []),
            ("Écrire et lancer un premier programme qui affiche un message", 20, "haute", [1])]),
         ("Apprendre les notions de base", "Notions maîtrisées", [
            ("Écrire des programmes avec des variables et des types (5 exercices)", 60, "haute", [2]),
            ("Utiliser les conditions if pour décider (5 exercices)", 60, "haute", [3]),
            ("Répéter des actions avec les boucles for et while (5 exercices)", 60, "haute", [4]),
            ("Stocker des données dans des listes et des dictionnaires (5 exercices)", 60, "moyenne", [5]),
            ("Découper un programme en fonctions (5 exercices)", 60, "moyenne", [6])]),
         ("Faire un petit projet", "Étapes du projet terminées", [
            ("Choisir un mini-projet simple (jeu de devinette, calculatrice...)", 20, "haute", [7]),
            ("Écrire la première version du mini-projet", 120, "haute", [8]),
            ("Tester le mini-projet et corriger les erreurs", 60, "haute", [9]),
            ("Relire le code et ajouter des commentaires", 30, "moyenne", [10])])])
    p["Mieux dormir en semaine"] = _plan(
        "Mieux dormir en semaine",
        ["Le but est de dormir un peu plus et de façon plus régulière ; si le problème dure, en parler à un médecin",
         "Les cours commencent à une heure fixe le matin"],
        [("Observer son sommeil", "Observations faites", [
            ("Noter chaque matin l'heure du coucher et du lever pendant 7 jours", 10, "haute", []),
            ("Repérer ce qui retarde le coucher (écran, travail, repas tardif)", 20, "haute", [1])]),
         ("Mettre en place une routine du soir", "Étapes de la routine terminées", [
            ("Choisir une heure de coucher réaliste pour les soirs de semaine", 10, "haute", [2]),
            ("Préparer ses affaires du lendemain avant le dîner", 15, "moyenne", [3]),
            ("Soirs 1 à 3 : éteindre les écrans 30 minutes avant l'heure de coucher", 30, "haute", [4]),
            ("Soirs 4 et 5 : ajouter 10 minutes de lecture ou de détente avant de dormir", 20, "moyenne", [5])]),
         ("Faire le bilan", "Étapes du bilan terminées", [
            ("Comparer l'énergie en journée avant et après la routine", 15, "moyenne", [6]),
            ("Garder ce qui marche et ajuster l'heure de coucher si besoin", 15, "haute", [7])])])
    p["Organiser l'anniversaire surprise d'un ami"] = _plan(
        "Organiser l'anniversaire surprise d'un ami",
        ["Tu organises la fête avec quelques amis", "La fête a lieu dans 3 à 4 semaines"],
        [("Décider l'essentiel", "Décisions prises", [
            ("Choisir la date en vérifiant que l'ami est libre sans lui dire pourquoi", 20, "haute", []),
            ("Fixer le budget total avec les personnes qui participent", 20, "haute", [1]),
            ("Choisir le lieu et demander l'autorisation ou le réserver", 45, "haute", [2])]),
         ("Inviter et préparer", "Préparatifs terminés", [
            ("Faire la liste des invités", 15, "haute", [1]),
            ("Envoyer les invitations en demandant de garder le secret", 30, "haute", [3, 4]),
            ("Choisir le gâteau et les boissons et répartir qui apporte quoi", 40, "moyenne", [2]),
            ("Choisir ou fabriquer un cadeau", 60, "moyenne", [2])]),
         ("Le jour de la fête", "Étapes du jour J terminées", [
            ("Rappeler à tous l'heure d'arrivée et le secret deux jours avant", 15, "haute", [5]),
            ("Décorer le lieu avant l'arrivée de l'ami", 60, "moyenne", [8]),
            ("Accueillir les invités et préparer la surprise", 30, "haute", [9]),
            ("Remercier les participants après la fête", 15, "basse", [10])])])
    p["Faire mes devoirs régulièrement"] = _plan(
        "Faire mes devoirs régulièrement",
        ["Tu as des devoirs presque tous les jours d'école", "Une séance de devoirs dure 45 minutes à 1 heure"],
        [("Préparer sa routine", "Tâches de préparation terminées", [
            ("Choisir un endroit calme et une heure fixe pour les devoirs", 15, "haute", []),
            ("Noter les devoirs de la semaine dans un cahier ou un agenda", 15, "haute", [1]),
            ("Ranger le bureau et préparer le matériel pour la première séance", 10, "moyenne", [1])]),
         ("Tenir la routine pendant deux semaines", "Séances de devoirs terminées", [
            ("Séance 1 de la semaine 1 : faire les devoirs les plus difficiles d'abord", 45, "haute", [2, 3]),
            ("Séance 2 de la semaine 1 : terminer les devoirs et relire la leçon du jour", 45, "haute", [4]),
            ("Séance 1 de la semaine 2 : commencer par un petit résumé de ce qui a été vu", 45, "moyenne", [5]),
            ("Séance 2 de la semaine 2 : préparer les affaires du lendemain après les devoirs", 45, "moyenne", [6])]),
         ("Faire le point", "Étapes du bilan terminées", [
            ("Compter les séances faites sur les deux semaines", 10, "haute", [7]),
            ("Demander à un adulte ou à un enseignant ce qui peut être amélioré", 15, "moyenne", [8])])])
    p["Lire un livre de 200 pages en un mois"] = _plan(
        "Lire un livre de 200 pages en un mois",
        ["Le livre est déjà choisi", "Environ 10 pages par jour suffisent pour finir en un mois"],
        [("Se préparer à lire", "Tâches de préparation terminées", [
            ("Choisir le moment de lecture de la journée et le lieu", 10, "haute", []),
            ("Diviser le livre en quatre parties d'environ 50 pages", 15, "haute", [1]),
            ("Parcourir la couverture et le résumé pour se donner envie", 10, "moyenne", [2])]),
         ("Lire partie par partie", "Parties lues", [
            ("Lire la première partie (pages 1 à 50)", 90, "haute", [3]),
            ("Lire la deuxième partie (pages 51 à 100)", 90, "haute", [4]),
            ("Lire la troisième partie (pages 101 à 150)", 90, "haute", [5]),
            ("Lire la quatrième partie (pages 151 à 200)", 90, "haute", [6])]),
         ("Garder une trace", "Notes écrites", [
            ("Écrire chaque semaine trois lignes sur ce qui s'est passé", 15, "moyenne", [4]),
            ("Rédiger un court avis sur le livre une fois terminé", 30, "moyenne", [7])])])
    return p


PLANS = _plans()
PAR_NOM = {_norm(k): v for k, v in PLANS.items()}


def plan_general(objectif):
    """Plan général pour un objectif libre (modèle de démonstration)."""
    obj = objectif.strip()[:80]
    return _plan(
        obj,
        ["Plan général du mode démonstration : un vrai modèle d'IA l'adapterait à cet objectif",
         "Environ 30 à 45 minutes par séance, 2 séances par semaine"],
        [("Bien comprendre l'objectif", "Étapes de départ terminées", [
            (f"Écrire en une phrase ce que « {obj} » veut dire pour moi", 15, "haute", []),
            ("Noter ce que je sais déjà faire et ce qu'il me manque", 20, "haute", [1]),
            ("Fixer une date visée et le temps disponible chaque semaine", 15, "haute", [2])]),
         ("Avancer par petites séances", "Séances terminées", [
            ("Séance 1 de la semaine 1 : faire le premier petit pas (30 minutes)", 30, "haute", [3]),
            ("Séance 2 de la semaine 1 : continuer et noter ce qui est difficile", 30, "haute", [4]),
            ("Séance 1 de la semaine 2 : s'attaquer à la partie la plus difficile", 45, "moyenne", [5]),
            ("Séance 2 de la semaine 2 : consolider ce qui a été appris", 45, "moyenne", [6])]),
         ("Faire le point", "Étapes de bilan terminées", [
            ("Comparer le résultat avec ce que j'avais écrit au départ", 20, "haute", [7]),
            ("Décider de la suite : continuer, changer de méthode ou demander de l'aide", 20, "moyenne", [8])])])


def modele_demo():
    """Retourne une fonction texte -> texte, comme les autres modèles."""
    def appeler(prompt):
        if MARQUEUR not in prompt:
            # ce modèle ne sait répondre qu'à la décomposition d'un objectif ; pour le reste,
            # l'appelant utilise ses textes de secours (construits par le code)
            raise ErreurModele("le modèle de démonstration ne répond qu'à la décomposition d'un objectif")
        objectif = prompt.rsplit(MARQUEUR, 1)[1].strip().splitlines()[0].strip()
        plan = PAR_NOM.get(_norm(objectif)) or plan_general(objectif)
        return json.dumps(plan, ensure_ascii=False)
    return appeler
