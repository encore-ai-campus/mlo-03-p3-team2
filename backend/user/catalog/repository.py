from sqlalchemy import Connection, text


def categories(conn: Connection) -> list[dict]:
    sql = """
        SELECT   *
        FROM     categories
        ORDER BY display_order
               , id
        """
    return [dict(row) for row in conn.execute(text(sql)).mappings()]


def keywords(conn: Connection) -> list[dict]:
    sql = """
        SELECT   *
        FROM     popular_keywords
        WHERE    is_active
        ORDER BY display_order
               , id
        """
    return [dict(row) for row in conn.execute(text(sql)).mappings()]
