"""
Digital Closet — CS348 Project (Flask + SQLite)

Run:
    pip install flask
    python app.py              # creates closet.db from schema.sql on first run
    open http://127.0.0.1:5000

Requirement 1 (insert / update / delete):  Outfits  (+ OutfitItems junction table)
Requirement 2 (filtered report):           Closet insights at /report
All SQL uses ? / :name placeholders (prepared statements), never string formatting
with user input.
"""

import os
import sqlite3

from flask import Flask, flash, g, redirect, render_template, request, url_for

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "closet.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")

app = Flask(__name__)
app.secret_key = "dev-only-change-me"   # needed for flash() messages


# ------------------------------------------------------------------
# Database helpers
# ------------------------------------------------------------------
def get_db():
    """One connection per request, rows behave like dicts."""
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")   # SQLite needs this on every connection
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """(Re)create all tables and load the seed data from schema.sql."""
    with sqlite3.connect(DB_PATH) as conn:
        with open(SCHEMA_PATH, encoding="utf-8") as f:
            conn.executescript(f.read())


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
    for cat in db.execute("SELECT id, name FROM Categories ORDER BY id"):
        items = db.execute(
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
    if occasion_id is None or season_id is None:
        errors.append("Pick an occasion and a season.")
    if rating is not None and not 1 <= rating <= 5:
        errors.append("Rating must be 1–5.")
    if not item_ids:
        errors.append("Pick at least one piece.")
    return name, occasion_id, season_id, rating, item_ids, errors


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
        )
    ]
    for o in outfits:
        o["items"] = [
            dict(r)
            for r in db.execute(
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
            )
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

        db = get_db()
        with db:   # one transaction: commits if both inserts succeed, rolls back otherwise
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
        if errors:
            for e in errors:
                flash(e)
            return render_outfit_form(outfit, item_ids)

        with db:   # update the outfit and replace its items atomically
            db.execute(
                "UPDATE Outfits SET name = ?, occasion_id = ?, season_id = ?, rating = ? WHERE id = ?",
                (name, occasion_id, season_id, rating, outfit_id),
            )
            db.execute("DELETE FROM OutfitItems WHERE outfit_id = ?", (outfit_id,))
            db.executemany(
                "INSERT INTO OutfitItems (outfit_id, item_id) VALUES (?, ?)",
                [(outfit_id, item_id) for item_id in item_ids],
            )
        flash(f"Saved “{name}” ✦")
        return redirect(url_for("list_outfits"))

    selected = [r["item_id"] for r in db.execute(
        "SELECT item_id FROM OutfitItems WHERE outfit_id = ?", (outfit_id,))]
    return render_outfit_form(outfit, selected)


@app.route("/outfits/<int:outfit_id>/delete", methods=["POST"])
def delete_outfit(outfit_id):
    db = get_db()
    row = db.execute("SELECT name FROM Outfits WHERE id = ?", (outfit_id,)).fetchone()
    if row:
        with db:
            # ON DELETE CASCADE also removes its OutfitItems and WearEvents rows
            db.execute("DELETE FROM Outfits WHERE id = ?", (outfit_id,))
        flash(f"Deleted “{row['name']}”")
    return redirect(url_for("list_outfits"))


# ------------------------------------------------------------------
# Requirement 2: Closet insights report
# ------------------------------------------------------------------
REPORT_SQL = """
SELECT i.id, i.name, c.name AS category, col.name AS color, col.hex AS color_hex,
       b.name AS brand, i.price,
       COUNT(w.id)                               AS wears,
       MAX(w.date)                               AS last_worn,
       ROUND(i.price / NULLIF(COUNT(w.id), 0), 2) AS cost_per_wear
FROM Items i
JOIN Categories c   ON c.id   = i.category_id
JOIN Colors col     ON col.id = i.color_id
LEFT JOIN Brands b  ON b.id   = i.brand_id
LEFT JOIN OutfitItems oi ON oi.item_id  = i.id
LEFT JOIN WearEvents w   ON w.outfit_id = oi.outfit_id
                        AND w.date BETWEEN :start AND :end
WHERE (:category IS NULL OR i.category_id = :category)
  AND (:color    IS NULL OR i.color_id    = :color)
  AND (:brand    IS NULL OR i.brand_id    = :brand)
  AND (:season   IS NULL OR i.season_id   = :season)
GROUP BY i.id
ORDER BY wears DESC, i.name
"""


@app.route("/report")
def report():
    # Raw values go back into the form so the user's choices stay selected
    filters = {k: request.args.get(k, "") for k in ("start", "end", "category", "color", "brand", "season")}

    # Parameters for the query: blank dropdown ("Any") -> NULL, which disables that filter
    params = {k: (int(filters[k]) if filters[k].isdigit() else None)
              for k in ("category", "color", "brand", "season")}
    params["start"] = filters["start"] or "0000-01-01"
    params["end"] = filters["end"] or "9999-12-31"

    rows = get_db().execute(REPORT_SQL, params).fetchall()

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
        categories=get_options("Categories"),
        colors=get_options("Colors"),
        brands=get_options("Brands"),
        seasons=get_options("Seasons"),
        filters=filters,
        rows=rows,
        stats=stats,
    )


if __name__ == "__main__":
    if not os.path.exists(DB_PATH):
        init_db()
        print("Created closet.db with seed data")
    app.run(debug=True)
