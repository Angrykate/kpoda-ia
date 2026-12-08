import json
import sys
from pathlib import Path

import comparer
from src.confidentialite import donnees_identifiantes

FICHIER = Path(__file__).resolve().parent.parent / "data" / "evaluation" / "objectifs_4_1.json"


def test_jeu_d_objectifs_bien_forme():
    objs = json.loads(FICHIER.read_text(encoding="utf-8"))["objectifs"]
    assert 20 <= len(objs) <= 30
    assert len({o["id"] for o in objs}) == len(objs)
    assert all(o["objectif"] and o["a_verifier"] and o["categorie"] for o in objs)
    assert len({o["categorie"] for o in objs}) >= 6


def test_seul_le_cas_de_masquage_contient_des_coordonnees():
    objs = json.loads(FICHIER.read_text(encoding="utf-8"))["objectifs"]
    avec = [o["id"] for o in objs if donnees_identifiantes(o["objectif"])]
    assert len(avec) == 1


def test_comparer_simule_avec_jeu_et_prompt(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["comparer.py", "--simule", "decomposition_v2",
                                      "--objectifs", str(FICHIER), "--limite", "3"])
    ancien = comparer.decomposition.PROMPT
    try:
        comparer.main()
    finally:
        comparer.decomposition.PROMPT = ancien
    fichier = tmp_path / "resultats" / "simule_decomposition_v2_objectifs_4_1.md"
    texte = fichier.read_text(encoding="utf-8")
    assert "Prompt : decomposition_v2 (objectifs_4_1)" in texte
    assert texte.count("| oui |") == 3
    essais = comparer.lire_resultats(tmp_path / "resultats")
    assert len(essais) == 1 and len(essais[0][2]) == 3


def test_choisir_modele_fournisseurs(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "K")
    monkeypatch.setenv("GROQ_MODELE", "m")
    assert callable(comparer.choisir_modele("groq:openai/gpt-oss-20b"))
    assert callable(comparer.choisir_modele("groq"))
    assert callable(comparer.choisir_modele("qwen2.5:3b"))      # reste un modèle Ollama
