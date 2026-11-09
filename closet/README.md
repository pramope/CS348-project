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
| SQL injection protection | every query uses `?` / `:name` placeholders; table names are checked against `LOOKUP_TABLES` |
| Transactions | `with db:` blocks wrap each outfit insert, update and delete |
