from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request

from app.models.records import Incident
from app.repositories import scoped as repo
from app.routers.tickets import Limit, Offset
from app.schemas.contracts import CreateIncident, IncidentStatus, IncidentUpdate, IncidentView
from app.security.access import db_session, investigator
from app.services.audit import record

router = APIRouter(prefix="/incidents", tags=["incidents"])


@router.post("", status_code=201, response_model=IncidentView)
def create(data: CreateIncident, request: Request, actor=Depends(investigator), db=Depends(db_session)):
    incident = Incident(tenant_id=actor.tenant_id, owner_id=actor.id, **data.model_dump())
    db.add(incident)
    db.flush()
    record(db, request, "incident_created", resource_id=incident.id)
    db.commit()
    return incident


@router.get("", response_model=list[IncidentView])
def listing(limit: Limit = 20, offset: Offset = 0, status: IncidentStatus | None = None,
            actor=Depends(investigator), db=Depends(db_session)):
    query = repo.scoped(Incident, actor)
    if status:
        query = query.where(Incident.status == status)
    return repo.page(db, query, Incident, limit, offset)


@router.get("/{incident_id}", response_model=IncidentView)
def get(incident_id: UUID, request: Request, actor=Depends(investigator), db=Depends(db_session)):
    return repo.incident(db, request, actor, incident_id)


@router.put("/{incident_id}", response_model=IncidentView)
def update(incident_id: UUID, data: IncidentUpdate, request: Request, actor=Depends(investigator),
           db=Depends(db_session)):
    incident = repo.incident(db, request, actor, incident_id)
    if incident.status == "closed":
        raise HTTPException(409, "Incident is closed")
    incident.severity = data.severity
    incident.status = data.status
    incident.remediation = data.remediation
    record(db, request, "incident_updated", resource_id=incident.id)
    db.commit()
    return incident
