from fastapi import FastAPI
from sqlalchemy import text

from app.database import engine

app = FastAPI(title="Plateforme pédagogique")


@app.get("/sante")
def sante():
    return {"statut": "ok"}


@app.get("/sante/base")
def sante_base():
    with engine.connect() as connexion:
        connexion.execute(text("SELECT 1"))
    return {"base": "ok"}
