"""Remove only rows belonging to the uniquely prefixed Cypress tenant."""
import json
import re
import sys

from sqlalchemy import delete, select, tuple_

from app.main import app  # noqa: F401 - register every model in Base.metadata
from app.db.session import Base, engine


prefix = sys.argv[1] if len(sys.argv) > 1 else ""
if not re.fullmatch(r"qa_e2e_[a-z0-9]+_", prefix):
    raise SystemExit("Refusing cleanup: invalid E2E prefix")

tables = Base.metadata.tables
users = tables["users"]
clinics = tables["clinics"]


def key_filter(table, keys):
    primary_keys = list(table.primary_key.columns)
    if not primary_keys:
        raise RuntimeError(f"Refusing cleanup of table without a primary key: {table.name}")
    if len(primary_keys) == 1:
        return primary_keys[0].in_([key[0] for key in keys])
    return tuple_(*primary_keys).in_(list(keys))


with engine.begin() as connection:
    matching_users = [
        row for row in connection.execute(select(users.c.id, users.c.email, users.c.clinic_id)).all()
        if row.email.startswith(prefix) and row.email.endswith("@example.com")
    ]
    user_ids = {row.id for row in matching_users}
    clinic_ids = {row.clinic_id for row in matching_users if row.clinic_id is not None}
    matching_clinics = []
    if clinic_ids:
        matching_clinics = [
            row for row in connection.execute(
                select(clinics.c.id, clinics.c.name).where(clinics.c.id.in_(clinic_ids))
            ).all()
            if row.name.startswith(prefix)
        ]
        if len(matching_clinics) != len(clinic_ids):
            raise SystemExit("Refusing cleanup: E2E account references a clinic without the unique prefix")

    if not user_ids and not matching_clinics:
        print(json.dumps({"deleted": False, "rows": 0}))
        raise SystemExit(0)

    tracked = {}
    if user_ids:
        tracked[users] = {(user_id,) for user_id in user_ids}
    if matching_clinics:
        tracked[clinics] = {(row.id,) for row in matching_clinics}

    ordered_tables = list(Base.metadata.sorted_tables)
    target_clinic_ids = {key[0] for key in tracked.get(clinics, set())}
    changed = True
    while changed:
        changed = False
        for table in ordered_tables:
            primary_keys = list(table.primary_key.columns)
            if not primary_keys:
                continue
            if target_clinic_ids and "clinic_id" in table.c:
                child_keys = connection.execute(
                    select(*primary_keys).where(table.c.clinic_id.in_(target_clinic_ids))
                ).all()
                known = tracked.setdefault(table, set())
                before = len(known)
                known.update(tuple(row) for row in child_keys)
                changed = changed or len(known) != before
            for foreign_key in table.foreign_keys:
                parent = foreign_key.column.table
                parent_keys = tracked.get(parent)
                if not parent_keys:
                    continue
                parent_primary_keys = list(parent.primary_key.columns)
                referenced_values = connection.execute(
                    select(foreign_key.column).where(key_filter(parent, parent_keys))
                ).scalars().all()
                if not referenced_values:
                    continue
                child_keys = connection.execute(
                    select(*primary_keys).where(foreign_key.parent.in_(set(referenced_values)))
                ).all()
                known = tracked.setdefault(table, set())
                before = len(known)
                known.update(tuple(row) for row in child_keys)
                changed = changed or len(known) != before

    deleted_rows = 0
    for table in reversed(ordered_tables):
        keys = tracked.get(table)
        if keys:
            result = connection.execute(delete(table).where(key_filter(table, keys)))
            deleted_rows += max(result.rowcount or 0, 0)

print(json.dumps({"deleted": True, "rows": deleted_rows, "clinics": len(matching_clinics), "accounts": len(user_ids)}))