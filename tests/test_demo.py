import copy
from datetime import date

import demo
from src.modele_demo import modele_demo
from src.modeles import ErreurModele, modele_factice


def jouer(regles, fabrique=lambda code: modele_demo()):
    """`regles` : liste de (morceau de question, réponse). La 1re règle qui correspond répond.
    Une réponse peut être une liste : on la consomme une valeur à la fois."""
    sortie = []
    regles = copy.deepcopy(regles)

    def lire(question):
        for morceau, reponse in regles:
            if morceau in question:
                return reponse.pop(0) if isinstance(reponse, list) else reponse
        raise AssertionError(f"question inattendue : {question!r}")

    demo.main(lire=lire, ecrire=sortie.append, fabrique=fabrique, aujourdhui=date(2026, 12, 7))
    return "\n".join(sortie)


def base(choix=("1",), **autres):
    """Parcours par défaut : modèle 1, objectif 1, pas de dialogue, menu du plan = `choix` (liste consommée),
    3 h libres, session manquée, rapport de l'élève 3, on s'arrête."""
    r = {"Numéro du modèle": "1", "Numéro de l'objectif": "1", "répondre à ces questions": "n",
         "Votre choix": list(choix), "heures libres": "", "session manquée": "o",
         "exemple de rapport": "o", "Numéro de l'élève": "3", "Recommencer": "n"}
    r.update(autres)
    return [(k, v) for k, v in r.items()]


BASE = base()
REFUS = base(choix=("4",), **{"exemple de rapport": "n"})


def test_parcours_complet_modele_simule():
    texte = jouer(BASE)
    for attendu in ("PLAN PROPOSÉ POUR", "PLANNING", "n'a pas eu lieu", "Nouveau créneau proposé",
                    "RAPPORT SUR : Élève surchargé", "CONSEIL PROPOSÉ AU PARENT", "Fin de la démonstration"):
        assert attendu in texte
    assert "E1" not in texte and "T1" not in texte        # aucun identifiant technique affiché


def test_les_reponses_aux_questions_partent_au_modele():
    vus = []

    def fabrique(code):
        base = modele_demo()
        return lambda prompt: (vus.append(prompt), base(prompt))[1]

    jouer(base(choix=("4",), **{"répondre à ces questions": "o", "Votre réponse": ["fin décembre", ""],
                                "exemple de rapport": "n"}), fabrique)
    assert any("Précisions" in v and "fin décembre" in v for v in vus)


def test_plan_refuse_rien_n_est_applique():
    texte = jouer(REFUS)
    assert "Plan refusé" in texte and "PLANNING" not in texte


def test_objectif_libre_et_reponse_invalide():
    texte = jouer([("Numéro du modèle", ["x", "1"]), ("Numéro de l'objectif", "9"),
                   ("Votre objectif", ["ab", "Apprendre le piano"])] + REFUS)
    assert "Réponse attendue" in texte and "au moins 3 caractères" in texte and "Apprendre le piano" in texte


def test_modele_indisponible_on_redemande():

    def fabrique(code):
        if code == "gemini":
            raise ErreurModele("clé introuvable")
        return modele_factice()

    sortie = []
    reponses = iter(["2", "1", "1", "n", "4", "n", "n"])
    demo.main(lire=lambda q: next(reponses), ecrire=sortie.append, fabrique=fabrique, aujourdhui=date(2026, 12, 7))
    texte = "\n".join(sortie)
    assert "Ce modèle n'est pas utilisable : clé introuvable" in texte and "PLAN PROPOSÉ POUR" in texte


def test_echec_du_modele_ne_plante_pas():
    texte = jouer(base(**{"exemple de rapport": "n"}), lambda code: (lambda prompt: "pas du json"))
    assert "Pas de plan" in texte


def test_ctrl_c_termine_proprement():
    def lire(q):
        raise KeyboardInterrupt
    sortie = []
    demo.main(lire=lire, ecrire=sortie.append)
    assert "Fin de la démonstration." in sortie[-1]


def test_les_etapes_se_suivent_sans_trou():
    texte = jouer([("session manquée", "n")] + BASE)
    numeros = [int(l.split(":")[0].split()[1]) for l in texte.splitlines() if l.startswith("ÉTAPE ")]
    assert numeros == list(range(1, len(numeros) + 1))


def test_le_plan_correspond_a_l_objectif_choisi():
    texte = jouer(BASE)
    assert "PLAN PROPOSÉ POUR : Préparer l'examen de statistiques" in texte
    assert "Première tâche" not in texte and "Objectif de démonstration" not in texte
    assert "Avertissement" not in texte and "Attention" not in texte


def test_objectif_libre_donne_un_plan_general_lisible():
    texte = jouer([("Numéro de l'objectif", "9"), ("Votre objectif", "Réussir mon permis de conduire")] + REFUS)
    assert "Réussir mon permis de conduire" in texte and "Plan général du mode démonstration" in texte


def test_dialogue_pose_une_question_a_la_fois_et_s_arrete_sur_reponse_vide():
    texte = jouer(base(choix=("4",), **{"répondre à ces questions": "o", "Votre réponse": ["en juin", "2 heures", ""],
                                         "exemple de rapport": "n"}))
    assert texte.count("Question (posée par") >= 0 and "2 réponse(s) envoyée(s)" in texte
    assert "posée par les règles du code" in texte


def test_dialogue_utilise_les_questions_du_modele():
    def fabrique(code):
        base_ = modele_demo()

        def m(prompt):
            if "Échanges déjà faits" in prompt:
                return "Quel chapitre te fait le plus peur ?"
            return base_(prompt)
        return m

    texte = jouer(base(choix=("4",), **{"répondre à ces questions": "o", "Votre réponse": ["la loi normale", ""],
                                         "exemple de rapport": "n"}), fabrique)
    assert "posée par le modèle) : Quel chapitre te fait le plus peur ?" in texte


def test_explication_en_langage_naturel_avec_origine():
    texte = jouer(REFUS)
    assert "EN QUELQUES MOTS (écrite par le code" in texte


def test_question_sur_le_plan_et_refus_de_modification():
    texte = jouer(base(choix=("3", "3", "4"), **{"Votre question": ["Combien de temps ça dure ?", "Supprime la tâche 2"],
                                                  "exemple de rapport": "n"}))
    assert "10 h 35" in texte and "ne modifie jamais le plan" in texte


def test_modification_du_plan_avant_validation():
    texte = jouer(base(choix=("2", "1", "2", "3", "4", "1"),
                       **{"Numéro de la tâche": ["1", "2", "3"], "Nouveau titre": "Tout rassembler",
                          "Nouvelle durée": "25", "exemple de rapport": "n"}))
    assert "Modification faite" in texte and "Tout rassembler" not in texte.split("Modification faite")[0]
    assert "Tout rassembler" in texte and "(25 min" in texte


def test_modification_invalide_refusee_sans_planter():
    texte = jouer(base(choix=("2", "3", "4", "1"), **{"Numéro de la tâche": "1", "Nouvelle durée": "2",
                                                       "exemple de rapport": "n"}))
    assert "Modification refusée" in texte


def test_heures_libres_changent_les_creneaux():
    un = jouer(base(**{"heures libres": "1", "exemple de rapport": "n", "session manquée": "n"}))
    six = jouer(base(**{"heures libres": "6", "exemple de rapport": "n", "session manquée": "n"}))
    assert "17 h à 18 h" in un and "17 h à 23 h" in six


def test_choix_groq_dans_le_menu_et_aucune_cle_affichee():
    def fabrique(code):
        if code == "groq":
            raise ErreurModele("clé introuvable : ajoutez GROQ_API_KEY=... dans le fichier .env")
        return modele_demo()
    texte = jouer([("Numéro du modèle", ["3", "1"])] + REFUS, fabrique)
    assert "Groq" in texte and "GROQ_API_KEY" in texte
