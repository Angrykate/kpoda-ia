"""Modèles interchangeables : une fonction qui prend un texte et renvoie un texte.

Le reste du code ne sait pas quel modèle est derrière. Quand le choix est fait
(tâche 1.1), on ajoute ici une fonction pour le modèle retenu, par exemple :

    def modele_retenu(prompt: str) -> str:
        ...  # appel à l'API ou au modèle local, renvoie le texte de la réponse
"""
import json


def modele_factice():
    """Modèle simulé pour tester hors connexion : 1re réponse invalide, 2e valide."""
    etat = {"appels": 0}

    def appeler(prompt: str) -> str:
        etat["appels"] += 1
        if etat["appels"] == 1:
            return "Voici le plan : (texte libre, pas du JSON)"
        plan = {
            "objectif": "Objectif de démonstration",
            "statut_proposition": "propose",
            "echeance": None,
            "hypotheses": ["Plan généré par le modèle simulé"],
            "etapes": [
                {"id": "E1", "titre": "Première étape", "indicateur_progression": "Tâches terminées sur 2",
                 "taches": [
                     {"id": "T1", "titre": "Première tâche", "duree_minutes": 30,
                      "priorite": "haute", "echeance": None, "statut": "a_faire"},
                     {"id": "T2", "titre": "Deuxième tâche", "duree_minutes": 30,
                      "priorite": "moyenne", "echeance": None, "statut": "a_faire"}]},
                {"id": "E2", "titre": "Deuxième étape", "indicateur_progression": "Tâches terminées sur 2",
                 "taches": [
                     {"id": "T3", "titre": "Troisième tâche", "duree_minutes": 45,
                      "priorite": "moyenne", "echeance": None, "statut": "a_faire"},
                     {"id": "T4", "titre": "Quatrième tâche", "duree_minutes": 20,
                      "priorite": "basse", "echeance": None, "statut": "a_faire"}]},
            ],
        }
        return json.dumps(plan, ensure_ascii=False)

    return appeler


import urllib.error
import urllib.request


def modele_ollama(nom="llama3.2", url="http://localhost:11434/api/generate", delai=900):
    """Appelle un modèle local via Ollama (adresse locale par défaut)."""
    def appeler(prompt: str) -> str:
        corps = json.dumps({"model": nom, "prompt": prompt, "stream": False,
                            "format": "json", "options": {"temperature": 0.2}}).encode("utf-8")
        requete = urllib.request.Request(url, data=corps,
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(requete, timeout=delai) as reponse:
                return json.loads(reponse.read().decode("utf-8"))["response"]
        except urllib.error.HTTPError as e:
            try:
                detail = json.loads(e.read().decode("utf-8")).get("error", "")
            except Exception:
                detail = ""
            raise ErreurModele(f"Ollama a répondu {e.code} : {detail or 'erreur du serveur'}") from None
        except urllib.error.URLError:
            raise ErreurModele("Ollama ne répond pas : vérifiez qu'il est lancé "
                               "(icône près de l'horloge)") from None
    return appeler



class ErreurModele(Exception):
    """Erreur lors de l'appel à un modèle (connexion, clé refusée, limite atteinte...)."""


def _attente(erreur, essai):
    """Secondes à attendre avant de réessayer : Retry-After du service, sinon 20 s puis 40 s (max 120)."""
    valeur = erreur.headers.get("Retry-After") if getattr(erreur, "headers", None) else None
    try:
        return min(max(float(valeur), 0), 120)
    except (TypeError, ValueError):
        return min(20 * 2 ** essai, 120)


def modele_gemini(nom, cle=None, delai=180,
                  url_base="https://generativelanguage.googleapis.com/v1beta",
                  reessais=2, pause=None):
    """Appelle l'API Gemini (offre gratuite possible, limites à vérifier chez Google).

    La clé est lue dans la variable d'environnement GEMINI_API_KEY ou dans le fichier .env.
    `nom` est l'identifiant du modèle indiqué dans Google AI Studio, par exemple "gemini-3.8-flash".
    Seules des données synthétiques doivent être envoyées avec une clé gratuite.

    Limite d'utilisation (429) ou service surchargé (503) : on attend puis on réessaie, au plus
    `reessais` fois (durée donnée par le service s'il l'indique). `pause` remplace time.sleep (tests).
    """
    import os
    import time
    pause = pause or time.sleep
    import urllib.error
    if cle is None:
        try:
            from dotenv import load_dotenv
            load_dotenv()
        except ImportError:
            pass
        cle = os.environ.get("GEMINI_API_KEY")
    if not cle:
        raise ErreurModele("clé introuvable : ajoutez GEMINI_API_KEY=... dans le fichier .env")

    def appeler(prompt: str) -> str:
        corps = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                            "generationConfig": {"maxOutputTokens": 4096}}).encode("utf-8")
        requete = urllib.request.Request(
            f"{url_base}/models/{nom}:generateContent", data=corps,
            headers={"Content-Type": "application/json", "x-goog-api-key": cle})
        essai = 0
        while True:
            try:
                with urllib.request.urlopen(requete, timeout=delai) as reponse:
                    donnees = json.loads(reponse.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as e:
                if e.code in (429, 503) and essai < reessais:
                    pause(_attente(e, essai))
                    essai += 1
                    continue
                raisons = {400: "demande refusée (vérifiez le nom du modèle)",
                           403: "clé refusée ou accès interdit",
                           404: "modèle introuvable (vérifiez son nom dans AI Studio)",
                           429: "limite d'utilisation atteinte : attendez une minute et recommencez",
                           503: "service surchargé : recommencez dans quelques minutes"}
                raise ErreurModele(f"erreur {e.code} : {raisons.get(e.code, 'erreur du service')}") from None
            except urllib.error.URLError as e:
                raise ErreurModele(f"connexion impossible : {e.reason}") from None
        try:
            return donnees["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError):
            raise ErreurModele("réponse vide ou bloquée par le service") from None

    return appeler


# --- Services « compatibles OpenAI » : Groq, OpenRouter, OpenAI, OVH... -------------------------
# Ils parlent tous le même langage : POST {adresse}/chat/completions avec une clé « Bearer ».
# Un seul client suffit donc pour tous ; seuls l'adresse, la variable de clé et le modèle changent.
# Aucune clé n'est écrite dans le code : elle est lue dans l'environnement ou le fichier .env.
FOURNISSEURS = {
    "groq": {"nom": "Groq", "adresse": "https://api.groq.com/openai/v1", "cle_env": "GROQ_API_KEY",
             "modele_env": "GROQ_MODELE", "modele_defaut": "openai/gpt-oss-20b"},
    "openrouter": {"nom": "OpenRouter", "adresse": "https://openrouter.ai/api/v1", "cle_env": "OPENROUTER_API_KEY",
                   "modele_env": "OPENROUTER_MODELE", "modele_defaut": "openrouter/free"},
    "openai": {"nom": "OpenAI", "adresse": "https://api.openai.com/v1", "cle_env": "OPENAI_API_KEY",
               "modele_env": "OPENAI_MODELE", "modele_defaut": None},
    "ovh": {"nom": "OVHcloud AI Endpoints", "adresse": "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1",
            "cle_env": None, "modele_env": "OVH_MODELE", "modele_defaut": None},
}


def _charger_env():
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass


def modele_openai(nom, base_url, cle_env=None, delai=180, reessais=2, pause=None, cle=None):
    """Appelle un service compatible OpenAI. `cle_env` : nom de la variable qui contient la clé
    (None = service sans clé). Limite d'utilisation (429) ou surcharge (503) : attente puis nouvel essai."""
    import os
    import time
    pause = pause or time.sleep
    _charger_env()
    if cle is None and cle_env:
        cle = os.environ.get(cle_env)
        if not cle:
            raise ErreurModele(f"clé introuvable : ajoutez {cle_env}=... dans le fichier .env")
    base = base_url.rstrip("/")

    def appeler(prompt: str) -> str:
        corps = json.dumps({"model": nom, "messages": [{"role": "user", "content": prompt}]}).encode("utf-8")
        entetes = {"Content-Type": "application/json"}
        if cle:
            entetes["Authorization"] = f"Bearer {cle}"
        requete = urllib.request.Request(f"{base}/chat/completions", data=corps, headers=entetes)
        essai = 0
        while True:
            try:
                with urllib.request.urlopen(requete, timeout=delai) as reponse:
                    donnees = json.loads(reponse.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as e:
                if e.code in (429, 503) and essai < reessais:
                    pause(_attente(e, essai))
                    essai += 1
                    continue
                raisons = {400: "demande refusée (vérifiez le nom du modèle)",
                           401: "clé refusée", 403: "clé refusée ou accès interdit",
                           404: "modèle ou adresse introuvable (vérifiez le nom du modèle)",
                           413: "demande trop longue pour ce service",
                           429: "limite d'utilisation atteinte : attendez une minute et recommencez",
                           503: "service surchargé : recommencez dans quelques minutes"}
                raise ErreurModele(f"erreur {e.code} : {raisons.get(e.code, 'erreur du service')}") from None
            except urllib.error.URLError as e:
                raise ErreurModele(f"connexion impossible : {e.reason}") from None
            except (ValueError, TimeoutError):
                raise ErreurModele("réponse illisible ou délai dépassé") from None
        try:
            texte = donnees["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise ErreurModele("réponse vide ou inattendue du service") from None
        if not isinstance(texte, str) or not texte.strip():
            raise ErreurModele("réponse vide du service")
        return texte

    return appeler


def modele_fournisseur(fournisseur, nom=None, **options):
    """Crée un modèle pour un fournisseur de FOURNISSEURS. `nom` : modèle voulu ; sinon la variable
    d'environnement du fournisseur (ex. GROQ_MODELE), puis le modèle par défaut."""
    import os
    if fournisseur not in FOURNISSEURS:
        raise ErreurModele(f"fournisseur inconnu : {fournisseur} (choix : {', '.join(FOURNISSEURS)})")
    f = FOURNISSEURS[fournisseur]
    _charger_env()
    nom = nom or os.environ.get(f["modele_env"]) or f["modele_defaut"]
    if not nom:
        raise ErreurModele(f"nom du modèle manquant : ajoutez {f['modele_env']}=... dans le fichier .env")
    return modele_openai(nom, f["adresse"], f["cle_env"], **options)
