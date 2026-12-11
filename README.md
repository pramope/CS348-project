# ✦ CS348 Project: Digital Closet

A database-backed web app for building outfits from the clothes you own and finding out which ones you actually wear. Built with Flask and SQLite.

**Live demo:** https://digital-closet-paula.uc.r.appspot.com

![Outfit builder](docs/outfit-builder.png)

## Features

- **Visual outfit builder:** swap tops, bottoms, shoes, outerwear and accessories with arrow buttons, or hit *shuffle* for a random fit. Each piece is drawn from its category, name and color in the database.
- **Outfit gallery:** every saved outfit shown as a mini mannequin, with its occasion, season and rating. Create, edit and delete outfits.
- **Closet insights report:** filter by date range, category, color, brand and season to see how often each item was worn, when it was last worn, its cost per wear, and how much of your closet you really use.
- **Safe for multiple users:** edits are version-checked, so two people editing the same outfit can't overwrite each other.

| My outfits | Closet insights |
| --- | --- |
| ![My outfits](docs/my-outfits.png) | ![Closet insights report](docs/report.png) |

## Tech stack

| Layer | Technology |
| --- | --- |
| Back end | Python 3, Flask |
| Database | SQLite (WAL mode) |
| Front end | Jinja2 templates, HTML/CSS, vanilla JavaScript (SVG garment drawings) |
| Deployment | Google App Engine config included (`app.yaml`) |

## Run it locally

```bash
git clone https://github.com/<your-username>/CS348-project.git
cd CS348-project
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
cd closet
pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5000**. On the first run, `closet.db` is created from `schema.sql` with sample data.

Useful commands (run from `closet/`):

```bash
flask --app app init-db    # reset the database to the sample data
python explain.py          # show which indexes the main queries use
```

> On a Mac, if port 5000 is taken by AirPlay Receiver, run `PORT=5001 python app.py` and open port 5001 instead.

## Database design

| Table | Primary key | Foreign keys | Purpose |
| --- | --- | --- | --- |
| Categories, Colors, Brands, Seasons, Occasions | `id` | none | Lookup tables that fill the dropdowns |
| Items | `id` | category_id, color_id, brand_id, season_id | One piece of clothing |
| **Outfits** | `id` | occasion_id, season_id | Main table for create / edit / delete; has a `version` column for concurrency control |
| OutfitItems | (`outfit_id`, `item_id`) | outfit_id → Outfits, item_id → Items | Junction table: which items are in which outfit |
| WearEvents | `id` | outfit_id → Outfits | Each time an outfit was worn |

Deleting an outfit cascades to its OutfitItems and WearEvents rows. Wear counts are not stored; the report calculates them from WearEvents so they can't drift out of sync.

## Course concepts

### SQL injection protection
Every query is a **prepared statement** with `?` or `:name` placeholders; user input is never concatenated into SQL. Table and column names (which can't be parameters) come only from fixed whitelists: `LOOKUP_TABLES` and `REPORT_FILTERS` in `app.py`. Report filters must be numeric or they're ignored, and Jinja auto-escapes all output.

### Indexes
| Index | Supports | Used by |
| --- | --- | --- |
| `idx_items_category_color` on Items(category_id, color_id) | `WHERE category_id = ? [AND color_id = ?]` | Outfit builder, report filters |
| `idx_outfititems_item` on OutfitItems(item_id) | `JOIN OutfitItems ON item_id = ...` | Closet insights report |
| `idx_wearevents_outfit_date` on WearEvents(outfit_id, date) | `JOIN WearEvents ON outfit_id = ... AND date BETWEEN ...` | Closet insights report, cascade deletes |

Run `python explain.py` to see SQLite's query plans using each index, compared with the same report without them.

### Transactions and isolation
- A `transaction()` helper wraps every multi-step change (e.g. an outfit plus its items) so it commits or rolls back as a unit.
- Writes use `BEGIN IMMEDIATE` so concurrent saves queue up (`busy_timeout`) instead of failing; the report reads inside `BEGIN DEFERRED` for one consistent snapshot. WAL mode lets readers and writers run at the same time.
- SQLite runs transactions at the **SERIALIZABLE** isolation level.
- **Optimistic concurrency control:** the edit page remembers the outfit's `version`, and the update only succeeds `WHERE id = ? AND version = ?`. If someone else saved first, the edit is rejected instead of silently overwriting their changes (prevents lost updates).

## Project structure

```
closet/
├── app.py              Flask routes and all SQL
├── schema.sql          tables, keys, indexes, sample data
├── explain.py          prints query plans to show index usage
├── app.yaml            Google App Engine config
├── requirements.txt
├── templates/
│   ├── base.html           layout and navigation
│   ├── outfits.html        outfit gallery
│   ├── outfit_form.html    visual outfit builder (create / edit)
│   └── report.html         closet insights report
└── static/
    ├── style.css           theme
    ├── garments.js         draws each clothing item as SVG
    ├── cheetah.svg, cheetah-pink.svg
    └── fonts/              Rubik and Rubik Bubbles (SIL Open Font License)
```

## Deploy to Google Cloud (optional)

From `closet/`, with the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) installed:

```bash
gcloud app create          # first time only
gcloud app deploy
gcloud app browse
```

App Engine's disk is read-only except `/tmp`, so the database lives at `/tmp/closet.db` and resets to the sample data whenever the instance restarts.
