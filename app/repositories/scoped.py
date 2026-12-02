from sqlalchemy import or_, select

from app.models.records import Incident, Ticket, User
from app.security.access import deny


def scoped(model, actor):
    # Every resource lookup applies the tenant boundary before querying the database.
    return select(model).where(model.tenant_id == actor.tenant_id)


def tickets(actor):
    query = scoped(Ticket, actor)
    if actor.role == "support_analyst":
        return query.where(or_(Ticket.owner_id == actor.id, Ticket.assignee_id == actor.id))
    if actor.role == "tenant_admin":
        return query
    return query.where(Ticket.owner_id == actor.id)


def find(db, request, query, model, record_id):
    result = db.scalar(query.where(model.id == str(record_id)))
    if result is None:
        # One response for absent and inaccessible IDs prevents an existence oracle.
        deny(request, 404, "object_access_denied")
    return result


def ticket(db, request, actor, record_id):
    return find(db, request, tickets(actor), Ticket, record_id)


def incident(db, request, actor, record_id):
    return find(db, request, scoped(Incident, actor), Incident, record_id)


def user(db, request, actor, record_id):
    return find(db, request, scoped(User, actor), User, record_id)


def page(db, query, model, limit, offset):
    return db.scalars(query.order_by(model.id).offset(offset).limit(limit)).all()
