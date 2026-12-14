from typing import Literal, Optional
from pydantic import BaseModel, Field


class RequirementItem(BaseModel):
    id: str
    category: Literal[
        "Deliverable", "Feature", "Timeline", "Budget", "Content & Assets",
        "Design & UX", "Technical & Hosting", "Definition of Done", "Responsibility"
    ]
    summary: str
    status: Literal["Confirmed", "Unclear", "Missing"]
    quote: Optional[str] = None
    quote_verified: bool = False
    reason: str


class BriefSection(BaseModel):
    project_title: str = "Untitled Project"
    project_type: Literal["Website", "Web App", "Mobile App", "E-Commerce", "UI/UX Design", "Other"]
    overview: str = ""
    confirmed_scope: list[str] = Field(default_factory=list)
    timeline: str = "To be confirmed"
    budget: str = "To be confirmed"
    content_responsibility: str = "To be confirmed"
    definition_of_done: str = "To be confirmed"
    responsive_requirements: str = "To be confirmed"
    design_preferences: str = "To be confirmed"


class DeliverableItem(BaseModel):
    id: str
    task: str
    completed: bool = False


class ClientQuestion(BaseModel):
    id: str
    priority: int
    related_item_id: str
    question: str


class ConflictAlert(BaseModel):
    id: str
    title: str
    first_quote: str
    second_quote: str
    explanation: str
    related_item_ids: list[str] = Field(default_factory=list)


class AnalysisResponse(BaseModel):
    original_text: str
    items: list[RequirementItem]
    draft_brief: BriefSection
    deliverables: list[DeliverableItem]
    questions: list[ClientQuestion]
    conflicts: list[ConflictAlert] = Field(default_factory=list)


class ReplyUpdateProposal(BaseModel):
    field_or_item_name: str
    previous_value: str
    proposed_value: str
    reply_quote: str
    new_deliverables: list[str] = Field(default_factory=list)
    still_unresolved: list[str] = Field(default_factory=list)
    related_item_id: str = ""
    target_field: str = ""
    requirement_category: Literal[
        "Deliverable", "Feature", "Timeline", "Budget", "Content & Assets",
        "Design & UX", "Technical & Hosting", "Definition of Done", "Responsibility"
    ] = "Feature"
    quote_verified: bool = False


class ReplyUpdateResponse(BaseModel):
    proposals: list[ReplyUpdateProposal] = Field(default_factory=list)
    new_deliverables: list[str] = Field(default_factory=list)
    still_unresolved: list[str] = Field(default_factory=list)
