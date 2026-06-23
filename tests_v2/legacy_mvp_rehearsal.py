import sqlite3
from contextlib import closing
from html import escape


def create_app(settings):
    db_path = settings["db_path"]

    def app(environ, start_response):
        with closing(sqlite3.connect(db_path)) as connection:
            connection.row_factory = sqlite3.Row
            row = connection.execute(
                """
                SELECT c.title
                FROM daily_brief_items d
                JOIN hotspot_items h ON h.hotspot_id = d.hotspot_id
                LEFT JOIN candidate_signals c ON c.signal_id = h.signal_id
                ORDER BY d.rank_order
                LIMIT 1
                """
            ).fetchone()
        title = row["title"] if row is not None else "Legacy Daily Brief"
        body = (
            "<!DOCTYPE html><html><body>"
            f"<h1>{escape(title)}</h1>"
            "</body></html>"
        ).encode("utf-8")
        start_response(
            "200 OK",
            [
                ("Content-Type", "text/html; charset=utf-8"),
                ("Content-Length", str(len(body))),
            ],
        )
        return [body]

    return app
