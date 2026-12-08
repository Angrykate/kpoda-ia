"""Service qui expose le module IA (API HTTP)."""
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .clarification import questions_clarification
from .autonomie import DonneesInsuffisantes, recommander_autonomie
from .conflits import detecter_conflits
from .decomposition import ErreurDecomposition, decomposer
from .dialogue import MAX_QUESTIONS, question_suivante
from .explication import presenter_plan, repondre_question
from .modeles import modele_factice
from .indicateurs import indicateurs_par_semaine
from .planification import planifier
from .rapports import TYPES, construire_rapport
from .replanification import replanifier
from .validation import valider

app = FastAPI(title="KPODA AI - module IA")
MODELE = modele_factice()  # à remplacer par le modèle retenu


class DemandeDecomposition(BaseModel):
    objectif: str = Field(min_length=3, max_length=500)


class DemandePlanification(BaseModel):
    taches: list[dict] = Field(min_length=1)
    disponibilites: list[dict] = Field(min_length=1)
    session_max: int = Field(default=90, ge=15, le=240)
    pause: int = Field(default=10, ge=0, le=60)
    max_minutes_jour: int = Field(default=360, ge=30, le=720)


class DemandeConflits(BaseModel):
    sessions: list[dict]
    max_minutes_jour: int = Field(default=360, ge=30, le=720)
    repos_minutes: int = Field(default=10, ge=0, le=60)


class DemandeReplanification(BaseModel):
    taches: list[dict] = Field(min_length=1)
    sessions: list[dict] = Field(min_length=1)
    disponibilites: list[dict] = Field(min_length=1)
    maintenant: str
    session_max: int = Field(default=90, ge=15, le=240)
    pause: int = Field(default=10, ge=0, le=60)
    max_minutes_jour: int = Field(default=360, ge=30, le=720)


class DemandeIndicateurs(BaseModel):
    taches: list[dict] = []
    sessions: list[dict] = []
    reports: list[dict] = []
    debut: str                      # premier jour de la première semaine (AAAA-MM-JJ)
    nb_semaines: int = Field(ge=1, le=26)


class DemandeRapport(BaseModel):
    type: Literal["quotidien", "hebdomadaire", "parental"]
    taches: list[dict] = []
    sessions: list[dict] = []
    reports: list[dict] = []
    debut: str                      # jour (quotidien) ou premier jour de la période (AAAA-MM-JJ)
    nb_semaines: int = Field(default=4, ge=1, le=26)   # utilisé par le rapport parental


class Echange(BaseModel):
    question: str = Field(min_length=1, max_length=300)
    reponse: str = Field(default="", max_length=500)


class DemandeDialogue(BaseModel):
    objectif: str = Field(min_length=3, max_length=500)
    historique: list[Echange] = Field(default=[], max_length=10)
    maximum: int = Field(default=MAX_QUESTIONS, ge=1, le=6)


class DemandePresentation(BaseModel):
    plan: dict


class DemandeQuestionPlan(BaseModel):
    plan: dict
    question: str = Field(min_length=1, max_length=300)


def _plan_valide(plan):
    erreurs = valider(plan)
    if erreurs:
        raise HTTPException(status_code=422, detail="plan invalide : " + "; ".join(erreurs[:3]))


@app.get("/sante")
def sante():
    return {"statut": "ok"}


@app.post("/decomposer")
def decomposer_objectif(demande: DemandeDecomposition):
    try:
        return decomposer(demande.objectif, MODELE)
    except ErreurDecomposition as e:
        raise HTTPException(status_code=502, detail=str(e))


@app.post("/clarifier")
def clarifier(demande: DemandeDecomposition):
    """Questions à poser avant la décomposition (liste vide = objectif assez précis)."""
    return {"questions": questions_clarification(demande.objectif)}


@app.post("/dialogue")
def dialogue(demande: DemandeDialogue):
    """Prochaine question de clarification (sans état : l'historique est renvoyé à chaque appel).

    `termine` vaut true quand l'information suffit ou que le nombre maximal de questions est atteint."""
    return question_suivante(demande.objectif, [e.model_dump() for e in demande.historique],
                            MODELE, demande.maximum)


@app.post("/presenter-plan")
def presenter(demande: DemandePresentation):
    """Présentation du plan en langage naturel (`source` indique modèle ou texte écrit par le code)."""
    _plan_valide(demande.plan)
    return presenter_plan(demande.plan, MODELE)


@app.post("/question-plan")
def question_plan(demande: DemandeQuestionPlan):
    """Réponse à une question de l'élève sur son plan. Ne modifie jamais le plan."""
    _plan_valide(demande.plan)
    return repondre_question(demande.plan, demande.question, MODELE)


@app.post("/planifier")
def planifier_taches(demande: DemandePlanification):
    """Planning proposé (statut « en_attente_de_validation », jamais appliqué sans validation)."""
    try:
        planning = planifier(demande.taches, demande.disponibilites, demande.session_max,
                             demande.pause, demande.max_minutes_jour)
    except (KeyError, ValueError, TypeError) as e:
        raise HTTPException(status_code=422, detail=f"données invalides : {e}")
    erreurs = valider(planning, "planification")
    if erreurs:
        raise HTTPException(status_code=500, detail="; ".join(erreurs))
    return planning


@app.post("/conflits")
def conflits(demande: DemandeConflits):
    try:
        return {"conflits": detecter_conflits(demande.sessions, demande.max_minutes_jour,
                                              demande.repos_minutes)}
    except (KeyError, ValueError, TypeError) as e:
        raise HTTPException(status_code=422, detail=f"données invalides : {e}")


@app.post("/replanifier")
def replanifier_taches(demande: DemandeReplanification):
    """Nouveaux créneaux pour les sessions manquées ou interrompues (à valider)."""
    try:
        res = replanifier(demande.taches, demande.sessions, demande.disponibilites, demande.maintenant,
                          demande.session_max, demande.pause, demande.max_minutes_jour)
    except (KeyError, ValueError, TypeError) as e:
        raise HTTPException(status_code=422, detail=f"données invalides : {e}")
    if res["replanification"]:
        erreurs = valider(res["replanification"], "replanification")
        if erreurs:
            raise HTTPException(status_code=500, detail="; ".join(erreurs))
    return res


def _tableau(demande):
    df = indicateurs_par_semaine(demande.taches, demande.sessions, demande.reports,
                                 demande.debut, demande.nb_semaines)
    return df


@app.post("/indicateurs")
def indicateurs(demande: DemandeIndicateurs):
    """Indicateurs d'avancement par semaine (valeur absente = rien à mesurer cette semaine)."""
    try:
        df = _tableau(demande)
    except (KeyError, ValueError, TypeError) as e:
        raise HTTPException(status_code=422, detail=f"données invalides : {e}")
    return {"par_semaine": df.astype(object).where(df.notna(), None).to_dict("records")}


@app.post("/autonomie")
def autonomie(demande: DemandeIndicateurs):
    """Recommandation proposée au parent (maintenir, assouplir ou renforcer). Jamais appliquée seule."""
    try:
        reco = recommander_autonomie(_tableau(demande))
    except DonneesInsuffisantes as e:
        raise HTTPException(status_code=422, detail=str(e))
    except (KeyError, ValueError, TypeError) as e:
        raise HTTPException(status_code=422, detail=f"données invalides : {e}")
    erreurs = valider(reco, "recommandation_autonomie")
    if erreurs:
        raise HTTPException(status_code=500, detail="; ".join(erreurs))
    return reco


@app.post("/rapport")
def rapport(demande: DemandeRapport):
    """Rapport quotidien, hebdomadaire ou parental, assemblé par du code (sans modèle d'IA)."""
    try:
        res = construire_rapport(demande.type, demande.taches, demande.sessions, demande.reports,
                                 demande.debut, demande.nb_semaines)
    except (KeyError, ValueError, TypeError) as e:
        raise HTTPException(status_code=422, detail=f"données invalides : {e}")
    erreurs = valider(res, "rapport")
    if erreurs:
        raise HTTPException(status_code=500, detail="; ".join(erreurs))
    return res
