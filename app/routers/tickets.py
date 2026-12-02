from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select

from app.models.records import AuditEvent, Ticket, TicketComment, User
from app.repositories import scoped as repo
from app.schemas.contracts import (
    Assignment,
    CommentCreate,
    CommentView,
    Description,
    Priority,
    TicketActivity,
    TicketCreate,
    TicketState,
    TicketStatus,
    TicketView,
)
from app.security.access import administrator, current_user, db_session, deny
from app.services.audit import record, utc_view

router = APIRouter(prefix="/tickets", tags=["tickets"])
Limit = Annotated[int, Query(ge=1, le=50)]
Offset = Annotated[int, Query(ge=0, le=1000)]


def save(db, request, ticket, kind):
    record(db, request, kind, resource_id=ticket.id)
    db.commit()
    return ticket


def ensure_open(ticket):
    if ticket.status == "closed":
        raise HTTPException(409, "Ticket is closed")


@router.post("", status_code=201, response_model=TicketView)
def create(data: TicketCreate, request: Request, actor=Depends(current_user), db=Depends(db_session)):
    ticket = Ticket(tenant_id=actor.tenant_id, owner_id=actor.id, **data.model_dump())
    db.add(ticket)
    db.flush()
    return save(db, request, ticket, "ticket_created")


@router.get("", response_model=list[TicketView])
def listing(limit: Limit = 20, offset: Offset = 0, status: TicketStatus | None = None,
            priority: Priority | None = None, actor=Depends(current_user), db=Depends(db_session)):
    query = repo.tickets(actor)
    if status:
        query = query.where(Ticket.status == status)
    if priority:
        query = query.where(Ticket.priority == priority)
    return repo.page(db, query, Ticket, limit, offset)


@router.get("/{ticket_id}", response_model=TicketView)
def get(ticket_id: UUID, request: Request, actor=Depends(current_user), db=Depends(db_session)):
    return repo.ticket(db, request, actor, ticket_id)


@router.patch("/{ticket_id}/description", response_model=TicketView)
def description(ticket_id: UUID, data: Description, request: Request, actor=Depends(current_user),
                db=Depends(db_session)):
    ticket = repo.ticket(db, request, actor, ticket_id)
    if actor.id != ticket.owner_id and actor.role != "tenant_admin":
        deny(request, 403, "ticket_edit_denied")
    ensure_open(ticket)
    ticket.description = data.description
    return save(db, request, ticket, "ticket_description_updated")


@router.patch("/{ticket_id}/status", response_model=TicketView)
def status(ticket_id: UUID, data: TicketState, request: Request, actor=Depends(current_user),
           db=Depends(db_session)):
    ticket = repo.ticket(db, request, actor, ticket_id)
    is_assignee = actor.role == "support_analyst" and actor.id == ticket.assignee_id
    if actor.role != "tenant_admin" and not is_assignee:
        deny(request, 403, "ticket_transition_denied")
    ensure_open(ticket)
    ticket.status = data.status
    return save(db, request, ticket, "ticket_status_updated")


@router.put("/{ticket_id}/assignment", response_model=TicketView)
def assign(ticket_id: UUID, data: Assignment, request: Request, actor=Depends(administrator),
           db=Depends(db_session)):
    ticket = repo.ticket(db, request, actor, ticket_id)
    ensure_open(ticket)
    analyst = db.scalar(repo.scoped(User, actor).where(
        User.id == str(data.assignee_id), User.role == "support_analyst", User.active.is_(True),
    ))
    if analyst is None:
        deny(request, 404, "assignment_target_denied")
    ticket.assignee_id = analyst.id
    return save(db, request, ticket, "ticket_assigned")


@router.post("/{ticket_id}/comments", status_code=201, response_model=CommentView)
def comment(ticket_id: UUID, data: CommentCreate, request: Request, actor=Depends(current_user),
            db=Depends(db_session)):
    ticket = repo.ticket(db, request, actor, ticket_id)
    ensure_open(ticket)
    entry = TicketComment(tenant_id=actor.tenant_id, ticket_id=ticket.id, author_id=actor.id, body=data.body)
    db.add(entry)
    save(db, request, ticket, "ticket_comment_added")
    return entry


@router.get("/{ticket_id}/comments", response_model=list[CommentView])
def comments(ticket_id: UUID, request: Request, limit: Limit = 20, offset: Offset = 0,
             actor=Depends(current_user), db=Depends(db_session)):
    ticket = repo.ticket(db, request, actor, ticket_id)
    query = select(TicketComment).where(
        TicketComment.tenant_id == actor.tenant_id, TicketComment.ticket_id == ticket.id,
    )
    return repo.page(db, query, TicketComment, limit, offset)


@router.get("/{ticket_id}/activity", response_model=list[TicketActivity])
def activity(ticket_id: UUID, request: Request, limit: Limit = 20, offset: Offset = 0,
             actor=Depends(current_user), db=Depends(db_session)):
    ticket = repo.ticket(db, request, actor, ticket_id)
    rows = db.scalars(repo.scoped(AuditEvent, actor).where(
        AuditEvent.resource_id == ticket.id, AuditEvent.type.startswith("ticket_", autoescape=True),
    ).order_by(AuditEvent.timestamp.desc(), AuditEvent.id).offset(offset).limit(limit))
    return [utc_view(row) for row in rows]


@router.delete("/{ticket_id}", status_code=204)
def remove(ticket_id: UUID, request: Request, actor=Depends(administrator), db=Depends(db_session)):
    ticket = repo.ticket(db, request, actor, ticket_id)
    if ticket.status != "closed":
        raise HTTPException(409, "Close the ticket before deletion")
    db.delete(ticket)
    record(db, request, "ticket_deleted", resource_id=ticket.id)
    db.commit()
    return Response(status_code=204)
