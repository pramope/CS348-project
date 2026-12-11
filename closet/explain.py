"""
Shows how SQLite runs the app's main queries, so you can see the indexes being used.

    python explain.py

Read the output like this:
  SEARCH ... USING INDEX idx_...      -> jumps straight to the matching rows (fast)
  SEARCH ... USING PRIMARY KEY / COVERING INDEX -> also an index lookup
  SCAN <table>                        -> reads every row of that table
"""
import sqlite3

import app

FILTERS = {"start": "2026-09-01", "end": "2026-10-31", "category": "2", "color": "", "brand": "", "season": ""}

QUERIES = [
    ("Closet insights report, Category = Bottom, Sept-Oct  (report page)",
     *app.build_report_query(FILTERS)),
    ("Items in one category  (get_closet -> outfit builder)",
     "SELECT i.id, i.name FROM Items i WHERE i.category_id = ? ORDER BY i.name", (1,)),
    ("Items in one outfit  (my-outfits gallery and edit page)",
     "SELECT item_id FROM OutfitItems WHERE outfit_id = ?", (1,)),
]


def show(conn, title, sql, params):
    print("=" * 78)
    print(title)
    print("-" * 78)
    for row in conn.execute("EXPLAIN QUERY PLAN " + sql, params):
        print("  " + row[3])


if __name__ == "__main__":
    conn = sqlite3.connect(app.DB_PATH)
    for title, sql, params in QUERIES:
        show(conn, title, sql, params)

    print("=" * 78)
    print("SAME REPORT WITHOUT THE INDEXES (on a throwaway in-memory copy of the database)")
    print("-" * 78)
    copy = sqlite3.connect(":memory:")
    conn.backup(copy)                      # closet.db itself is never changed
    for name in ("idx_items_category_color", "idx_outfititems_item", "idx_wearevents_outfit_date"):
        copy.execute(f"DROP INDEX {name}")
    _, sql, params = QUERIES[0]
    for row in copy.execute("EXPLAIN QUERY PLAN " + sql, params):
        print("  " + row[3])
    print("=" * 78)
