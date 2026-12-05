from datetime import date

import demo
from src.modeles import ErreurModele, modele_factice


def jouer(reponses, fabrique=lambda code: modele_factice()):
    suite = iter(reponses)
    sortie = []
    demo.main(lire=lambda q: next(suite), ecrire=sortie.append, fabrique=fabrique, aujourdhui=date(2026, 12, 7))
    return "\n".join(sortie)


def test_parcours_complet_modele_simule():
    # modèle simulé, objectif proposé n°1, plan validé, session manquée, suivi profil 3, fin
    texte = jouer(["1", "1", "o", "o", "o", "3", "n"])
    for attendu in ("Plan proposé", "Planning proposé", "n'a pas eu lieu", "nouvelle(s) session(s) proposée(s)",
                    "Rapport parental", "Recommandation d'autonomie", "Fin de la démonstration"):
        assert attendu in texte


def test_plan_refuse_rien_n_est_applique():
    texte = jouer(["1", "2", "n", "n", "n"])
    assert "Plan refusé" in texte and "Planning proposé" not in texte


def test_objectif_libre_et_reponse_invalide():
    texte = jouer(["x", "1", "7", "ab", "Apprendre le piano", "n", "n", "n"])
    assert "Réponse attendue" in texte and "Apprendre le piano" in texte


def test_modele_indisponible_on_redemande():
    def fabrique(code):
        if code == "gemini":
            raise ErreurModele("clé introuvable")
        return modele_factice()
    texte = jouer(["2", "1", "1", "n", "n", "n"], fabrique)
    assert "Modèle indisponible : clé introuvable" in texte and "Plan proposé" in texte


def test_echec_du_modele_ne_plante_pas():
    texte = jouer(["1", "1", "n", "n"], lambda code: (lambda prompt: "pas du json"))
    assert "Pas de plan" in texte


def test_ctrl_c_termine_proprement():
    def lire(q):
        raise KeyboardInterrupt
    sortie = []
    demo.main(lire=lire, ecrire=sortie.append)
    assert "Fin de la démonstration." in sortie[-1]
