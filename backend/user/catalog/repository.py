from sqlalchemy import Connection, text

from user.db import one, rows


def categories(conn: Connection) -> list[dict]:
    return rows(
        conn,
        """
        SELECT   *
        FROM     categories
        ORDER BY display_order
               , id
        """,
    )


def keywords(conn: Connection) -> list[dict]:
    return rows(
        conn,
        """
        SELECT   *
        FROM     popular_keywords
        WHERE    is_active
        ORDER BY display_order
               , id
        """,
    )


def channel(conn: Connection, channel_id: int) -> dict:
    result = one(conn, "SELECT * FROM channels WHERE id = :id", id=channel_id)
    result["follower_count"] = conn.scalar(
        text("SELECT COUNT(*) FROM channel_follows WHERE channel_id = :id"),
        {"id": channel_id},
    )
    return result


def set_follow(
    conn: Connection, channel_id: int, user_id: int, is_following: bool
) -> dict:
    if is_following:
        sql = """
            INSERT INTO channel_follows (channel_id
                                       , user_id
                                        )
            VALUES      (:channel
                       , :user
                        )
            ON DUPLICATE KEY UPDATE user_id = :user
        """
    else:
        sql = """
            DELETE FROM channel_follows
            WHERE       channel_id = :channel
            AND         user_id    = :user
        """
    conn.execute(text(sql), {"channel": channel_id, "user": user_id})
    return channel(conn, channel_id)
