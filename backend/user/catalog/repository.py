from sqlalchemy import Connection, text

from user.errors import AppError

ChannelValues = dict[str, str | None]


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


def channels(conn: Connection) -> list[dict]:
    sql = """
        SELECT   id
               , name
               , description
               , avatar_emoji
               , avatar_url
               , banner_url
        FROM     channels
        ORDER BY name
               , id
        """
    return [dict(row) for row in conn.execute(text(sql)).mappings()]


def channel(conn: Connection, channel_id: int) -> dict:
    row = (
        conn.execute(text("SELECT * FROM channels WHERE id = :id"), {"id": channel_id})
        .mappings()
        .first()
    )
    if row is None:
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
    result = dict(row)
    result["follower_count"] = conn.execute(
        text("SELECT COUNT(*) FROM channel_follows WHERE channel_id = :id"),
        {"id": channel_id},
    ).scalar()
    return result


def create_channel(conn: Connection, payload: ChannelValues) -> dict:
    sql = """
        INSERT INTO channels (name
                            , description
                            , avatar_emoji
                            , avatar_url
                            , banner_url
                             )
        VALUES      (:name
                    , :description
                    , :avatar_emoji
                    , :avatar_url
                    , :banner_url
                     )
        """
    result = conn.execute(text(sql), payload)
    return channel(conn, int(result.lastrowid))


def update_channel(conn: Connection, channel_id: int, payload: ChannelValues) -> dict:
    columns = ("name", "description", "avatar_emoji", "avatar_url", "banner_url")
    assignments = ",\n                       ".join(
        f"{column} = :{column}" for column in columns if column in payload
    )
    sql = f"""
        UPDATE   channels
        SET      {assignments}
        WHERE    id = :channel_id
        """
    conn.execute(text(sql), {**payload, "channel_id": channel_id})
    return channel(conn, channel_id)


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
