import asyncio
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.models.customer import Customer
from app.models.inventory import (
    Material,
    MaterialSerial,
    ProjectStockAllocation,
    ProjectStockAllocationSerial,
    StockBalance,
    StockMovement,
    Warehouse,
)
from app.models.project import Project
from app.models.tenant import Tenant
from app.models.user import User
from app.modules.inventory.project_allocation_service import (
    create_project_stock_allocation,
    issue_project_stock_allocation,
    release_project_stock_allocation,
    list_project_stock_allocations,
)


@pytest.fixture
def allocation_context():
    admin_engine = create_async_engine(
        settings.database_url_admin, poolclass=NullPool
    )
    app_engine = create_async_engine(
        settings.database_url_app, poolclass=NullPool
    )
    AdminSession = async_sessionmaker(admin_engine, expire_on_commit=False)
    AppSession = async_sessionmaker(app_engine, expire_on_commit=False)

    tenant_id = uuid4()
    customer_id = uuid4()
    user_id = uuid4()
    project_id = uuid4()
    material_id = uuid4()
    warehouse_id = uuid4()
    serial_material_id = uuid4()
    serial_ids = [uuid4(), uuid4(), uuid4()]

    async def setup():
        async with AdminSession() as db:
            db.add(
                Tenant(
                    id=tenant_id,
                    name="Allocation Test Tenant",
                    slug=f"allocation-test-{tenant_id.hex[:12]}",
                    status="active",
                    plan="test",
                    settings={},
                )
            )
            await db.flush()

            db.add_all([
                Customer(
                    id=customer_id,
                    tenant_id=tenant_id,
                    name="Allocation Test Customer",
                ),
                User(
                    id=user_id,
                    tenant_id=tenant_id,
                    cognito_sub=f"allocation-user-{user_id}",
                    email=f"allocation-{user_id}@example.com",
                    role="tenant_admin",
                    is_active=True,
                ),
                Warehouse(
                    id=warehouse_id,
                    tenant_id=tenant_id,
                    name="Allocation Test Warehouse",
                    is_default=True,
                    is_active=True,
                ),
                Material(
                    id=serial_material_id,
                    tenant_id=tenant_id,
                    sku=f"SERIAL-{serial_material_id.hex[:10]}",
                    name="Serialized Test Solar Module",
                    category="Solar Module",
                    unit_of_measure="unit",
                    is_serialized=True,
                    is_active=True,
                ),
                Material(
                    id=material_id,
                    tenant_id=tenant_id,
                    sku=f"ALLOC-{material_id.hex[:10]}",
                    name="Test Solar Module",
                    category="Solar Module",
                    unit_of_measure="unit",
                    is_serialized=False,
                    is_active=True,
                ),
            ])
            await db.flush()

            db.add_all([
                *[
                    MaterialSerial(
                        id=serial_id,
                        tenant_id=tenant_id,
                        material_id=serial_material_id,
                        warehouse_id=warehouse_id,
                        serial_number=f"SERIAL-{serial_id.hex[:12]}",
                        status="In Stock",
                    )
                    for serial_id in serial_ids
                ],
                Project(
                    id=project_id,
                    tenant_id=tenant_id,
                    customer_id=customer_id,
                    project_manager_id=user_id,
                    project_number=f"ALLOC-{project_id.hex[:8]}",
                    name="Allocation Test Project",
                    status="In Progress",
                ),
                StockBalance(
                    tenant_id=tenant_id,
                    material_id=serial_material_id,
                    warehouse_id=warehouse_id,
                    quantity_on_hand=Decimal("3"),
                    quantity_allocated=Decimal("0"),
                ),
                StockBalance(
                    tenant_id=tenant_id,
                    material_id=material_id,
                    warehouse_id=warehouse_id,
                    quantity_on_hand=Decimal("100"),
                    quantity_allocated=Decimal("0"),
                ),
            ])
            await db.commit()

    asyncio.run(setup())

    yield {
        "tenant_id": tenant_id,
        "user_id": user_id,
        "project_id": project_id,
        "material_id": material_id,
        "serial_material_id": serial_material_id,
        "serial_ids": serial_ids,
        "warehouse_id": warehouse_id,
        "AdminSession": AdminSession,
        "AppSession": AppSession,
    }

    async def cleanup():
        async with AdminSession() as db:
            await db.execute(
                delete(ProjectStockAllocationSerial).where(
                    ProjectStockAllocationSerial.tenant_id == tenant_id
                )
            )
            await db.execute(
                delete(ProjectStockAllocation).where(
                    ProjectStockAllocation.tenant_id == tenant_id
                )
            )
            await db.execute(
                delete(StockMovement).where(
                    StockMovement.tenant_id == tenant_id
                )
            )
            await db.execute(
                delete(StockBalance).where(
                    StockBalance.tenant_id == tenant_id
                )
            )
            await db.execute(
                delete(Project).where(Project.tenant_id == tenant_id)
            )
            await db.execute(
                delete(MaterialSerial).where(
                    MaterialSerial.tenant_id == tenant_id
                )
            )
            await db.execute(
                delete(Material).where(Material.tenant_id == tenant_id)
            )
            await db.execute(
                delete(Warehouse).where(Warehouse.tenant_id == tenant_id)
            )
            await db.execute(
                delete(Customer).where(Customer.tenant_id == tenant_id)
            )
            await db.execute(
                delete(User).where(User.tenant_id == tenant_id)
            )
            await db.execute(delete(Tenant).where(Tenant.id == tenant_id))
            await db.commit()

        await app_engine.dispose()
        await admin_engine.dispose()

    asyncio.run(cleanup())


def test_allocation_reserves_stock_without_reducing_on_hand(
    allocation_context,
):
    context = allocation_context

    async def run_test():
        async with context["AppSession"]() as db:
            await db.execute(
                text(
                    "SELECT set_config("
                    "'app.current_tenant_id', :tenant_id, true)"
                ),
                {"tenant_id": str(context["tenant_id"])},
            )

            actor_result = await db.execute(
                select(User).where(User.id == context["user_id"])
            )
            actor = actor_result.scalar_one()

            allocation = await create_project_stock_allocation(
                db=db,
                tenant_id=context["tenant_id"],
                actor=actor,
                project_id=context["project_id"],
                material_id=context["material_id"],
                warehouse_id=context["warehouse_id"],
                quantity=Decimal("40"),
            )

            assert allocation.quantity_allocated == Decimal("40")
            assert allocation.quantity_issued == Decimal("0")
            assert allocation.quantity_released == Decimal("0")
            assert allocation.status == "Active"

            balance_result = await db.execute(
                select(StockBalance).where(
                    StockBalance.tenant_id == context["tenant_id"],
                    StockBalance.material_id == context["material_id"],
                    StockBalance.warehouse_id == context["warehouse_id"],
                )
            )
            balance = balance_result.scalar_one()

            assert balance.quantity_on_hand == Decimal("100")
            assert balance.quantity_allocated == Decimal("40")

    asyncio.run(run_test())


def test_partial_issue_release_and_over_limit_validation(allocation_context):
    context = allocation_context

    async def run_test():
        async with context["AppSession"]() as db:
            tenant_id = context["tenant_id"]

            async def set_tenant_context():
                await db.execute(
                    text(
                        "SELECT set_config("
                        "'app.current_tenant_id', :tenant_id, true)"
                    ),
                    {"tenant_id": str(tenant_id)},
                )

            await set_tenant_context()

            actor_result = await db.execute(
                select(User).where(User.id == context["user_id"])
            )
            actor = actor_result.scalar_one()

            allocation = await create_project_stock_allocation(
                db=db,
                tenant_id=tenant_id,
                actor=actor,
                project_id=context["project_id"],
                material_id=context["material_id"],
                warehouse_id=context["warehouse_id"],
                quantity=Decimal("40"),
            )
            allocation_id = allocation.id

            allocation = await issue_project_stock_allocation(
                db=db,
                tenant_id=tenant_id,
                actor=actor,
                allocation_id=allocation_id,
                quantity=Decimal("10"),
            )

            assert allocation.quantity_issued == Decimal("10")
            assert allocation.quantity_released == Decimal("0")
            assert allocation.status == "Partially Issued"

            allocation = await release_project_stock_allocation(
                db=db,
                tenant_id=tenant_id,
                actor=actor,
                allocation_id=allocation_id,
                quantity=Decimal("5"),
            )

            assert allocation.quantity_issued == Decimal("10")
            assert allocation.quantity_released == Decimal("5")
            assert allocation.status == "Partially Issued"

            balance_result = await db.execute(
                select(StockBalance).where(
                    StockBalance.tenant_id == tenant_id,
                    StockBalance.material_id == context["material_id"],
                    StockBalance.warehouse_id == context["warehouse_id"],
                )
            )
            balance = balance_result.scalar_one()

            assert balance.quantity_on_hand == Decimal("90")
            assert balance.quantity_allocated == Decimal("25")

            with pytest.raises(HTTPException):
                await issue_project_stock_allocation(
                    db=db,
                    tenant_id=tenant_id,
                    actor=actor,
                    allocation_id=allocation_id,
                    quantity=Decimal("26"),
                )

            await set_tenant_context()

            actor_result = await db.execute(
                select(User).where(User.id == context["user_id"])
            )
            actor = actor_result.scalar_one()

            with pytest.raises(HTTPException):
                await release_project_stock_allocation(
                    db=db,
                    tenant_id=tenant_id,
                    actor=actor,
                    allocation_id=allocation_id,
                    quantity=Decimal("26"),
                )

    asyncio.run(run_test())


def test_serialized_allocation_issue_release_and_reallocation_protection(
    allocation_context,
):
    context = allocation_context

    async def run_test():
        async with context["AppSession"]() as db:
            tenant_id = context["tenant_id"]

            async def set_tenant_context():
                await db.execute(
                    text(
                        "SELECT set_config("
                        "'app.current_tenant_id', :tenant_id, true)"
                    ),
                    {"tenant_id": str(tenant_id)},
                )

            async def load_actor():
                result = await db.execute(
                    select(User).where(User.id == context["user_id"])
                )
                return result.scalar_one()

            await set_tenant_context()
            actor = await load_actor()

            serial_ids = context["serial_ids"]

            allocation = await create_project_stock_allocation(
                db=db,
                tenant_id=tenant_id,
                actor=actor,
                project_id=context["project_id"],
                material_id=context["serial_material_id"],
                warehouse_id=context["warehouse_id"],
                quantity=Decimal("3"),
                serial_ids=serial_ids,
            )
            allocation_id = allocation.id

            assert allocation.quantity_allocated == Decimal("3")
            assert allocation.status == "Active"

            balance_result = await db.execute(
                select(StockBalance).where(
                    StockBalance.tenant_id == tenant_id,
                    StockBalance.material_id == context["serial_material_id"],
                    StockBalance.warehouse_id == context["warehouse_id"],
                )
            )
            balance = balance_result.scalar_one()
            assert balance.quantity_on_hand == Decimal("3")
            assert balance.quantity_allocated == Decimal("3")

            serial_result = await db.execute(
                select(MaterialSerial).where(
                    MaterialSerial.id.in_(serial_ids)
                )
            )
            serials = {serial.id: serial for serial in serial_result.scalars()}
            assert all(serial.status == "Allocated" for serial in serials.values())

            # An actively reserved serial cannot be allocated a second time.
            with pytest.raises(HTTPException) as exc:
                await create_project_stock_allocation(
                    db=db,
                    tenant_id=tenant_id,
                    actor=actor,
                    project_id=context["project_id"],
                    material_id=context["serial_material_id"],
                    warehouse_id=context["warehouse_id"],
                    quantity=Decimal("1"),
                    serial_ids=[serial_ids[0]],
                )

            assert exc.value.status_code == 409

            await set_tenant_context()
            actor = await load_actor()

            allocation = await issue_project_stock_allocation(
                db=db,
                tenant_id=tenant_id,
                actor=actor,
                allocation_id=allocation_id,
                quantity=Decimal("1"),
                serial_ids=[serial_ids[0]],
            )

            assert allocation.quantity_issued == Decimal("1")
            assert allocation.status == "Partially Issued"

            allocation = await release_project_stock_allocation(
                db=db,
                tenant_id=tenant_id,
                actor=actor,
                allocation_id=allocation_id,
                quantity=Decimal("1"),
                serial_ids=[serial_ids[1]],
            )

            assert allocation.quantity_released == Decimal("1")
            assert allocation.quantity_issued == Decimal("1")
            assert allocation.status == "Partially Issued"

            await db.refresh(balance)
            assert balance.quantity_on_hand == Decimal("2")
            assert balance.quantity_allocated == Decimal("1")

            for serial_id, expected_status in (
                (serial_ids[0], "Issued"),
                (serial_ids[1], "In Stock"),
                (serial_ids[2], "Allocated"),
            ):
                serial = await db.get(MaterialSerial, serial_id)
                assert serial.status == expected_status

            assert serials[serial_ids[0]].warehouse_id is None
            assert serials[serial_ids[1]].warehouse_id == context["warehouse_id"]
            assert serials[serial_ids[2]].warehouse_id == context["warehouse_id"]

    asyncio.run(run_test())


def test_allocation_role_and_project_manager_authorization(allocation_context):
    context = allocation_context

    async def run_test():
        tenant_id = context["tenant_id"]
        other_pm_id = uuid4()
        unassigned_pm_id = uuid4()
        sales_id = uuid4()
        readonly_id = uuid4()
        other_project_id = uuid4()

        # Create additional users and a project assigned to another PM.
        async with context["AdminSession"]() as db:
            original_project = await db.get(Project, context["project_id"])
            customer_id = original_project.customer_id

            db.add_all([
                User(
                    id=other_pm_id,
                    tenant_id=tenant_id,
                    cognito_sub=f"allocation-pm-{other_pm_id}",
                    email=f"allocation-pm-{other_pm_id}@example.com",
                    role="project_manager",
                    is_active=True,
                ),
                User(
                    id=unassigned_pm_id,
                    tenant_id=tenant_id,
                    cognito_sub=f"allocation-unassigned-pm-{unassigned_pm_id}",
                    email=f"allocation-unassigned-pm-{unassigned_pm_id}@example.com",
                    role="project_manager",
                    is_active=True,
                ),
                User(
                    id=sales_id,
                    tenant_id=tenant_id,
                    cognito_sub=f"allocation-sales-{sales_id}",
                    email=f"allocation-sales-{sales_id}@example.com",
                    role="sales",
                    is_active=True,
                ),
                User(
                    id=readonly_id,
                    tenant_id=tenant_id,
                    cognito_sub=f"allocation-readonly-{readonly_id}",
                    email=f"allocation-readonly-{readonly_id}@example.com",
                    role="read_only",
                    is_active=True,
                ),
            ])
            await db.flush()

            db.add(
                Project(
                    id=other_project_id,
                    tenant_id=tenant_id,
                    customer_id=customer_id,
                    project_manager_id=other_pm_id,
                    project_number=f"ALLOC-{other_project_id.hex[:8]}",
                    name="Other Manager Project",
                    status="In Progress",
                )
            )
            await db.commit()

        async def call_as(user_id, operation):
            async with context["AppSession"]() as db:
                await db.execute(
                    text(
                        "SELECT set_config("
                        "'app.current_tenant_id', :tenant_id, true)"
                    ),
                    {"tenant_id": str(tenant_id)},
                )
                result = await db.execute(
                    select(User).where(User.id == user_id)
                )
                actor = result.scalar_one()
                return await operation(db, actor)

        # Tenant Admin can allocate to a project managed by another PM.
        async def admin_create(db, actor):
            return await create_project_stock_allocation(
                db=db,
                tenant_id=tenant_id,
                actor=actor,
                project_id=other_project_id,
                material_id=context["material_id"],
                warehouse_id=context["warehouse_id"],
                quantity=Decimal("10"),
            )

        allocation = await call_as(context["user_id"], admin_create)
        allocation_id = allocation.id
        assert allocation.project_id == other_project_id

        # An unassigned Project Manager cannot manage another PM's project.
        async def unassigned_pm_create(db, actor):
            return await create_project_stock_allocation(
                db=db,
                tenant_id=tenant_id,
                actor=actor,
                project_id=other_project_id,
                material_id=context["material_id"],
                warehouse_id=context["warehouse_id"],
                quantity=Decimal("1"),
            )

        with pytest.raises(HTTPException) as exc:
            await call_as(unassigned_pm_id, unassigned_pm_create)

        assert exc.value.status_code == 403

        async def assigned_pm_create(db, actor):
            return await create_project_stock_allocation(
                db=db,
                tenant_id=tenant_id,
                actor=actor,
                project_id=other_project_id,
                material_id=context["material_id"],
                warehouse_id=context["warehouse_id"],
                quantity=Decimal("1"),
            )

        # This manager is assigned to the target project and is allowed.
        assigned_allocation = await call_as(other_pm_id, assigned_pm_create)
        assert assigned_allocation.project_id == other_project_id

        # Sales and Read-only can view allocations.
        async def list_allocations(db, actor):
            return await list_project_stock_allocations(
                db=db,
                tenant_id=tenant_id,
                actor=actor,
            )

        for user_id in (sales_id, readonly_id):
            allocations = await call_as(user_id, list_allocations)
            assert any(item.id == allocation_id for item in allocations)

        # Sales and Read-only cannot create, issue, or release allocations.
        async def forbidden_create(db, actor):
            return await create_project_stock_allocation(
                db=db,
                tenant_id=tenant_id,
                actor=actor,
                project_id=context["project_id"],
                material_id=context["material_id"],
                warehouse_id=context["warehouse_id"],
                quantity=Decimal("1"),
            )

        async def forbidden_issue(db, actor):
            return await issue_project_stock_allocation(
                db=db,
                tenant_id=tenant_id,
                actor=actor,
                allocation_id=allocation_id,
                quantity=Decimal("1"),
            )

        async def forbidden_release(db, actor):
            return await release_project_stock_allocation(
                db=db,
                tenant_id=tenant_id,
                actor=actor,
                allocation_id=allocation_id,
                quantity=Decimal("1"),
            )

        for user_id in (sales_id, readonly_id):
            for operation in (
                forbidden_create,
                forbidden_issue,
                forbidden_release,
            ):
                with pytest.raises(HTTPException) as exc:
                    await call_as(user_id, operation)
                assert exc.value.status_code == 403

    asyncio.run(run_test())


def test_cross_tenant_allocation_isolation(allocation_context):
    context = allocation_context

    async def run_test():
        tenant_b_id = uuid4()
        customer_b_id = uuid4()
        user_b_id = uuid4()
        project_b_id = uuid4()
        material_b_id = uuid4()
        warehouse_b_id = uuid4()

        allocation_b_id = None

        try:
            # Create Tenant B and its independent inventory/project.
            async with context["AdminSession"]() as db:
                db.add(
                    Tenant(
                        id=tenant_b_id,
                        name="Allocation Isolation Tenant B",
                        slug=f"allocation-isolation-{tenant_b_id.hex[:12]}",
                        status="active",
                        plan="test",
                        settings={},
                    )
                )
                await db.flush()

                db.add_all([
                    Customer(
                        id=customer_b_id,
                        tenant_id=tenant_b_id,
                        name="Tenant B Customer",
                    ),
                    User(
                        id=user_b_id,
                        tenant_id=tenant_b_id,
                        cognito_sub=f"allocation-tenant-b-{user_b_id}",
                        email=f"allocation-tenant-b-{user_b_id}@example.com",
                        role="tenant_admin",
                        is_active=True,
                    ),
                    Warehouse(
                        id=warehouse_b_id,
                        tenant_id=tenant_b_id,
                        name="Tenant B Warehouse",
                        is_default=True,
                        is_active=True,
                    ),
                    Material(
                        id=material_b_id,
                        tenant_id=tenant_b_id,
                        sku=f"TENANT-B-{material_b_id.hex[:10]}",
                        name="Tenant B Solar Module",
                        category="Solar Module",
                        unit_of_measure="unit",
                        is_serialized=False,
                        is_active=True,
                    ),
                ])
                await db.flush()

                db.add_all([
                    Project(
                        id=project_b_id,
                        tenant_id=tenant_b_id,
                        customer_id=customer_b_id,
                        project_manager_id=user_b_id,
                        project_number=f"TB-{project_b_id.hex[:8]}",
                        name="Tenant B Project",
                        status="In Progress",
                    ),
                    StockBalance(
                        tenant_id=tenant_b_id,
                        material_id=material_b_id,
                        warehouse_id=warehouse_b_id,
                        quantity_on_hand=Decimal("50"),
                        quantity_allocated=Decimal("0"),
                    ),
                ])
                await db.commit()

            # Tenant B creates its own allocation.
            async with context["AppSession"]() as db:
                await db.execute(
                    text(
                        "SELECT set_config("
                        "'app.current_tenant_id', :tenant_id, true)"
                    ),
                    {"tenant_id": str(tenant_b_id)},
                )
                result = await db.execute(
                    select(User).where(User.id == user_b_id)
                )
                actor_b = result.scalar_one()

                allocation_b = await create_project_stock_allocation(
                    db=db,
                    tenant_id=tenant_b_id,
                    actor=actor_b,
                    project_id=project_b_id,
                    material_id=material_b_id,
                    warehouse_id=warehouse_b_id,
                    quantity=Decimal("10"),
                )
                allocation_b_id = allocation_b.id

            # Tenant A must not see or operate on Tenant B's allocation.
            async with context["AppSession"]() as db:
                tenant_a_id = context["tenant_id"]

                await db.execute(
                    text(
                        "SELECT set_config("
                        "'app.current_tenant_id', :tenant_id, true)"
                    ),
                    {"tenant_id": str(tenant_a_id)},
                )
                result = await db.execute(
                    select(User).where(User.id == context["user_id"])
                )
                actor_a = result.scalar_one()

                visible = await list_project_stock_allocations(
                    db=db,
                    tenant_id=tenant_a_id,
                    actor=actor_a,
                )
                assert all(item.id != allocation_b_id for item in visible)

                with pytest.raises(HTTPException) as issue_exc:
                    await issue_project_stock_allocation(
                        db=db,
                        tenant_id=tenant_a_id,
                        actor=actor_a,
                        allocation_id=allocation_b_id,
                        quantity=Decimal("1"),
                    )
                assert issue_exc.value.status_code == 404

                # The service rolls back after the rejected issue.
                await db.execute(
                    text(
                        "SELECT set_config("
                        "'app.current_tenant_id', :tenant_id, true)"
                    ),
                    {"tenant_id": str(tenant_a_id)},
                )
                result = await db.execute(
                    select(User).where(User.id == context["user_id"])
                )
                actor_a = result.scalar_one()

                with pytest.raises(HTTPException) as release_exc:
                    await release_project_stock_allocation(
                        db=db,
                        tenant_id=tenant_a_id,
                        actor=actor_a,
                        allocation_id=allocation_b_id,
                        quantity=Decimal("1"),
                    )
                assert release_exc.value.status_code == 404

            # Verify Tenant B's allocation and balance were not modified.
            async with context["AppSession"]() as db:
                await db.execute(
                    text(
                        "SELECT set_config("
                        "'app.current_tenant_id', :tenant_id, true)"
                    ),
                    {"tenant_id": str(tenant_b_id)},
                )

                balance_result = await db.execute(
                    select(StockBalance).where(
                        StockBalance.tenant_id == tenant_b_id,
                        StockBalance.material_id == material_b_id,
                        StockBalance.warehouse_id == warehouse_b_id,
                    )
                )
                balance = balance_result.scalar_one()

                assert balance.quantity_on_hand == Decimal("50")
                assert balance.quantity_allocated == Decimal("10")

        finally:
            # Remove only the records created for Tenant B.
            async with context["AdminSession"]() as db:
                await db.execute(
                    delete(ProjectStockAllocationSerial).where(
                        ProjectStockAllocationSerial.tenant_id == tenant_b_id
                    )
                )
                await db.execute(
                    delete(ProjectStockAllocation).where(
                        ProjectStockAllocation.tenant_id == tenant_b_id
                    )
                )
                await db.execute(
                    delete(StockMovement).where(
                        StockMovement.tenant_id == tenant_b_id
                    )
                )
                await db.execute(
                    delete(StockBalance).where(
                        StockBalance.tenant_id == tenant_b_id
                    )
                )
                await db.execute(
                    delete(Project).where(Project.tenant_id == tenant_b_id)
                )
                await db.execute(
                    delete(MaterialSerial).where(
                        MaterialSerial.tenant_id == tenant_b_id
                    )
                )
                await db.execute(
                    delete(Material).where(Material.tenant_id == tenant_b_id)
                )
                await db.execute(
                    delete(Warehouse).where(Warehouse.tenant_id == tenant_b_id)
                )
                await db.execute(
                    delete(Customer).where(Customer.tenant_id == tenant_b_id)
                )
                await db.execute(
                    delete(User).where(User.tenant_id == tenant_b_id)
                )
                await db.execute(
                    delete(Tenant).where(Tenant.id == tenant_b_id)
                )
                await db.commit()

    asyncio.run(run_test())
