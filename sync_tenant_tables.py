from sqlalchemy import select, text
from sqlalchemy.orm import Session


from app.core.database import TenantBase, engine
from app.core.dependencies import TENANT_SCHEMA_PATTERN
from app.models.company import Company
from app.models.project import Project  # noqa: F401
from app.models.user import User 
from app.models.task import Task  # noqa: F401 # noqa: F401


def sync_all_tenants() -> None:
    with Session(engine) as db:
        try:
            companies = db.scalars(select(Company)).all()
            for company in companies:
                if not TENANT_SCHEMA_PATTERN.match(company.schema_name):
                    raise ValueError(f"Invalid tenant schema: {company.schema_name}")

                db.execute(text(f'SET search_path TO "{company.schema_name}"'))
                conn = db.connection()
                TenantBase.metadata.create_all(bind=conn)
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_tasks_status ON tasks (status)"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_tasks_project_id ON tasks (project_id)"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_tasks_assigned_to ON tasks (assigned_to)"))
                print(f"Synced tables for {company.name} ({company.schema_name})")

            db.commit()
        finally:
            db.execute(text("SET search_path TO public"))


if __name__ == "__main__":
    sync_all_tenants()