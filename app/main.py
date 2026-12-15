from fastapi import FastAPI
from sqlalchemy import text

from app.database import engine
from app.routers import auth

app = FastAPI(title="Plateforme pédagogique")
app.include_router(auth.router)


@app.get("/sante")
def sante():
    return {"statut": "ok"}


@app.get("/sante/base")
def sante_base():
    with engine.connect() as connexion:
        connexion.execute(text("SELECT 1"))
    return {"base": "ok"}
