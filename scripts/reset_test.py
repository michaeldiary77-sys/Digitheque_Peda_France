"""Vide la base de test (schema public). Refuse toute base dont le nom ne finit pas par _test."""

import os
import sys

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

load_dotenv()
url = os.getenv("TEST_DATABASE_URL", "")
if not url or not (make_url(url).database or "").endswith("_test"):
    sys.exit("Refus : TEST_DATABASE_URL doit viser une base dont le nom finit par _test")
with create_engine(url).begin() as c:
    c.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
    c.execute(text("CREATE SCHEMA public"))
print("Base de test videe :", make_url(url).database)
