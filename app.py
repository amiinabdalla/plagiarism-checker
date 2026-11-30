# BACKEND (Flask) + DATABASE (Supabase PostgreSQL)
# PERFORMANCE UPDATE V3 - TIMING AND DIAGNOSTICS
# Two modes: Compare Two Documents + Internet Check

import os
import time
import psycopg2

from contextlib import contextmanager
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, g, abort
from auth import setup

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
SECRET_KEY = os.environ.get("SECRET_KEY", "")
if len(SECRET_KEY) < 32:
    raise RuntimeError("Set SECRET_KEY to a random value of at least 32 characters.")
app.config.update(SECRET_KEY=SECRET_KEY, SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SECURE=os.environ.get("LOCAL_HTTP") != "1",
                  SESSION_COOKIE_SAMESITE="Lax", PERMANENT_SESSION_LIFETIME=timedelta(hours=8))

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
# AUTHENTICATION (run migration.sql before deploying)
# ==========================================

login_required = setup(app, db)


# ==========================================
# DISPLAY PAGE
# ==========================================

def page(result=None, error=None, mode="compare", status=200):

    with performance_timer("Database Count"):

        with db() as con:
            with con.cursor() as cur:

                cur.execute(
                    "SELECT COUNT(*) FROM public.documents"
                )

                count = cur.fetchone()[0]

    with performance_timer("HTML Rendering"):

        response = render_template(
            "index.html",
            result=result,
            error=error,
            mode=mode,
            count=count,
            clear_enabled=False,
            need_key=False
        )

    return response, status


# ==========================================
# GET TEXT OR UPLOADED FILE
# ==========================================

def get_input(side):

    file = request.files.get("file_" + side)

    if file and file.filename:

        file.stream.seek(0, 2)
        file_size = file.stream.tell()
        file.stream.seek(0)

        file_mb = file_size / (1024 * 1024)

        print(
            f"[PERFORMANCE] Upload {side.upper()}: "
            f"{file_mb:.2f} MB",
            flush=True
        )

        if file_size > MAX_FILE_SIZE:

            return file.filename, "", (
                "Maximum file size is 10 MB."
            )

        # Measure extraction time

        with performance_timer(
            f"Text Extraction ({side.upper()})"
        ):

            text = extract_text(file)

        # Measure reference removal

        with performance_timer(
            f"Reference Cleaning ({side.upper()})"
        ):

            text = strip_refs(text)

        print(
            f"[PERFORMANCE] Extracted characters "
            f"({side.upper()}): {len(text)}",
            flush=True
        )

        if not text.strip():

            return file.filename, "", (
                "No text could be read from this file. "
                "It may be a scanned PDF."
            )

        return file.filename, text, None

    with performance_timer(
        f"Typed Text Cleaning ({side.upper()})"
    ):

        text = strip_refs(
            request.form.get("text_" + side, "")
        )

    return "Typed text", text, None


# ==========================================
# MODE 1: COMPARE TWO DOCUMENTS
# ==========================================

def save_documents(items):
    """Store distinct cleaned texts in one transaction."""
    inserted = 0
    with performance_timer("Compare Database Save"):
        with db() as con:
            with con.cursor() as cur:
                # Serialize duplicate checks among compare submissions.
                cur.execute("LOCK TABLE public.documents IN SHARE ROW EXCLUSIVE MODE")
                for title, body in items:
                    cur.execute("""
                        INSERT INTO public.documents (title, body, created, user_id)
                        SELECT %s, %s, %s, %s
                        WHERE NOT EXISTS (
                            SELECT 1 FROM public.documents WHERE body = %s
                        )
                    """, (title, body, datetime.now().strftime("%Y-%m-%d %H:%M"), g.user["id"], body))
                    inserted += cur.rowcount
    return inserted


def run_compare():

    with performance_timer("Compare Input Processing"):
        title_a, a, err_a = get_input("a")
        title_b, b, err_b = get_input("b")

    if err_a or err_b:
        return None, err_a or err_b

    with performance_timer("Compare Text Validation"):
        valid = len(a.split(None, 5)) >= 5 and len(b.split(None, 5)) >= 5

    if not valid:
        return None, "Both documents must contain at least 5 words."

    with performance_timer("Optimized Similarity"):
        cosine, jaccard, overlap, shared = compare_scores(a, b, N)
        score = round(cosine * 100, 1)
        jaccard = round(jaccard * 100, 1)
        overlap = round(overlap * 100, 1)

    with performance_timer("Compare Highlighting"):
        html_a = highlight(a, shared, N)
        html_b = highlight(b, shared, N)

    save_requested = request.form.get("save_compare") == "1"
    saved_count = 0
    save_error = False
    if save_requested:
        try:
            saved_count = save_documents(((title_a, a), (title_b, b)))
        except psycopg2.Error:
            app.logger.error("Compare document storage failed.")
            save_error = True

    return {
        "save_requested": save_requested,
        "saved_count": saved_count,
        "save_error": save_error,
        "mode": "compare",
        "title_a": title_a, "title_b": title_b,
        "pct": score,
        "level": classify(score),
        "jaccard": jaccard,
        "overlap": overlap,
        "html_a": html_a,
        "html_b": html_b
    }, None


# ==========================================
# MODE 2: INTERNET + DATABASE CHECK
# ==========================================

def run_web():

    with performance_timer("Web Input Processing"):

        title, text, err = get_input("w")

    if err:
        return None, err

    with performance_timer("Web Text Validation"):

        valid = len(text.split()) >= 8

    if not valid:

        return None, (
            "The text is too short "
            "(at least 8 words required)."
        )

    # Read documents from Supabase PostgreSQL

    with performance_timer("Database Read"):

        with db() as con:
            with con.cursor() as cur:

                cur.execute("""
                    SELECT CASE WHEN user_id = %s THEN title ELSE 'Saved document' END,
                           created, body
                    FROM public.documents
                    WHERE body != %s
                """, (g.user["id"], text))

                docs = cur.fetchall()

    print(
        f"[PERFORMANCE] Database documents: {len(docs)}",
        flush=True
    )

    # Internet and database similarity check

    with performance_timer(
        "Internet Check + Similarity Calculation"
    ):

        result = check_text(text, docs)

    if result is None:

        return None, (
            "The text is too short "
            "(at least 8 words required)."
        )

    # Highlighting

    with performance_timer("Web Highlighting"):

        highlighted_text = highlight(
            text,
            result["shared"],
            result["n"]
        )

    result.update(

        mode="web",
        title_a=title,
        verdict=verdict(result["pct"]),

        html=highlighted_text,

        saved=False

    )

    # Save only with user permission

    if request.form.get("save") == "1":
        try:
            result["saved_count"] = save_documents(((title, text),))
            result["saved"] = True
        except psycopg2.Error:
            result["save_error"] = True
            app.logger.error("Web document storage failed.")

    return result, None


# ==========================================
# MAIN WEBSITE ROUTE
# ==========================================

def record_scan(result):
    with db() as con, con.cursor() as cur:
        cur.execute("""INSERT INTO public.scan_history
            (user_id,scan_type,title_a,title_b,similarity_score,assessment,jaccard,overlap,pages_checked)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (g.user['id'],result['mode'],result['title_a'],result.get('title_b'),result['pct'],
             result.get('level') or result.get('verdict'),result.get('jaccard'),result.get('overlap'),result.get('pages_checked')))


@app.route("/", methods=["GET", "POST"])
@login_required
def index():

    if request.method == "POST":

        with performance_timer("TOTAL REQUEST PROCESSING"):

            with performance_timer("Request Form Parsing"):

                mode = request.form.get(
                    "mode", "compare"
                )

            print(
                f"[PERFORMANCE] START MODE: {mode}",
                flush=True
            )

            if mode == "compare":

                with performance_timer(
                    "TOTAL COMPARE PROCESSING"
                ):

                    result, error = run_compare()

            elif mode == "web":

                with performance_timer(
                    "TOTAL WEB PROCESSING"
                ):

                    result, error = run_web()
            else:
                abort(400, "Unknown scan mode")

            if result:
                try:
                    record_scan(result)
                except psycopg2.Error:
                    app.logger.error("Scan history storage failed.")
                    result["history_error"] = True
            return page(result, error, mode)

    return page()


# ==========================================
# FILE SIZE ERROR
# ==========================================

@app.errorhandler(413)
def too_large(e):

    return page(
        error=(
            "Upload is too large. Maximum 10 MB per file "
            "and 21 MB per request."
        ),
        status=413
    )


# ==========================================
# DATABASE ERROR HANDLING
# ==========================================

@app.errorhandler(psycopg2.Error)
def database_error(e):

    app.logger.error(
        "PostgreSQL operation failed."
    )

    return (
        "Database connection or operation failed. "
        "Please try again later.",
        503
    )


# ==========================================
# CLEAR DATABASE - ADMIN ONLY
# ==========================================

# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    app.run(debug=False)
