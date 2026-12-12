from app.core.config import Settings


def test_database_url_normalization_for_neon_and_render():
    s1 = Settings(DATABASE_URL="postgres://user:pass@ep-1.neon.tech/neondb?sslmode=require")
    assert s1.sqlalchemy_database_url == "postgresql+psycopg://user:pass@ep-1.neon.tech/neondb?sslmode=require"

    s2 = Settings(DATABASE_URL="postgresql://user:pass@ep-1.neon.tech/neondb?sslmode=require")
    assert s2.sqlalchemy_database_url == "postgresql+psycopg://user:pass@ep-1.neon.tech/neondb?sslmode=require"

    s3 = Settings(DATABASE_URL="sqlite:///./splora360.db")
    assert s3.sqlalchemy_database_url == "sqlite:///./splora360.db"
