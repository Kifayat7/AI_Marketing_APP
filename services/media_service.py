"""Per-client media library (images and videos), stored in the database."""
from sqlalchemy import select
import config
from database import session_scope
from models import MediaFile, Client
from utils.permissions import require
from utils.validators import media_kind
from services import activity_service
from services.scope import scoped
from services.subscription_service import require_active


def upload(user, client_id, file, folder="General", description=""):
    require(user, "media.write"); require_active(user)
    data = file.getvalue()
    kind, mime = media_kind(data, file.name)
    if not kind:
        return False, "Only real JPG, PNG, MP4 or MOV files are allowed."
    limit = config.MAX_IMAGE_MB if kind == "image" else config.MAX_VIDEO_MB
    if len(data) > limit * 1024 * 1024:
        return False, f"{kind.title()}s must be under {limit} MB."
    with session_scope() as s:
        if not s.scalar(scoped(user, select(Client.id).where(Client.id == client_id), Client)):
            return False, "Client not found."
        s.add(MediaFile(client_id=client_id, filename=file.name[-120:], path="db", folder=(folder or "General").strip()[:100],
                        description=(description or "").strip(), size_bytes=len(data), mime=mime, data=data))
    activity_service.log(user, "Uploaded media", file.name, client_id)
    return True, "Uploaded."


def list_media(user, client_id, folder=None, search=""):
    with session_scope() as s:
        q = scoped(user, select(MediaFile.id, MediaFile.filename, MediaFile.folder, MediaFile.description, MediaFile.size_bytes,
                                MediaFile.mime, MediaFile.created_at).where(MediaFile.client_id == client_id), MediaFile)
        if folder and folder != "All":
            q = q.where(MediaFile.folder == folder)
        if search.strip():
            q = q.where(MediaFile.filename.ilike(f"%{search.strip()}%") | MediaFile.description.ilike(f"%{search.strip()}%"))
        return [dict(r._mapping) for r in s.execute(q.order_by(MediaFile.created_at.desc()))]


def get_file(user, media_id):
    with session_scope() as s:
        m = s.scalar(scoped(user, select(MediaFile).where(MediaFile.id == media_id), MediaFile))
        return {"name": m.filename, "mime": m.mime, "data": m.data} if m else None


def delete(user, media_id):
    require(user, "media.write"); require_active(user)
    with session_scope() as s:
        m = s.scalar(scoped(user, select(MediaFile).where(MediaFile.id == media_id), MediaFile))
        if not m:
            return False, "File not found."
        s.delete(m)
    return True, "Deleted."
