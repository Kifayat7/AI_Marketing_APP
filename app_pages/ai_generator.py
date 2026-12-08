import streamlit as st
from services import content_service as ai, publishing_service as pub
from integrations import ollama_service
from utils import ui
from utils.authentication import current_user
from utils.permissions import can
import config

user = current_user()
ui.header("AI Content Generator", "Write posts with your own free AI (Ollama), using each client's brand details")
ui.show_flash()
running, models = ollama_service.status()
if running:
    st.success(f"Ollama is running. Model in use: {config.OLLAMA_MODEL}" + ("" if config.OLLAMA_MODEL.split(':')[0] in " ".join(models) else f" (not installed! run: ollama pull {config.OLLAMA_MODEL})"))
else:
    st.warning("Ollama is not running, so simple built-in templates are used. Install Ollama from ollama.com, run `ollama pull llama3.2`, then refresh.")

cid, client = ui.client_picker(user)
c1, c2, c3 = st.columns(3)
platform = c1.selectbox("Platform", config.PLATFORMS)
ctype = c2.selectbox("Content type", ai.CONTENT_TYPES)
tone = c3.selectbox("Tone of voice", ai.TONES)
d1, d2, d3 = st.columns(3)
objective = d1.selectbox("Marketing objective", ai.OBJECTIVES)
language = d2.selectbox("Language", ai.LANGUAGES)
industry = d3.text_input("Industry", client.category or "", key=f"ind{cid}")
audience = st.text_input("Target audience", client.target_audience or "", key=f"aud{cid}")
topic = st.text_input("Campaign topic / what is this post about?", placeholder="e.g. 20% off for Eid weekend")
keywords = st.text_input("Keywords (comma separated, optional)")


def run():
    with st.spinner("Writing..."):
        res = ai.generate(client, platform, ctype, tone, language, topic, keywords, objective, audience, industry)
    st.session_state["ai"] = {"res": res, "cid": cid, "platform": platform}
    for k in ("ai_headline", "ai_caption", "ai_hashtags", "ai_cta", "ai_strategy"):
        st.session_state.pop(k, None)


b1, b2 = st.columns(2)
if b1.button("✨ Generate", type="primary", use_container_width=True):
    if not topic.strip():
        st.warning("Please enter a topic.")
    else:
        run()
if b2.button("🔄 Regenerate", use_container_width=True, disabled="ai" not in st.session_state):
    if topic.strip():
        run()

cur = st.session_state.get("ai")
if cur:
    r = cur["res"]
    st.caption("🤖 Written by your local Ollama model" if r["mode"] == "ollama" else f"🧩 Template mode. {r['note']}")
    headline = st.text_input("Headline", r["headline"], key="ai_headline")
    caption = st.text_area("Caption (edit freely)", r["caption"], height=160, key="ai_caption")
    hashtags = st.text_input("Hashtags", r["hashtags"], key="ai_hashtags")
    cta = st.text_input("Call to action", r["cta"], key="ai_cta")
    st.text_area("Suggested posting strategy", r["strategy"], height=80, key="ai_strategy")
    add_cta = st.checkbox("Add the call to action to the end of the caption", True)
    final_caption = caption + (f"\n\n{cta}" if add_cta and cta else "")
    st.markdown("**Final post (use the copy icon at the top right of the box):**")
    st.code(pub.full_text(final_caption, hashtags), language=None)
    a, b, c = st.columns(3)
    if can(user, "posts.write") and a.button("💾 Save as draft", use_container_width=True):
        ok, msg, _ = pub.create_posts(user, cur["cid"], [(cur["platform"], None)], {"default": final_caption}, headline, hashtags)
        ui.flash(msg, "success" if ok else "error"); st.rerun()
    if can(user, "posts.write") and b.button("🎨 Open in Content Studio", use_container_width=True):
        st.session_state["studio_prefill"] = {"cid": cur["cid"], "headline": headline, "caption": final_caption, "hashtags": hashtags}
        st.switch_page("app_pages/content_studio.py")
    c.download_button("⬇️ Export (.txt)", f"{headline}\n\n{pub.full_text(final_caption, hashtags)}\n\nStrategy: {st.session_state.get('ai_strategy', '')}",
                      file_name="post.txt", use_container_width=True)
