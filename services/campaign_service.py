from sqlalchemy import select, func
from database import session_scope
from models import Campaign, Client, Post
from utils.permissions import require
from services import activity_service
from services.scope import scoped
from services.subscription_service import require_active


def list_campaigns(user, client_id=None):
    with session_scope() as s:
        q = scoped(user, select(Campaign, Client.business_name).join(Client, Client.id == Campaign.client_id), Campaign)
        if client_id:
            q = q.where(Campaign.client_id == client_id)
        out = []
        for c, cname in s.execute(q.order_by(Campaign.created_at.desc())):
            counts = dict(s.execute(select(Post.status, func.count(Post.id)).where(Post.campaign_id == c.id).group_by(Post.status)).all())
            out.append({"id": c.id, "client_id": c.client_id, "client": cname, "name": c.name, "type": c.type, "objective": c.objective,
                        "start": c.start_date, "end": c.end_date, "platforms": c.platforms, "budget": c.budget or 0,
                        "description": c.description, "status": c.status, "posts": sum(counts.values()),
                        "published": counts.get("published", 0), "scheduled": counts.get("scheduled", 0)})
        return out


def save_campaign(user, campaign_id, client_id, data):
    require(user, "campaigns.write"); require_active(user)
    if not (data.get("name") or "").strip():
        return False, "Campaign name is required."
    if data.get("start") and data.get("end") and data["end"] < data["start"]:
        return False, "The end date must be after the start date."
    with session_scope() as s:
        if not s.scalar(scoped(user, select(Client.id).where(Client.id == client_id), Client)):
            return False, "Client not found."
        c = s.scalar(scoped(user, select(Campaign).where(Campaign.id == campaign_id), Campaign)) if campaign_id else Campaign(client_id=client_id)
        if campaign_id and not c:
            return False, "Campaign not found."
        c.name, c.type, c.objective = data["name"].strip(), data.get("type"), (data.get("objective") or "").strip()
        c.start_date, c.end_date, c.platforms = data.get("start"), data.get("end"), ", ".join(data.get("platforms") or [])
        c.budget, c.description, c.status = float(data.get("budget") or 0), (data.get("description") or "").strip(), data.get("status", "active")
        if not campaign_id:
            s.add(c)
    activity_service.log(user, "Saved campaign", data["name"], client_id)
    return True, "Campaign saved."


def delete_campaign(user, campaign_id):
    require(user, "campaigns.write"); require_active(user)
    with session_scope() as s:
        c = s.scalar(scoped(user, select(Campaign).where(Campaign.id == campaign_id), Campaign))
        if not c:
            return False, "Campaign not found."
        s.delete(c)
    return True, "Campaign deleted. Its posts were kept."
