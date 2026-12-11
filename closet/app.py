"""
Digital Closet — CS348 Project (Flask + SQLite)

Run:
    pip install -r requirements.txt
    python app.py              # creates closet.db from schema.sql on first run
    open http://127.0.0.1:5000

Requirement 1 (insert / update / delete):  Outfits  (+ OutfitItems junction table)
Requirement 2 (filtered report):           Closet insights at /report

Stage 3 concepts — where to look:
  SQL injection   every query uses ? / :name placeholders; identifiers come from whitelists
                  (LOOKUP_TABLES, REPORT_FILTERS) and are never built from user input
  Indexes         schema.sql "Indexes" section; run `python explain.py` to see them used
  Transactions    transaction() below: BEGIN IMMEDIATE for writes, BEGIN DEFERRED for the report
  Concurrency     Outfits.version + "WHERE id = ? AND version = ?" in edit_outfit (no lost updates)
"""

import os
import secrets
import sqlite3
from contextlib import contextmanager

from flask import Flask, flash, g, redirect, render_template, request, url_for

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(BASE_DIR, "closet.db"))
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")

app = Flask(__name__)
# Use SECRET_KEY if one is set; otherwise make a random one each time the app starts.
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)


# ------------------------------------------------------------------
# Database helpers
# ------------------------------------------------------------------
def get_db():
    """One connection per request, rows behave like dicts."""
    if "db" not in g:
        # isolation_level=None -> Python does NOT open transactions behind our back;
        # we start and end every transaction ourselves in transaction().
        g.db = sqlite3.connect(DB_PATH, isolation_level=None, timeout=5)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")   # SQLite needs this on every connection
        g.db.execute("PRAGMA busy_timeout = 5000") # wait up to 5 s for another writer
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@contextmanager
def transaction(mode="IMMEDIATE"):
    """
    Run a block of SQL as ONE transaction: all of it commits, or none of it does.

    mode="IMMEDIATE"  for writes: takes SQLite's write lock at BEGIN, so two users
                      saving at the same moment are queued (busy_timeout) instead of
                      both reading first and then failing when they try to write.
    mode="DEFERRED"   for read-only work: in WAL mode the reader gets a consistent
                      snapshot and never blocks (or is blocked by) a writer.

    SQLite runs every transaction at the SERIALIZABLE isolation level.
    """
    db = get_db()
    db.execute(f"BEGIN {mode}")        # mode is one of two constants, never user input
    try:
        yield db
        db.execute("COMMIT")
    except Exception:
        db.execute("ROLLBACK")
        raise


def init_db():
    """(Re)create all tables, indexes and seed data from schema.sql."""
    conn = sqlite3.connect(DB_PATH)
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        conn.executescript(f.read())
    # WAL (write-ahead log): readers see a snapshot and don't wait for writers.
    conn.execute("PRAGMA journal_mode = WAL")
    conn.commit()
    conn.close()


@app.cli.command("init-db")
def init_db_command():
    """flask --app app init-db   -> reset the database to the seed data."""
    init_db()
    print("Database reset from schema.sql")


# Lookup tables allowed in get_options(). Table names can't be bound as ? parameters,
# so we only ever insert names from this fixed whitelist into the SQL string.
LOOKUP_TABLES = {"Categories", "Colors", "Brands", "Seasons", "Occasions"}


def get_options(table):
    """Rows for a dropdown, built dynamically from the database."""
    if table not in LOOKUP_TABLES:
        raise ValueError(f"Unknown lookup table: {table}")
    return get_db().execute(f"SELECT id, name FROM {table} ORDER BY name").fetchall()


def get_closet():
    """All items grouped by category, for the visual outfit builder."""
    db = get_db()
    closet = []
    for cat in db.execute("SELECT id, name FROM Categories ORDER BY id").fetchall():
        items = db.execute(
            # uses idx_items_category_color (category_id is its first column)
            """
            SELECT i.id, i.name, c.name AS category, col.hex AS color_hex, i.image_url
            FROM Items i
            JOIN Categories c ON c.id = i.category_id
            JOIN Colors col   ON col.id = i.color_id
            WHERE i.category_id = ?
            ORDER BY i.name
            """,
            (cat["id"],),
        ).fetchall()
        closet.append({"id": cat["id"], "name": cat["name"], "items": [dict(r) for r in items]})
    return closet


def read_outfit_form():
    """Pull and validate the outfit fields from the submitted form."""
    name = request.form.get("name", "").strip()
    occasion_id = request.form.get("occasion_id", type=int)
    season_id = request.form.get("season_id", type=int)
    rating = request.form.get("rating", type=int)          # None if left blank
    item_ids = sorted({int(x) for x in request.form.getlist("item_ids") if x.isdigit()})

    errors = []
    if not name:
        errors.append("Give your outfit a name.")
    if len(name) > 80:
        errors.append("Outfit names can be at most 80 characters.")
    if occasion_id is None or season_id is None:
        errors.append("Pick an occasion and a season.")
    if rating is not None and not 1 <= rating <= 5:
        errors.append("Rating must be 1–5.")
    if not item_ids:
        errors.append("Pick at least one piece.")
    return name, occasion_id, season_id, rating, item_ids, errors


class StaleEdit(Exception):
    """Someone else saved this outfit after you opened the edit page."""


# ------------------------------------------------------------------
# Requirement 1: Outfits — list / insert / update / delete
# ------------------------------------------------------------------
@app.route("/")
def home():
    return redirect(url_for("list_outfits"))


@app.route("/outfits")
def list_outfits():
    db = get_db()
    outfits = [
        dict(r)
        for r in db.execute(
            """
            SELECT o.id, o.name, oc.name AS occasion, s.name AS season, o.rating
            FROM Outfits o
            JOIN Occasions oc ON oc.id = o.occasion_id
            JOIN Seasons s    ON s.id  = o.season_id
            ORDER BY o.name
            """
        ).fetchall()
    ]
    for o in outfits:
        o["items"] = [
            dict(r)
            for r in db.execute(
                # uses the OutfitItems primary key (outfit_id, item_id)
                """
                SELECT i.name, c.name AS category, col.hex AS color_hex, i.image_url
                FROM OutfitItems oi
                JOIN Items i      ON i.id = oi.item_id
                JOIN Categories c ON c.id = i.category_id
                JOIN Colors col   ON col.id = i.color_id
                WHERE oi.outfit_id = ?
                ORDER BY c.id
                """,
                (o["id"],),
            ).fetchall()
        ]
    return render_template("outfits.html", outfits=outfits)


def render_outfit_form(outfit, selected_ids):
    return render_template(
        "outfit_form.html",
        outfit=outfit,
        occasions=get_options("Occasions"),
        seasons=get_options("Seasons"),
        closet=get_closet(),
        selected_ids=list(selected_ids),
    )


@app.route("/outfits/new", methods=["GET", "POST"])
def new_outfit():
    if request.method == "POST":
        name, occasion_id, season_id, rating, item_ids, errors = read_outfit_form()
        if errors:
            for e in errors:
                flash(e)
            return render_outfit_form(None, item_ids)

        with transaction() as db:   # both inserts commit together, or neither does
            cur = db.execute(
                "INSERT INTO Outfits (name, occasion_id, season_id, rating) VALUES (?, ?, ?, ?)",
                (name, occasion_id, season_id, rating),
            )
            outfit_id = cur.lastrowid
            db.executemany(
                "INSERT INTO OutfitItems (outfit_id, item_id) VALUES (?, ?)",
                [(outfit_id, item_id) for item_id in item_ids],
            )
        flash(f"Created “{name}” ✦")
        return redirect(url_for("list_outfits"))

    return render_outfit_form(None, [])


@app.route("/outfits/<int:outfit_id>/edit", methods=["GET", "POST"])
def edit_outfit(outfit_id):
    db = get_db()
    outfit = db.execute("SELECT * FROM Outfits WHERE id = ?", (outfit_id,)).fetchone()
    if outfit is None:
        flash("That outfit doesn't exist anymore.")
        return redirect(url_for("list_outfits"))

    if request.method == "POST":
        name, occasion_id, season_id, rating, item_ids, errors = read_outfit_form()
        version = request.form.get("version", type=int)   # the version this user started editing
        if errors:
            for e in errors:
                flash(e)
            return render_outfit_form(outfit, item_ids)

        try:
            with transaction() as db:
                # Optimistic concurrency control: only update if nobody saved since
                # this user opened the page. If they did, version no longer matches,
                # 0 rows change, and we roll back instead of silently overwriting.
                cur = db.execute(
                    """
                    UPDATE Outfits
                    SET name = ?, occasion_id = ?, season_id = ?, rating = ?, version = version + 1
                    WHERE id = ? AND version = ?
                    """,
                    (name, occasion_id, season_id, rating, outfit_id, version),
                )
                if cur.rowcount == 0:
                    raise StaleEdit()
                db.execute("DELETE FROM OutfitItems WHERE outfit_id = ?", (outfit_id,))
                db.executemany(
                    "INSERT INTO OutfitItems (outfit_id, item_id) VALUES (?, ?)",
                    [(outfit_id, item_id) for item_id in item_ids],
                )
        except StaleEdit:
            flash("Someone else saved this outfit while you were editing. "
                  "Here is the latest version — make your changes again.")
            return redirect(url_for("edit_outfit", outfit_id=outfit_id))

        flash(f"Saved “{name}” ✦")
        return redirect(url_for("list_outfits"))

    selected = [r["item_id"] for r in db.execute(
        "SELECT item_id FROM OutfitItems WHERE outfit_id = ?", (outfit_id,)).fetchall()]
    return render_outfit_form(outfit, selected)


@app.route("/outfits/<int:outfit_id>/delete", methods=["POST"])
def delete_outfit(outfit_id):
    with transaction() as db:
        row = db.execute("SELECT name FROM Outfits WHERE id = ?", (outfit_id,)).fetchone()
        if row:
            # ON DELETE CASCADE also removes its OutfitItems and WearEvents rows
            db.execute("DELETE FROM Outfits WHERE id = ?", (outfit_id,))
    if row:
        flash(f"Deleted “{row['name']}”")
    return redirect(url_for("list_outfits"))


# ------------------------------------------------------------------
# Requirement 2: Closet insights report
# ------------------------------------------------------------------
# Filters the user can pick -> the column each one compares. Only these fixed
# strings are ever put into the SQL text; the chosen VALUES are bound parameters.
REPORT_FILTERS = {
    "category": "i.category_id",
    "color":    "i.color_id",
    "brand":    "i.brand_id",
    "season":   "i.season_id",
}

REPORT_SQL = """
SELECT i.id, i.name, c.name AS category, col.name AS color, col.hex AS color_hex,
       b.name AS brand, i.price,
       COUNT(w.id)                                AS wears,
       MAX(w.date)                                AS last_worn,
       ROUND(i.price / NULLIF(COUNT(w.id), 0), 2) AS cost_per_wear
FROM Items i
JOIN Categories c   ON c.id   = i.category_id
JOIN Colors col     ON col.id = i.color_id
LEFT JOIN Brands b  ON b.id   = i.brand_id
LEFT JOIN OutfitItems oi ON oi.item_id  = i.id                  -- idx_outfititems_item
LEFT JOIN WearEvents w   ON w.outfit_id = oi.outfit_id          -- idx_wearevents_outfit_date
                        AND w.date BETWEEN :start AND :end
{where}
GROUP BY i.id
ORDER BY wears DESC, i.name
"""


def build_report_query(filters):
    """Return (sql, params). Only filters the user actually picked become conditions,
    written as plain `column = :name` so SQLite can use the indexes on them."""
    conditions = []
    params = {
        "start": filters["start"] or "0000-01-01",
        "end": filters["end"] or "9999-12-31",
    }
    for key, column in REPORT_FILTERS.items():
        value = filters[key]
        if value.isdigit():                     # anything else ("Any", junk, attacks) is ignored
            conditions.append(f"{column} = :{key}")
            params[key] = int(value)
    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    return REPORT_SQL.format(where=where), params


@app.route("/report")
def report():
    # Raw values go back into the form so the user's choices stay selected
    filters = {k: request.args.get(k, "") for k in ("start", "end", *REPORT_FILTERS)}
    sql, params = build_report_query(filters)

    # One read transaction: the dropdowns and the report rows all come from the
    # same consistent snapshot, even if someone saves an outfit meanwhile.
    with transaction("DEFERRED") as db:
        rows = db.execute(sql, params).fetchall()
        options = {t: get_options(t) for t in ("Categories", "Colors", "Brands", "Seasons")}

    worn = [r for r in rows if r["wears"] > 0]
    cpw = [r["cost_per_wear"] for r in worn if r["cost_per_wear"] is not None]
    stats = {
        "matched": len(rows),
        "worn": len(worn),
        "pct_used": round(100 * len(worn) / len(rows)) if rows else 0,
        "avg_cpw": sum(cpw) / len(cpw) if cpw else None,
        "never_worn": len(rows) - len(worn),
    }

    return render_template(
        "report.html",
        categories=options["Categories"],
        colors=options["Colors"],
        brands=options["Brands"],
        seasons=options["Seasons"],
        filters=filters,
        rows=rows,
        stats=stats,
    )


# Create the database on first start (also covers cloud deployments)
if not os.path.exists(DB_PATH):
    init_db()
    print("Created closet.db with seed data")

if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5000)))
