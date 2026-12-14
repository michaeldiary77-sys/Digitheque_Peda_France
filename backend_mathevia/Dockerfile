# Image du backend AutoPed (API FastAPI, migrations, tâches planifiées).
# Utilisée par Railway (voir docs/DEPLOIEMENT_RAILWAY.md) ; aucun secret n'y est copié.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8000

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN useradd --system --uid 10001 autoped
USER autoped

EXPOSE 8000
# IPv4 et IPv6 sur PORT : le réseau privé de Railway peut être en IPv6 (scripts/serveur.py).
CMD ["python", "-m", "scripts.serveur"]
