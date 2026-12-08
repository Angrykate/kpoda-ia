import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from src.modeles import ErreurModele, modele_gemini, modele_ollama


def serveur(statut, corps):
    vus = {}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            vus["chemin"] = self.path
            vus["cle"] = self.headers.get("x-goog-api-key")
            vus["corps"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(statut)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(corps).encode())

        def log_message(self, *a):
            pass

    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, vus


def test_appel_gemini_nominal():
    s, vus = serveur(200, {"candidates": [{"content": {"parts": [{"text": "{\"a\": 1}"}]}}]})
    m = modele_gemini("gemini-test", cle="CLE", url_base=f"http://127.0.0.1:{s.server_port}")
    assert m("bonjour") == '{"a": 1}'
    assert vus["chemin"] == "/models/gemini-test:generateContent"
    assert vus["cle"] == "CLE"
    assert vus["corps"]["contents"][0]["parts"][0]["text"] == "bonjour"
    s.shutdown()


@pytest.mark.parametrize("code,mot", [(429, "limite"), (403, "clé"), (404, "introuvable")])
def test_erreurs_lisibles_sans_fuite_de_cle(code, mot):
    s, _ = serveur(code, {"error": "x"})
    m = modele_gemini("gemini-test", cle="SECRET", url_base=f"http://127.0.0.1:{s.server_port}",
                      pause=lambda t: None)
    with pytest.raises(ErreurModele) as e:
        m("bonjour")
    assert mot in str(e.value) and "SECRET" not in str(e.value)
    s.shutdown()


def test_reponse_bloquee():
    s, _ = serveur(200, {"candidates": []})
    m = modele_gemini("gemini-test", cle="CLE", url_base=f"http://127.0.0.1:{s.server_port}")
    with pytest.raises(ErreurModele):
        m("bonjour")
    s.shutdown()


def test_cle_absente(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)  # ignore le vrai .env
    with pytest.raises(ErreurModele):
        modele_gemini("gemini-test")


def serveur_sequence(reponses, entetes=None):
    """Serveur qui renvoie les (statut, corps) dans l'ordre, puis répète le dernier."""
    etat = {"appels": 0}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            statut, corps = reponses[min(etat["appels"], len(reponses) - 1)]
            etat["appels"] += 1
            self.send_response(statut)
            self.send_header("Content-Type", "application/json")
            for k, v in (entetes or {}).items():
                if statut == 429:
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(json.dumps(corps).encode())

        def log_message(self, *a):
            pass

    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, etat


OK = (200, {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]})


def test_429_puis_succes_apres_attente():
    s, etat = serveur_sequence([(429, {}), OK])
    attentes = []
    m = modele_gemini("g", cle="CLE", url_base=f"http://127.0.0.1:{s.server_port}", pause=attentes.append)
    assert m("x") == "ok"
    assert etat["appels"] == 2 and attentes == [20]
    s.shutdown()


def test_retry_after_respecte_et_plafonne():
    s, _ = serveur_sequence([(429, {}), OK], entetes={"Retry-After": "7"})
    attentes = []
    m = modele_gemini("g", cle="CLE", url_base=f"http://127.0.0.1:{s.server_port}", pause=attentes.append)
    m("x")
    assert attentes == [7.0]
    s.shutdown()
    s, _ = serveur_sequence([(429, {}), OK], entetes={"Retry-After": "99999"})
    attentes = []
    modele_gemini("g", cle="CLE", url_base=f"http://127.0.0.1:{s.server_port}", pause=attentes.append)("x")
    assert attentes == [120.0]
    s.shutdown()


def test_429_abandonne_apres_les_reessais():
    s, etat = serveur_sequence([(429, {})])
    attentes = []
    m = modele_gemini("g", cle="CLE", url_base=f"http://127.0.0.1:{s.server_port}",
                      reessais=2, pause=attentes.append)
    with pytest.raises(ErreurModele) as e:
        m("x")
    assert "limite" in str(e.value)
    assert etat["appels"] == 3 and attentes == [20, 40]
    s.shutdown()


def test_503_reessaye_mais_403_jamais():
    s, etat = serveur_sequence([(503, {}), OK])
    assert modele_gemini("g", cle="CLE", url_base=f"http://127.0.0.1:{s.server_port}", pause=lambda t: None)("x") == "ok"
    s.shutdown()
    s, etat = serveur_sequence([(403, {})])
    with pytest.raises(ErreurModele):
        modele_gemini("g", cle="CLE", url_base=f"http://127.0.0.1:{s.server_port}", pause=lambda t: None)("x")
    assert etat["appels"] == 1
    s.shutdown()


def test_erreur_ollama_affiche_le_vrai_message():
    s, _ = serveur(500, {"error": "model requires more system memory (3.1 GiB) than is available (2.4 GiB)"})
    m = modele_ollama("qwen2.5:3b", url=f"http://127.0.0.1:{s.server_port}/api/generate")
    with pytest.raises(ErreurModele) as e:
        m("bonjour")
    assert "500" in str(e.value) and "more system memory" in str(e.value)
    s.shutdown()


# --- clients compatibles OpenAI ---------------------------------------------------------------
from src.modeles import FOURNISSEURS, modele_fournisseur, modele_openai


def serveur_openai(reponses):
    """Serveur qui renvoie successivement les (statut, corps, en-têtes) donnés."""
    vus = {"requetes": []}
    liste = list(reponses)

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            vus["requetes"].append({"chemin": self.path, "auth": self.headers.get("Authorization"),
                                    "corps": json.loads(self.rfile.read(int(self.headers["Content-Length"])))})
            statut, corps, entetes = liste.pop(0) if len(liste) > 1 else liste[0]
            self.send_response(statut)
            for k, v in (entetes or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(corps).encode())

        def log_message(self, *a):
            pass

    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, vus


REPONSE_OK = (200, {"choices": [{"message": {"content": "bonjour !"}}]}, None)


def test_openai_nominal_et_entetes():
    s, vus = serveur_openai([REPONSE_OK])
    m = modele_openai("mon-modele", f"http://127.0.0.1:{s.server_port}/v1/", cle="CLE")
    assert m("salut") == "bonjour !"
    r = vus["requetes"][0]
    assert r["chemin"] == "/v1/chat/completions" and r["auth"] == "Bearer CLE"
    assert r["corps"] == {"model": "mon-modele", "messages": [{"role": "user", "content": "salut"}]}
    s.shutdown()


def test_openai_cle_lue_dans_l_environnement(monkeypatch):
    monkeypatch.setenv("MA_CLE", "ENV")
    s, vus = serveur_openai([REPONSE_OK])
    modele_openai("m", f"http://127.0.0.1:{s.server_port}", "MA_CLE")("x")
    assert vus["requetes"][0]["auth"] == "Bearer ENV"
    s.shutdown()


def test_openai_cle_absente(monkeypatch):
    monkeypatch.delenv("MA_CLE", raising=False)
    with pytest.raises(ErreurModele) as e:
        modele_openai("m", "http://127.0.0.1:1", "MA_CLE")
    assert "MA_CLE" in str(e.value)


def test_openai_sans_cle_pas_d_entete():
    s, vus = serveur_openai([REPONSE_OK])
    modele_openai("m", f"http://127.0.0.1:{s.server_port}", None)("x")
    assert vus["requetes"][0]["auth"] is None
    s.shutdown()


def test_openai_reessaie_apres_429_puis_reussit():
    s, vus = serveur_openai([(429, {"error": "x"}, {"Retry-After": "7"}), REPONSE_OK])
    attentes = []
    m = modele_openai("m", f"http://127.0.0.1:{s.server_port}", cle="C", pause=attentes.append)
    assert m("x") == "bonjour !" and attentes == [7.0] and len(vus["requetes"]) == 2
    s.shutdown()


def test_openai_abandonne_apres_les_reessais():
    s, vus = serveur_openai([(503, {"error": "x"}, None)])
    m = modele_openai("m", f"http://127.0.0.1:{s.server_port}", cle="C", pause=lambda t: None, reessais=2)
    with pytest.raises(ErreurModele) as e:
        m("x")
    assert "surchargé" in str(e.value) and len(vus["requetes"]) == 3
    s.shutdown()


@pytest.mark.parametrize("code,mot", [(401, "clé"), (404, "introuvable"), (400, "refusée")])
def test_openai_erreurs_lisibles_sans_fuite_de_cle(code, mot):
    s, _ = serveur_openai([(code, {"error": "SECRET"}, None)])
    m = modele_openai("m", f"http://127.0.0.1:{s.server_port}", cle="SECRET")
    with pytest.raises(ErreurModele) as e:
        m("x")
    assert mot in str(e.value) and "SECRET" not in str(e.value)
    s.shutdown()


@pytest.mark.parametrize("corps", [{"choices": []}, {"x": 1}, {"choices": [{"message": {"content": ""}}]},
                                   {"choices": [{"message": {"content": None}}]}])
def test_openai_reponse_vide(corps):
    s, _ = serveur_openai([(200, corps, None)])
    with pytest.raises(ErreurModele):
        modele_openai("m", f"http://127.0.0.1:{s.server_port}", cle="C")("x")
    s.shutdown()


def test_openai_serveur_absent():
    with pytest.raises(ErreurModele) as e:
        modele_openai("m", "http://127.0.0.1:1", cle="C")("x")
    assert "connexion" in str(e.value)


def test_fournisseur_modele_depuis_l_environnement(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "K")
    monkeypatch.setenv("GROQ_MODELE", "mon-groq")
    s, vus = serveur_openai([REPONSE_OK])
    monkeypatch.setitem(FOURNISSEURS, "groq", dict(FOURNISSEURS["groq"], adresse=f"http://127.0.0.1:{s.server_port}"))
    modele_fournisseur("groq")("x")
    assert vus["requetes"][0]["corps"]["model"] == "mon-groq" and vus["requetes"][0]["auth"] == "Bearer K"
    s.shutdown()


def test_fournisseur_inconnu_ou_sans_modele(monkeypatch):
    with pytest.raises(ErreurModele):
        modele_fournisseur("inconnu")
    monkeypatch.setenv("OPENAI_API_KEY", "K")
    monkeypatch.delenv("OPENAI_MODELE", raising=False)
    with pytest.raises(ErreurModele) as e:
        modele_fournisseur("openai")
    assert "OPENAI_MODELE" in str(e.value)
