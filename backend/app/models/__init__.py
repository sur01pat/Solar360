from app.models.base import Base, TenantScopedModel
from app.models.customer import Customer
from app.models.equipment_asset import EquipmentAsset
from app.models.design import DesignRecord, DesignAttachment, DesignBomItem
from app.models.lead import Lead, LeadActivity, LeadReferenceCounter
from app.models.inventory import (
    Material,
    ProjectStockAllocation,
    ProjectStockAllocationSerial,
    MaterialSerial,
    StockBalance,
    StockMovement,
    Warehouse,
)
from app.models.proposal import Proposal, ProposalLineItem
from app.models.project import Milestone, Project, ProjectTask
from app.models.site import Site
from app.models.survey import Survey, SurveyActivity, SurveyPhoto
from app.models.tenant import Tenant
from app.models.pending_registration import PendingRegistration
from app.models.user import User

__all__ = [
    "DesignBomItem",
    "DesignAttachment",
    "DesignRecord",
    "Base",
    "Customer",
    "EquipmentAsset",
    "Lead",
    "LeadActivity",
    "LeadReferenceCounter",
    "Material",
    "ProjectStockAllocation",
    "ProjectStockAllocationSerial",
    "MaterialSerial",
    "StockBalance",
    "StockMovement",
    "Warehouse",
    "Proposal",
    "ProposalLineItem",
    "ProjectTask",
    "Project",
    "Milestone",
    "Site",
    "Survey",
    "SurveyActivity",
    "SurveyPhoto",
    "Tenant",
    "PendingRegistration",
    "TenantScopedModel",
    "User",
]
