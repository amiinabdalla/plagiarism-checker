# BACKEND (Flask) + DATABASE (Supabase PostgreSQL)
# PERFORMANCE UPDATE V3 - TIMING AND DIAGNOSTICS
# Two modes: Compare Two Documents + Internet Check

import os
import hmac
import time
import psycopg2

from contextlib import contextmanager
from datetime import datetime
from flask import Flask, render_template, request, redirect

from extract import extract_text
from similarity import (
    compare_scores,
    highlight,
    classify
)
from webcheck import check_text, verdict, strip_refs


app = Flask(__name__)

MAX_FILE_SIZE = 10 * 1024 * 1024
app.config["MAX_CONTENT_LENGTH"] = 21 * 1024 * 1024

DATABASE_URL = os.environ.get("DATABASE_URL", "")
ADMIN_KEY = os.environ.get("ADMIN_KEY", "")

N = 4

if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL environment variable is missing."
    )


# ==========================================
# PERFORMANCE TIMER V3
# ==========================================

@contextmanager
def performance_timer(stage):

    start = time.perf_counter()
    status = "OK"

    try:
        yield

    except Exception:
        status = "FAILED"
        raise

    finally:

        elapsed = time.perf_counter() - start

        print(
            f"[PERFORMANCE] {stage}: "
            f"{elapsed:.2f}s [{status}]",
            flush=True
        )


# ==========================================
# DATABASE CONNECTION
# ==========================================

@contextmanager
def db():

    with performance_timer("Database Connection"):

        con = psycopg2.connect(
            DATABASE_URL,
            sslmode="require",
            connect_timeout=10
        )

    try:
        yield con
        con.commit()

    except Exception:
        con.rollback()
        raise

    finally:
        con.close()


# ==========================================
# AUTOMATIC TABLE CREATION
# ==========================================
