"""tenant-scoped tables

Revision ID: 0002
Revises: 0001
Create Date: 2026-07-15
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from App.Core.enums import PG_ENUMS

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def _enum(name):
    return postgresql.ENUM(
        *[m.value for m in PG_ENUMS[name]], name=name, create_type=False
    )


def _pk():
    return sa.Column(
        "id",
        postgresql.UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )


def _company(nullable=False):
    return sa.Column(
        "company_id",
        postgresql.UUID(as_uuid=True),
        sa.ForeignKey("companies.id", ondelete="RESTRICT"),
        nullable=nullable,
    )


def _timestamps():
    return (
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )


# Every RLS-governed table (used for index creation and by migration 0003).
TENANT_TABLES = [
    "employees",
    "employee_monitor_attributes",
    "employment_history_events",
    "policy_rules",
    "salary_advance_requests",
    "recommendations",
    "recommendation_features",
    "repayment_records",
    "financial_obligations",
    "consent_records",
    "audit_logs",
    "access_audit",
    "users",  # tenant-scoped but company_id is nullable (super_admin)
]


def upgrade() -> None:
    op.create_table(
        "employees",
        _pk(),
        _company(),
        sa.Column("employee_external_id", sa.String(120), nullable=False),
        sa.Column("date_of_joining", sa.Date, nullable=False),
        sa.Column("employment_type", _enum("employment_type"), nullable=False),
        sa.Column("job_role", sa.String(120)),
        sa.Column("department", sa.String(120)),
        sa.Column("work_location", sa.String(120)),
        sa.Column("contract_end_date", sa.Date),
        sa.Column("probation_status", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("notice_flag", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("resignation_date", sa.Date),
        sa.Column("gross_salary", sa.Numeric(14, 2)),
        sa.Column("net_salary", sa.Numeric(14, 2)),
        sa.Column("fixed_variable_split", postgresql.JSONB),
        sa.Column("current_status", sa.String(60)),
        *_timestamps(),
    )

    op.create_table(
        "users",
        _pk(),
        _company(nullable=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("password_hash", sa.String(512), nullable=False),
        sa.Column("role", _enum("user_role"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("employees.id", ondelete="SET NULL")),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("must_reset_password", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("mfa_enabled", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("mfa_secret", sa.String(256)),
        sa.Column("password_changed_at", sa.DateTime(timezone=True)),
        sa.Column("last_login_at", sa.DateTime(timezone=True)),
        *_timestamps(),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.CheckConstraint(
            "role = 'super_admin' OR company_id IS NOT NULL",
            name="non_super_admin_has_company",
        ),
    )

    op.create_table(
        "employee_monitor_attributes",
        _pk(),
        _company(),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("employees.id", ondelete="CASCADE"), nullable=False),
        sa.Column("age_band", sa.String(40)),
        sa.Column("gender", sa.String(40)),
        sa.Column("marital_status", sa.String(40)),
        sa.Column("dependents_count", sa.Integer),
        sa.Column("education_level", sa.String(80)),
        sa.Column("source", _enum("data_source")),
        *_timestamps(),
        sa.UniqueConstraint("employee_id", name="uq_employee_monitor_attributes_employee_id"),
    )

    op.create_table(
        "employment_history_events",
        _pk(),
        _company(),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("employees.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", _enum("employment_event_type"), nullable=False),
        sa.Column("event_date", sa.Date, nullable=False),
        sa.Column("details_json", postgresql.JSONB),
        sa.Column("source", _enum("data_source")),
        *_timestamps(),
    )

    op.create_table(
        "policy_rules",
        _pk(),
        _company(),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("max_advance_amount", sa.Numeric(14, 2)),
        sa.Column("max_advance_pct_of_salary", sa.Numeric(5, 4)),
        sa.Column("min_tenure_months", sa.Integer),
        sa.Column("max_repayment_period_months", sa.Integer),
        sa.Column("max_deduction_pct_of_disposable_income", sa.Numeric(5, 4)),
        sa.Column("max_concurrent_advances", sa.Integer),
        sa.Column("department_restrictions_json", postgresql.JSONB),
        sa.Column("role_restrictions_json", postgresql.JSONB),
        sa.Column("approval_hierarchy_json", postgresql.JSONB),
        sa.Column("manual_override_json", postgresql.JSONB),
        sa.Column("risk_classification_thresholds_json", postgresql.JSONB),
        sa.Column("approval_config_json", postgresql.JSONB),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_to", sa.DateTime(timezone=True)),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True)),
        *_timestamps(),
        sa.UniqueConstraint("company_id", "version", name="uq_policy_rules_company_version"),
    )

    op.create_table(
        "salary_advance_requests",
        _pk(),
        _company(),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("employees.id", ondelete="CASCADE"), nullable=False),
        sa.Column("requested_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("requested_period_months", sa.Integer, nullable=False),
        sa.Column("purpose", sa.String(255)),
        sa.Column("urgency", sa.String(40)),
        sa.Column("preferred_schedule_json", postgresql.JSONB),
        sa.Column("status", _enum("request_status"), nullable=False),
        *_timestamps(),
    )

    op.create_table(
        "recommendations",
        _pk(),
        _company(),
        sa.Column("request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("salary_advance_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_version_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("model_versions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("policy_rules_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("policy_rules.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("probability_of_repayment", sa.Numeric(5, 4)),
        sa.Column("risk_score", sa.Numeric(6, 4)),
        sa.Column("risk_classification", _enum("risk_classification")),
        sa.Column("confidence_level", sa.Numeric(5, 4)),
        sa.Column("requested_period_months", sa.Integer),
        sa.Column("horizon_capped_period_months", sa.Integer),
        sa.Column("affordability_cap_amount", sa.Numeric(14, 2)),
        sa.Column("recommended_amount", sa.Numeric(14, 2)),
        sa.Column("recommended_period_months", sa.Integer),
        sa.Column("recommended_schedule_json", postgresql.JSONB),
        sa.Column("approval_recommendation", _enum("approval_recommendation")),
        sa.Column("eligibility_result", _enum("eligibility_result")),
        sa.Column("not_eligible_reasons_json", postgresql.JSONB),
        sa.Column("explanation_json", postgresql.JSONB),
        sa.Column("status", _enum("request_status"), nullable=False),
        sa.Column("human_decision", _enum("human_decision")),
        sa.Column("human_decision_by", postgresql.UUID(as_uuid=True)),
        sa.Column("human_decision_at", sa.DateTime(timezone=True)),
        sa.Column("override_flag", sa.Boolean),
        sa.Column("decision_reason", sa.Text),
        sa.Column("final_amount", sa.Numeric(14, 2)),
        sa.Column("final_period_months", sa.Integer),
        *_timestamps(),
        sa.UniqueConstraint("request_id", name="uq_recommendations_request_id"),
    )

    op.create_table(
        "recommendation_features",
        _pk(),
        _company(),
        sa.Column("recommendation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("salary_advance_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("feature_vector", postgresql.JSONB, nullable=False),
        sa.Column("derived_features", postgresql.JSONB),
        sa.Column("policy_inputs", postgresql.JSONB),
        sa.Column("provenance", postgresql.JSONB),
        sa.Column("feature_lib_version", sa.String(60)),
        sa.Column("monitor_excluded_asserted", sa.Boolean),
        *_timestamps(),
        sa.UniqueConstraint("recommendation_id", name="uq_recommendation_features_recommendation_id"),
    )

    op.create_table(
        "repayment_records",
        _pk(),
        _company(),
        sa.Column("recommendation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("installment_number", sa.Integer, nullable=False),
        sa.Column("due_date", sa.Date, nullable=False),
        sa.Column("amount_due", sa.Numeric(14, 2), nullable=False),
        sa.Column("amount_paid", sa.Numeric(14, 2)),
        sa.Column("paid_at", sa.DateTime(timezone=True)),
        sa.Column("status", _enum("repayment_status"), nullable=False),
        *_timestamps(),
    )

    op.create_table(
        "financial_obligations",
        _pk(),
        _company(),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("employees.id", ondelete="CASCADE"), nullable=False),
        sa.Column("obligation_type", _enum("obligation_type"), nullable=False),
        sa.Column("source_recommendation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("recommendations.id", ondelete="SET NULL")),
        sa.Column("outstanding_balance", sa.Numeric(14, 2)),
        sa.Column("monthly_deduction", sa.Numeric(14, 2)),
        sa.Column("status", _enum("obligation_status"), nullable=False),
        *_timestamps(),
    )

    op.create_table(
        "consent_records",
        _pk(),
        _company(),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("employees.id", ondelete="CASCADE"), nullable=False),
        sa.Column("consent_type", _enum("consent_type"), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("legal_basis_note", sa.Text),
        sa.Column("source", _enum("data_source")),
        *_timestamps(),
    )

    op.create_table(
        "audit_logs",
        _pk(),
        _company(),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True)),
        sa.Column("action_type", _enum("audit_action"), nullable=False),
        sa.Column("entity_type", sa.String(80), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True)),
        sa.Column("before_state_json", postgresql.JSONB),
        sa.Column("after_state_json", postgresql.JSONB),
        sa.Column("model_version_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("model_versions.id", ondelete="SET NULL")),
        sa.Column("request_context", postgresql.JSONB),
        *_timestamps(),
    )

    op.create_table(
        "access_audit",
        _pk(),
        _company(),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True)),
        sa.Column("accessed_entity_type", sa.String(80), nullable=False),
        sa.Column("accessed_entity_id", postgresql.UUID(as_uuid=True)),
        sa.Column("sensitive_categories", postgresql.ARRAY(sa.String)),
        sa.Column("access_context", sa.String(80)),
        *_timestamps(),
    )

    # company_id indexes on every tenant table (RLS predicate + tenant queries).
    for table in TENANT_TABLES:
        op.create_index("ix_%s_company_id" % table, table, ["company_id"])

    # Foreign-key / hot-path indexes.
    op.create_index("ix_employees_employee_external_id", "employees", ["employee_external_id"])
    op.create_index("ix_employment_history_events_employee_id", "employment_history_events", ["employee_id"])
    op.create_index("ix_salary_advance_requests_employee_id", "salary_advance_requests", ["employee_id"])
    op.create_index("ix_financial_obligations_employee_id", "financial_obligations", ["employee_id"])
    op.create_index("ix_consent_records_employee_id", "consent_records", ["employee_id"])
    op.create_index("ix_repayment_records_recommendation_id", "repayment_records", ["recommendation_id"])

    # Partial index for the HR/Finance review queue (status = ready_for_review).
    op.create_index(
        "ix_salary_advance_requests_review_queue",
        "salary_advance_requests",
        ["company_id", "created_at"],
        postgresql_where=sa.text("status = 'ready_for_review'"),
    )


def downgrade() -> None:
    for table in [
        "access_audit",
        "audit_logs",
        "consent_records",
        "financial_obligations",
        "repayment_records",
        "recommendation_features",
        "recommendations",
        "salary_advance_requests",
        "policy_rules",
        "employment_history_events",
        "employee_monitor_attributes",
        "users",
        "employees",
    ]:
        op.drop_table(table)
