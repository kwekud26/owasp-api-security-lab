from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints, field_validator

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
Details = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Password = Annotated[str, StringConstraints(min_length=1, max_length=128)]
Email = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=254,
                                         pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")]
Roles = Literal["employee", "support_analyst", "security_analyst", "tenant_admin"]
AssignableRole = Literal["employee", "support_analyst", "security_analyst"]
Priority = Literal["low", "normal", "high"]
TicketStatus = Literal["open", "in_progress", "closed"]
Severity = Literal["low", "medium", "high", "critical"]
IncidentStatus = Literal["open", "investigating", "closed"]


def serialize_utc(value):
    # SQLite drops timezone metadata on reads. The application stores UTC.
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


UtcTimestamp = Annotated[datetime, AfterValidator(serialize_utc)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Credentials(Input):
    email: Email
    password: Password


class Login(Credentials):
    organization: Annotated[str, StringConstraints(min_length=3, max_length=48,
                                                    pattern=r"^[a-z0-9-]+$")]


class Refresh(Input):
    refresh_token: Annotated[str, StringConstraints(min_length=43, max_length=43,
                                                    pattern=r"^[A-Za-z0-9_-]+$")]


class Tokens(Output):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class CreateUser(Credentials):
    role: AssignableRole = "employee"

    @field_validator("password")
    @classmethod
    def validate_password(cls, value):
        if len(value) < 15 or len(set(value)) < 6:
            raise ValueError("Use at least 15 characters with at least six distinct characters")
        return value


class UserRole(Input):
    role: AssignableRole


class UserView(Output):
    id: UUID
    email: str
    role: Roles
    active: bool


class TicketCreate(Input):
    title: Title
    description: Details
    priority: Priority = "normal"


class Description(Input):
    description: Details


class TicketState(Input):
    status: TicketStatus


class Assignment(Input):
    assignee_id: UUID


class TicketView(Output):
    id: UUID
    owner_id: UUID
    assignee_id: UUID | None
    title: str
    description: str
    priority: Priority
    status: TicketStatus


class CommentCreate(Input):
    body: Details


class CommentView(Output):
    id: UUID
    author_id: UUID
    body: str
    created_at: UtcTimestamp


class CreateIncident(Input):
    title: Title
    description: Details
    severity: Severity


class IncidentUpdate(Input):
    severity: Severity
    status: IncidentStatus
    remediation: Details | None

    @field_validator("remediation")
    @classmethod
    def validate_remediation(cls, value, info):
        if info.data.get("status") == "closed" and not value:
            raise ValueError("Closed incidents require remediation")
        return value


class IncidentView(Output):
    id: UUID
    owner_id: UUID
    title: str
    description: str
    severity: Severity
    status: IncidentStatus
    remediation: str | None


class AuditView(Output):
    id: UUID
    timestamp: datetime
    type: str
    user_id: UUID | None
    tenant_id: UUID | None
    resource_id: UUID | None
    request_id: UUID
    outcome: str


class TicketActivity(Output):
    id: UUID
    timestamp: datetime
    type: str
    user_id: UUID | None
    request_id: UUID
    outcome: str
