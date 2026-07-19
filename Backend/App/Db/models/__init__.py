"""Import all models so they register on Base.metadata."""
from App.Db.models.audit import AccessAudit, AuditLog
from App.Db.models.auth import MfaRecoveryCode, PasswordResetToken, RefreshToken
from App.Db.models.company import Company, ModelVersion
from App.Db.models.employee import (
    Employee,
    EmployeeMonitorAttributes,
    EmploymentHistoryEvent,
)
from App.Db.models.financial import ConsentRecord, FinancialObligation
from App.Db.models.modeling import (
    LabelDefinition,
    ModelEvaluation,
    TrainingDataset,
    TrainingDatasetMember,
)
from App.Db.models.outcomes import (
    AdvanceDelinquency,
    DelinquencyTransition,
    OutcomeAlert,
    OutcomeLabel,
    RepaymentEvent,
)
from App.Db.models.policy import PolicyRules
from App.Db.models.request import (
    Recommendation,
    RecommendationFeatures,
    RepaymentRecord,
    SalaryAdvanceRequest,
)
from App.Db.models.scoring import ModelScore
from App.Db.models.user import User

__all__ = [
    "AccessAudit",
    "AuditLog",
    "MfaRecoveryCode",
    "PasswordResetToken",
    "RefreshToken",
    "Company",
    "ModelVersion",
    "Employee",
    "EmployeeMonitorAttributes",
    "EmploymentHistoryEvent",
    "ConsentRecord",
    "FinancialObligation",
    "RepaymentEvent",
    "AdvanceDelinquency",
    "DelinquencyTransition",
    "OutcomeLabel",
    "OutcomeAlert",
    "LabelDefinition",
    "TrainingDataset",
    "TrainingDatasetMember",
    "ModelEvaluation",
    "PolicyRules",
    "Recommendation",
    "RecommendationFeatures",
    "RepaymentRecord",
    "SalaryAdvanceRequest",
    "ModelScore",
    "User",
]
