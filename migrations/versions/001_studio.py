from pathlib import Path
from alembic import op

revision = "001"
down_revision = None


def upgrade():
    for statement in Path(__file__).with_name("001_schema.sql").read_text().split(";"):
        if statement.strip():
            op.execute(statement)


def downgrade():
    for name in reversed(Path(__file__).with_name("001_tables.txt").read_text().splitlines()):
        op.drop_table(name)
