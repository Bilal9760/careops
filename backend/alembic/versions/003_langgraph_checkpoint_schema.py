"""Provision LangGraph PostgresSaver tables for the least-privileged runtime role.

Revision ID: 003_langgraph_checkpoint_schema
Revises: 002_add_approval_proposer
"""

from alembic import op


revision = "003_langgraph_checkpoint_schema"
down_revision = "002_add_approval_proposer"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # These definitions mirror langgraph.checkpoint.postgres.base.MIGRATIONS for the
    # installed PostgresSaver contract. Runtime startup only reads this schema; it
    # never calls PostgresSaver.setup() with the application credential.
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS checkpoint_migrations (
            v INTEGER PRIMARY KEY
        );
        CREATE TABLE IF NOT EXISTS checkpoints (
            thread_id TEXT NOT NULL,
            checkpoint_ns TEXT NOT NULL DEFAULT '',
            checkpoint_id TEXT NOT NULL,
            parent_checkpoint_id TEXT,
            type TEXT,
            checkpoint JSONB NOT NULL,
            metadata JSONB NOT NULL DEFAULT '{}',
            PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id)
        );
        CREATE TABLE IF NOT EXISTS checkpoint_blobs (
            thread_id TEXT NOT NULL,
            checkpoint_ns TEXT NOT NULL DEFAULT '',
            channel TEXT NOT NULL,
            version TEXT NOT NULL,
            type TEXT NOT NULL,
            blob BYTEA,
            PRIMARY KEY (thread_id, checkpoint_ns, channel, version)
        );
        CREATE TABLE IF NOT EXISTS checkpoint_writes (
            thread_id TEXT NOT NULL,
            checkpoint_ns TEXT NOT NULL DEFAULT '',
            checkpoint_id TEXT NOT NULL,
            task_id TEXT NOT NULL,
            idx INTEGER NOT NULL,
            channel TEXT NOT NULL,
            type TEXT,
            blob BYTEA NOT NULL,
            task_path TEXT NOT NULL DEFAULT '',
            PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id, task_id, idx)
        );
        ALTER TABLE checkpoint_blobs ALTER COLUMN blob DROP NOT NULL;
        CREATE INDEX IF NOT EXISTS checkpoints_thread_id_idx ON checkpoints(thread_id);
        CREATE INDEX IF NOT EXISTS checkpoint_blobs_thread_id_idx ON checkpoint_blobs(thread_id);
        CREATE INDEX IF NOT EXISTS checkpoint_writes_thread_id_idx ON checkpoint_writes(thread_id);
        INSERT INTO checkpoint_migrations (v)
        SELECT generate_series
        FROM generate_series(0, 9)
        ON CONFLICT (v) DO NOTHING;
        """
    )
    # The role is created by revision 001. It needs checkpoint DML, but no schema
    # ownership or DDL privileges.
    op.execute(
        """
        GRANT SELECT ON checkpoint_migrations TO careops_app;
        GRANT SELECT, INSERT, UPDATE, DELETE
        ON checkpoints, checkpoint_blobs, checkpoint_writes
        TO careops_app;
        """
    )


def downgrade() -> None:
    # Do not drop checkpoint data during a normal downgrade. Removing this revision
    # must be an explicit operator decision because checkpoints may be needed for
    # workflow recovery.
    op.execute(
        """
        REVOKE SELECT ON checkpoint_migrations FROM careops_app;
        REVOKE SELECT, INSERT, UPDATE, DELETE
        ON checkpoints, checkpoint_blobs, checkpoint_writes
        FROM careops_app;
        """
    )
