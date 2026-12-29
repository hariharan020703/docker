from app.db import parse_database_url


def test_neon_url_is_accepted_unchanged():
    url, args = parse_database_url(
        "postgresql://user:p%40ss@ep-x-pooler.ap-southeast-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
    )
    assert url.drivername == "postgresql+asyncpg"
    assert (url.password, url.database, dict(url.query)) == ("p@ss", "neondb", {})
    assert args == {"ssl": "require"}


def test_postgres_scheme_and_no_sslmode():
    url, args = parse_database_url("postgres://user:pass@localhost:5432/clinic")
    assert (url.drivername, url.port, args) == ("postgresql+asyncpg", 5432, {})
