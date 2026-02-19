import os
import logging
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text
from utils.config import settings
import psycopg2

logger = logging.getLogger(__name__)
DATABASE_URL = (
    f"postgresql+asyncpg://{os.getenv('PG_USER')}:{os.getenv('PG_PASSWORD')}"
    f"@{os.getenv('PG_HOST')}:{os.getenv('PG_PORT')}/{os.getenv('PG_DBNAME')}"
)

def get_pg_connection():
    try:
        conn = psycopg2.connect(
            dbname=settings.PG_DBNAME,
            user=settings.PG_USER,
            password=settings.PG_PASSWORD,
            host=settings.PG_HOST,
            port=settings.PG_PORT
        )
        return conn
    except Exception as e:
        logger.exception("[Postgres] Error connecting to PostgreSQL")
        raise

engine = create_async_engine(DATABASE_URL, pool_size=10, max_overflow=20)
async_session = sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

async def create_schema_if_not_exists(schema_name: str):
    async with async_session() as session:
        await session.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema_name}";'))
        await session.commit()

async def create_table_if_not_exists(schema_name: str, table_name: str, columns: list):
    await create_schema_if_not_exists(schema_name)
    if 'original_id' not in columns:
        columns.append('original_id')
    full_table_name = f'"{schema_name}"."{table_name}"'
    cols_defs = ", ".join([f'"{col}" TEXT' for col in columns])
    create_query = f'''
        CREATE TABLE IF NOT EXISTS {full_table_name} (
            id SERIAL PRIMARY KEY,
            {cols_defs},
            UNIQUE ("original_id")
        );
    '''
    async with async_session() as session:
        await session.execute(text(create_query))
        await session.commit()

async def insert_documents_async(schema_name: str, table_name: str, documents: list):
    if not documents:
        return
    all_keys = set()
    for doc in documents:
        all_keys.update(doc.keys())
    all_keys = list(all_keys)
    await create_table_if_not_exists(schema_name, table_name, all_keys)

    columns_str = ", ".join([f'"{col}"' for col in all_keys])
    placeholders = ", ".join([f":{col}" for col in all_keys])
    update_clause = ", ".join([f'"{col}" = EXCLUDED."{col}"' for col in all_keys if col != "original_id"])

    insert_query = f'''
        INSERT INTO "{schema_name}"."{table_name}" ({columns_str})
        VALUES ({placeholders})
        ON CONFLICT ("original_id") DO UPDATE SET {update_clause};
    '''

    rows = [
        {col: (str(doc.get(col)) if doc.get(col) is not None else None) for col in all_keys}
        for doc in documents
    ]

    async with async_session() as session:
        await session.execute(text(insert_query), rows)
        await session.commit()

async def delete_document_async(schema_name: str, table_name: str, original_id: str):
    full_table_name = f'"{schema_name}"."{table_name}"'
    delete_query = f'''
        DELETE FROM {full_table_name}
        WHERE "original_id" = :id
    '''
    async with async_session() as session:
        await session.execute(text(delete_query), {"id": original_id})
        await session.commit()

REQUIRED_FIELDS = {
    "brokers": [
        "name",
        "commissionPercent",
        "yearStartedInRealEstate",
        "realEstateLicenseDetails_licenseNo",
        "realEstateLicenseDetails_licenseIssueDate",
        "realEstateLicenseDetails_licenseExpirationDate",
        "country", "state", "city",
        "status", "createdAt", "updatedAt"
    ],
    "lands": [
        "name",
        "propertyType",
        "purchasePrice",
        "currentMarketValue",
        "plotSize",
        "sizeType",
        "isAnyConstructionExists",
        "isOnLease",
        "occupancyStatus",
        "ownerName",
        "country", "state", "city",
        "status", "createdAt", "updatedAt"
    ],
    "leads": [
        "name",
        "sourceType",
        "broker",
        "project",
        "minBudget",
        "maxBudget",
        "buyingTimeline",
        "leadStatus",
        "rotationCount",
        "lastActivity",
        "status",
        "commissionPercent",
        "createdAt", "updatedAt"
    ],
    "lead-assignments": [
        "lead",
        "team",
        "assignee",
        "defaultPrimary",
        "defaultSecondary",
        "status",
        "createdAt", "updatedAt"
    ],
    "projects": [
        "name",
        "projectType",
        "projectStatus",
        "minBudget",
        "maxBudget",
        "startDate",
        "completionDate",
        "noOfUnitsResidential",
        "noOfUnitsCommercial",
        "totalRentRevenue",
        "totalRentAmountRequired",
        "totalSaleRevenue",
        "totalSaleAmountRequired",
        "totalSoldUnits",
        "totalBookedUnits",
        "totalBookingCancelled",
        "totalRefundedAmount",
        "country", "state", "city",
        "status", "createdAt", "updatedAt"
    ],
    "properties": [
        "propertyType",
        "blockName",
        "floorName",
        "series",
        "shopNo",
        "flatNo",
        "furnishedStatus",
        "minBudget",
        "maxBudget",
        "facing",
        "carpetArea",
        "builtUpArea",
        "superBuiltUpArea",
        "builtUpAreaType",
        "superBuiltUpAreaType",
        "propertyStatus",
        "status",
        "createdAt", "updatedAt"
    ],
    "property-bookings": [
        "lead",
        "project",
        "property",
        "bookingDate",
        "bookingType",
        "bookingPaymentStatus",
        "financeDeptStatus",
        "status",
        "createdAt", "updatedAt"
    ],
    "property-payments": [
        "project",
        "property",
        "booking",
        "paymentType",
        "transactionType",
        "amount",
        "paymentStatus",
        "paymentMode",
        "receivedOn",
        "createdAt", "updatedAt"
    ],
    "broker-payments": [
        "project",
        "property",
        "booking",
        "lead",
        "broker",
        "amount",
        "paymentStatus",
        "paymentMode",
        "createdAt", "updatedAt"
    ],
    "rent-payments": [
        "project",
        "property",
        "tenant",
        "startDate",
        "endDate",
        "amount",
        "amountPaid",
        "paymentStatus",
        "paymentMode",
        "receivedOn",
        "createdAt", "updatedAt"
    ],
    "tenants": [
        "name",
        "project",
        "property",
        "totalMember",
        "bookingDate",
        "bookingType",
        "rentAmount",
        "rentIncrement",
        "depositAmount",
        "rentStartDate",
        "rentAgreementStartDate",
        "rentPaymentGeneratedOn",
        "leavingDate",
        "dueRentAmount",
        "tenantStatus",
        "status",
        "createdAt", "updatedAt"
    ],
    "general-expenses": [
        "payeeName",
        "expenseType",
        "amount",
        "taxes",
        "payableAmount",
        "paymentMode",
        "dateOfPayment",
        "status",
        "createdAt", "updatedAt"
    ],
    "lead-rotations": [
        "lead",
        "team",
        "assignee",
        "date",
        "rotationCount",
        "status",
        "createdAt", "updatedAt"
    ]
}


