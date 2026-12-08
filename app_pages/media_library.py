import streamlit as st
import config
from services import media_service as med
from utils import ui
from utils.authentication import current_user
from utils.permissions import can
from utils.helpers import fmt_dt

user = current_user()
ui.header("Media Library", "Pictures and videos for each client")
ui.show_flash()
cid, client = ui.client_picker(user)

if can(user, "media.write"):
    with st.expander("⬆️ Upload", expanded=False):
        with st.form("up"):
            files = st.file_uploader(f"JPG, PNG (max {config.MAX_IMAGE_MB} MB) or MP4/MOV (max {config.MAX_VIDEO_MB} MB)",
                                     type=["jpg", "jpeg", "png", "mp4", "mov"], accept_multiple_files=True)
            folder = st.text_input("Folder", "General")
            desc = st.text_input("Description (optional)")
            go = st.form_submit_button("Upload", type="primary")
        if go:
            if not files:
                st.warning("Choose at least one file.")
            for f in files or []:
                ok, msg = med.upload(user, cid, f, folder, desc)
                (st.success if ok else st.error)(f"{f.name}: {msg}")

items = med.list_media(user, cid)
folders = ["All"] + sorted({i["folder"] for i in items})
c1, c2 = st.columns(2)
folder = c1.selectbox("Folder", folders)
search = c2.text_input("Search")
items = med.list_media(user, cid, folder, search)
st.caption(f"{len(items)} file(s)")
for row_start in range(0, len(items), 4):
    cols = st.columns(4)
    for col, it in zip(cols, items[row_start:row_start + 4]):
        with col, st.container(border=True):
            f = med.get_file(user, it["id"])
            if f and it["mime"].startswith("image"):
                st.image(f["data"], use_container_width=True)
            elif f:
                st.video(f["data"])
            st.caption(f"{it['filename']} · {it['folder']} · {it['size_bytes'] // 1024} KB")
            if it["description"]:
                st.caption(it["description"])
            if can(user, "media.write") and st.button("Delete", key=f"del{it['id']}"):
                ok, msg = med.delete(user, it["id"]); ui.flash(msg, "success" if ok else "error"); st.rerun()
