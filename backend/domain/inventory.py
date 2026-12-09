from core.errors import DomainError


def bank(conn, code):
    row = conn.execute("SELECT * FROM model_banks WHERE code=%s", (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Sand-table bank section not found")
    return row


def store(conn, code, lock=False):
    query = "SELECT * FROM grain_stores WHERE code=%s"
    row = conn.execute(query + (" FOR UPDATE" if lock else ""), (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Teaching granule store not found")
    return row


def adjust(conn, code, delta):
    return conn.execute(
        "UPDATE grain_stores SET available_g=available_g+%s WHERE code=%s RETURNING available_g",
        (delta, code),
    ).fetchone()["available_g"]
