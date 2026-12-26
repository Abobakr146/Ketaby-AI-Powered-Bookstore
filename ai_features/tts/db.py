"""
db.py
Read-only access to the book chunks stored in Postgres.
"""
import re

import psycopg
from psycopg import sql


class ChunkRepository:
    def __init__(self, settings):
        self.db_url = settings.db_url
        # Identifier() quotes table/column names safely
        self.names = {
            "table": sql.Identifier(*settings.chunks_table.split(".")),
            "book": sql.Identifier(settings.book_id_column),
            "no": sql.Identifier(settings.chunk_no_column),
            "text": sql.Identifier(settings.text_column),
        }

    def _fetch_one(self, query: str, params: tuple):
        with psycopg.connect(self.db_url) as conn:
            return conn.execute(sql.SQL(query).format(**self.names), params).fetchone()

    @staticmethod
    def _chunk_number(value) -> int:
        match = re.search(r"\d+", str(value))
        if not match:
            raise ValueError(f"Invalid chunk title: {value!r}")
        return int(match.group())

    def _chunk_number_sql(self):
        return sql.SQL("regexp_replace({no}, '[^0-9]', '', 'g')::int").format(
            no=self.names["no"]
        )

    def get_text(self, book_id, chunk_no: int) -> str | None:
        row = self._fetch_one(
            "SELECT {text} FROM {table} WHERE {book} = %s AND {no} = %s",
            (book_id, chunk_no))
        return row[0] if row else None

    def get_previous_text(self, book_id, chunk_no: int) -> str | None:
        # "closest smaller number" also works if numbering has gaps
        number = self._chunk_number(chunk_no)
        number_sql = self._chunk_number_sql()
        query = sql.SQL(
            "SELECT {text} FROM {table} WHERE {book} = %s AND {number} < %s "
            "ORDER BY {number} DESC LIMIT 1"
        ).format(number=number_sql, **self.names)
        with psycopg.connect(self.db_url) as conn:
            row = conn.execute(query, (book_id, number)).fetchone()
        return row[0] if row else None

    def get_next_number(self, book_id, chunk_no: int) -> int | None:
        number = -1 if chunk_no == -1 else self._chunk_number(chunk_no)
        number_sql = self._chunk_number_sql()
        query = sql.SQL(
            "SELECT {no} FROM {table} WHERE {book} = %s AND {number} > %s "
            "ORDER BY {number} LIMIT 1"
        ).format(number=number_sql, **self.names)
        with psycopg.connect(self.db_url) as conn:
            row = conn.execute(query, (book_id, number)).fetchone()
        return row[0] if row else None
