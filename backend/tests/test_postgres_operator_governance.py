"""PostgreSQL-only race test for the invariant that one active owner must remain."""
import asyncio
import os
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth import OperatorPrincipal
from app.models.audit_event import AuditEvent
from app.models.operator import Operator
from app.routes.governance import update_operator
from app.schemas.operator import OperatorUpdate

DATABASE_URL = os.getenv("TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(
    not DATABASE_URL.startswith("postgresql+asyncpg://"),
    reason="Set TEST_DATABASE_URL to an isolated, migrated PostgreSQL test database.",
)


@pytest.mark.asyncio
async def test_concurrent_owner_demotions_cannot_remove_every_active_owner():
    engine = create_async_engine(DATABASE_URL, pool_size=5, max_overflow=0)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    suffix = uuid4().hex[:10]
    first = Operator(
        email=f"owner-a-{suffix}@example.org",
        full_name="Owner A",
        password_hash="$2b$12$" + ("a" * 53),
        role="owner",
        is_active=True,
    )
    second = Operator(
        email=f"owner-b-{suffix}@example.org",
        full_name="Owner B",
        password_hash="$2b$12$" + ("b" * 53),
        role="owner",
        is_active=True,
    )
    ids = []
    try:
        async with factory() as setup:
            setup.add_all([first, second])
            await setup.commit()
            ids = [first.id, second.id]

        actors = [
            OperatorPrincipal(first.id, first.email, first.full_name, "owner"),
            OperatorPrincipal(second.id, second.email, second.full_name, "owner"),
        ]
        barrier = asyncio.Barrier(2)

        async def demote(actor, target_id):
            async with factory() as session:
                await barrier.wait()
                try:
                    await update_operator(
                        target_id,
                        OperatorUpdate(role="dispatcher"),
                        None,
                        actor,
                        session,
                    )
                    return "updated"
                except HTTPException as exc:
                    return exc.status_code

        outcomes = await asyncio.gather(
            demote(actors[0], second.id),
            demote(actors[1], first.id),
        )
        assert outcomes.count("updated") == 1
        assert outcomes.count(409) == 1

        async with factory() as verify:
            active_owners = await verify.scalar(
                select(func.count()).select_from(Operator).where(
                    Operator.role == "owner",
                    Operator.is_active.is_(True),
                    Operator.id.in_(ids),
                )
            )
            assert active_owners == 1
    finally:
        if ids:
            async with factory() as cleanup:
                await cleanup.execute(
                    delete(AuditEvent).where(AuditEvent.entity_id.in_(ids))
                )
                await cleanup.execute(delete(Operator).where(Operator.id.in_(ids)))
                await cleanup.commit()
        await engine.dispose()
