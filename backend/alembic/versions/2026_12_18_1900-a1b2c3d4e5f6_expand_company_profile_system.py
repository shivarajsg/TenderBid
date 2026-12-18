"""expand_company_profile_system

Revision ID: a1b2c3d4e5f6
Revises: 8e1d2c3b4a5f
Create Date: 2026-12-18 19:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = '8e1d2c3b4a5f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Relax strict non-null requirements on optional company fields for progressive completion
    op.alter_column('companies', 'registration_number', existing_type=sa.String(length=100), nullable=True)
    op.alter_column('companies', 'sector', existing_type=sa.String(length=100), nullable=True)
    op.alter_column('companies', 'incorporation_date', existing_type=sa.Date(), nullable=True)

    # 2. Add general, address, contact, financial summary, banking, and operational columns on companies
    op.add_column('companies', sa.Column('trade_name', sa.String(length=255), nullable=True))
    op.add_column('companies', sa.Column('cin_number', sa.String(length=50), nullable=True))
    op.add_column('companies', sa.Column('udyam_number', sa.String(length=50), nullable=True))
    op.add_column('companies', sa.Column('pan_number', sa.String(length=20), nullable=True))
    op.add_column('companies', sa.Column('gstin_number', sa.String(length=30), nullable=True))
    op.add_column('companies', sa.Column('tan_number', sa.String(length=20), nullable=True))
    op.add_column('companies', sa.Column('entity_type', sa.String(length=80), nullable=True))
    op.add_column('companies', sa.Column('ownership_type', sa.String(length=80), nullable=True))
    op.add_column('companies', sa.Column('secondary_industry', sa.String(length=120), nullable=True))
    op.add_column('companies', sa.Column('primary_business_activity', sa.String(length=255), nullable=True))
    op.add_column('companies', sa.Column('website', sa.String(length=255), nullable=True))
    op.add_column('companies', sa.Column('year_of_establishment', sa.Integer(), nullable=True))
    op.add_column('companies', sa.Column('employee_count', sa.Integer(), nullable=True))
    op.add_column('companies', sa.Column('business_overview', sa.Text(), nullable=True))
    op.add_column('companies', sa.Column('registered_address', sa.JSON(), nullable=True))
    op.add_column(
        'companies',
        sa.Column('business_same_as_registered', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    )
    op.add_column('companies', sa.Column('business_address', sa.JSON(), nullable=True))
    op.add_column('companies', sa.Column('primary_contact', sa.JSON(), nullable=True))
    op.add_column('companies', sa.Column('company_contact', sa.JSON(), nullable=True))
    op.add_column('companies', sa.Column('financial_summary', sa.JSON(), nullable=True))
    op.add_column('companies', sa.Column('bank_details', sa.JSON(), nullable=True))
    op.add_column('companies', sa.Column('operational_summary', sa.JSON(), nullable=True))

    # 3. Create normalized relational child tables
    op.create_table(
        'company_directors',
        sa.Column('id', sa.Uuid(as_uuid=True), nullable=False),
        sa.Column('company_id', sa.Uuid(as_uuid=True), nullable=False),
        sa.Column('full_name', sa.String(length=255), nullable=False),
        sa.Column('designation', sa.String(length=120), nullable=True),
        sa.Column('role_type', sa.String(length=80), server_default='Director', nullable=False),
        sa.Column('din', sa.String(length=30), nullable=True),
        sa.Column('pan', sa.String(length=20), nullable=True),
        sa.Column('contact_number', sa.String(length=30), nullable=True),
        sa.Column('email', sa.String(length=255), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_company_directors_company_id', 'company_directors', ['company_id'])

    op.create_table(
        'company_registrations',
        sa.Column('id', sa.Uuid(as_uuid=True), nullable=False),
        sa.Column('company_id', sa.Uuid(as_uuid=True), nullable=False),
        sa.Column('registration_type', sa.String(length=100), nullable=False),
        sa.Column('registration_number', sa.String(length=120), nullable=True),
        sa.Column('issuing_authority', sa.String(length=255), nullable=True),
        sa.Column('issue_date', sa.Date(), nullable=True),
        sa.Column('expiry_date', sa.Date(), nullable=True),
        sa.Column('status', sa.String(length=50), server_default='ACTIVE', nullable=False),
        sa.Column('document_id', sa.Uuid(as_uuid=True), nullable=True),
        sa.Column('is_verified', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_company_registrations_company_id', 'company_registrations', ['company_id'])

    op.create_table(
        'company_financial_years',
        sa.Column('id', sa.Uuid(as_uuid=True), nullable=False),
        sa.Column('company_id', sa.Uuid(as_uuid=True), nullable=False),
        sa.Column('fiscal_year', sa.String(length=30), nullable=False),
        sa.Column('turnover_inr', sa.Float(), server_default='0', nullable=False),
        sa.Column('currency', sa.String(length=10), server_default='INR', nullable=False),
        sa.Column('audit_status', sa.String(length=30), server_default='AUDITED', nullable=False),
        sa.Column('document_id', sa.Uuid(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_company_financial_years_company_id', 'company_financial_years', ['company_id'])

    op.create_table(
        'company_products_services',
        sa.Column('id', sa.Uuid(as_uuid=True), nullable=False),
        sa.Column('company_id', sa.Uuid(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('category', sa.String(length=120), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('industry', sa.String(length=120), nullable=True),
        sa.Column('offering_type', sa.String(length=50), server_default='SERVICE_PROVIDER', nullable=False),
        sa.Column('production_capacity', sa.String(length=255), nullable=True),
        sa.Column('service_capacity', sa.String(length=255), nullable=True),
        sa.Column('technical_specifications', sa.Text(), nullable=True),
        sa.Column('geographic_coverage', sa.String(length=255), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_company_products_services_company_id', 'company_products_services', ['company_id'])

    op.create_table(
        'company_facilities',
        sa.Column('id', sa.Uuid(as_uuid=True), nullable=False),
        sa.Column('company_id', sa.Uuid(as_uuid=True), nullable=False),
        sa.Column('facility_type', sa.String(length=100), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('location', sa.String(length=255), nullable=True),
        sa.Column('capacity_or_specs', sa.Text(), nullable=True),
        sa.Column('details', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_company_facilities_company_id', 'company_facilities', ['company_id'])

    op.create_table(
        'company_certifications',
        sa.Column('id', sa.Uuid(as_uuid=True), nullable=False),
        sa.Column('company_id', sa.Uuid(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('certificate_number', sa.String(length=120), nullable=True),
        sa.Column('issuing_authority', sa.String(length=255), nullable=True),
        sa.Column('issue_date', sa.Date(), nullable=True),
        sa.Column('valid_until', sa.Date(), nullable=True),
        sa.Column('status', sa.String(length=50), server_default='ACTIVE', nullable=False),
        sa.Column('document_id', sa.Uuid(as_uuid=True), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_company_certifications_company_id', 'company_certifications', ['company_id'])

    op.create_table(
        'company_projects',
        sa.Column('id', sa.Uuid(as_uuid=True), nullable=False),
        sa.Column('company_id', sa.Uuid(as_uuid=True), nullable=False),
        sa.Column('project_title', sa.String(length=255), nullable=False),
        sa.Column('client_name', sa.String(length=255), nullable=False),
        sa.Column('client_type', sa.String(length=80), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('location', sa.String(length=255), nullable=True),
        sa.Column('contract_value_inr', sa.Float(), server_default='0', nullable=False),
        sa.Column('start_date', sa.Date(), nullable=True),
        sa.Column('completion_date', sa.Date(), nullable=True),
        sa.Column('project_status', sa.String(length=40), server_default='COMPLETED', nullable=False),
        sa.Column('industry', sa.String(length=120), nullable=True),
        sa.Column('work_performed', sa.Text(), nullable=True),
        sa.Column('work_order_number', sa.String(length=120), nullable=True),
        sa.Column('completion_certificate_doc_id', sa.Uuid(as_uuid=True), nullable=True),
        sa.Column('supporting_doc_id', sa.Uuid(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['completion_certificate_doc_id'], ['documents.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['supporting_doc_id'], ['documents.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_company_projects_company_id', 'company_projects', ['company_id'])

    op.create_table(
        'company_licenses',
        sa.Column('id', sa.Uuid(as_uuid=True), nullable=False),
        sa.Column('company_id', sa.Uuid(as_uuid=True), nullable=False),
        sa.Column('license_type', sa.String(length=120), nullable=False),
        sa.Column('license_name', sa.String(length=255), nullable=False),
        sa.Column('license_number', sa.String(length=120), nullable=True),
        sa.Column('issuing_authority', sa.String(length=255), nullable=True),
        sa.Column('issue_date', sa.Date(), nullable=True),
        sa.Column('expiry_date', sa.Date(), nullable=True),
        sa.Column('status', sa.String(length=50), server_default='ACTIVE', nullable=False),
        sa.Column('document_id', sa.Uuid(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_company_licenses_company_id', 'company_licenses', ['company_id'])


def downgrade() -> None:
    op.drop_index('ix_company_licenses_company_id', table_name='company_licenses')
    op.drop_table('company_licenses')
    op.drop_index('ix_company_projects_company_id', table_name='company_projects')
    op.drop_table('company_projects')
    op.drop_index('ix_company_certifications_company_id', table_name='company_certifications')
    op.drop_table('company_certifications')
    op.drop_index('ix_company_facilities_company_id', table_name='company_facilities')
    op.drop_table('company_facilities')
    op.drop_index('ix_company_products_services_company_id', table_name='company_products_services')
    op.drop_table('company_products_services')
    op.drop_index('ix_company_financial_years_company_id', table_name='company_financial_years')
    op.drop_table('company_financial_years')
    op.drop_index('ix_company_registrations_company_id', table_name='company_registrations')
    op.drop_table('company_registrations')
    op.drop_index('ix_company_directors_company_id', table_name='company_directors')
    op.drop_table('company_directors')

    for col in [
        'operational_summary', 'bank_details', 'financial_summary', 'company_contact',
        'primary_contact', 'business_address', 'business_same_as_registered',
        'registered_address', 'business_overview', 'employee_count', 'year_of_establishment',
        'website', 'primary_business_activity', 'secondary_industry', 'ownership_type',
        'entity_type', 'tan_number', 'gstin_number', 'pan_number', 'udyam_number',
        'cin_number', 'trade_name',
    ]:
        op.drop_column('companies', col)

    op.alter_column('companies', 'incorporation_date', existing_type=sa.Date(), nullable=False)
    op.alter_column('companies', 'sector', existing_type=sa.String(length=100), nullable=False)
    op.alter_column('companies', 'registration_number', existing_type=sa.String(length=100), nullable=False)
