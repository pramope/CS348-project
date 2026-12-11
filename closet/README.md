# Digital Closet ✦

CS348 project: a Flask + SQLite web app for building outfits from your closet and seeing which clothes you actually wear.

## Run it

```bash
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. On the first run, `closet.db` is created from `schema.sql` with sample data.

To reset the database back to the sample data (handy before recording a demo):

```bash
flask --app app init-db
```

## Project layout

```
app.py                 routes + all SQL
explain.py             shows which indexes each main query uses
app.yaml               Google App Engine config (cloud deploy)
schema.sql             tables, primary/foreign keys, seed data
templates/
  base.html            layout, header, nav
  outfits.html         outfit gallery (Requirement 1: list + delete)
  outfit_form.html     visual outfit builder (Requirement 1: insert + update)
  report.html          closet insights (Requirement 2)
static/
  style.css            theme
  garments.js          draws each clothing item from its category, name and color
  cheetah.svg, cheetah-pink.svg, fonts/
```

## Requirements map

| Requirement | Where |
|---|---|
| Insert / update / delete on a main table | `Outfits` and the `OutfitItems` junction table: `new_outfit`, `edit_outfit`, `delete_outfit` in `app.py` |
| Filtered report with statistics | `report()` and `REPORT_SQL` in `app.py` |
| UI built from database data | `get_options()` (dropdowns) and `get_closet()` (outfit builder slots and items) |
| SQL injection protection | every query uses `?` / `:name` placeholders; table and column names only come from the `LOOKUP_TABLES` and `REPORT_FILTERS` whitelists |
| Indexes | `schema.sql` "Indexes" section; `python explain.py` prints the query plans that use them |
| Transactions | `transaction()` in `app.py`: `BEGIN IMMEDIATE` for writes, `BEGIN DEFERRED` read snapshot for the report, WAL mode |
| Concurrency | `Outfits.version` + `UPDATE ... WHERE id = ? AND version = ?` in `edit_outfit` blocks lost updates |
