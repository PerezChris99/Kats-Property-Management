import pytest

from app.extensions import db
from app.release_preflight import check_active_owner
from conftest import create_user


def test_release_requires_at_least_one_active_owner(app):
    with pytest.raises(RuntimeError, match="active owner"):
        with db.engine.connect() as connection:
            check_active_owner(connection)

    owner = create_user("single-owner@example.invalid", "OWNER")
    with db.engine.connect() as connection:
        check_active_owner(connection)

    owner.is_active = False
    db.session.commit()
    with pytest.raises(RuntimeError, match="active owner"):
        with db.engine.connect() as connection:
            check_active_owner(connection)
