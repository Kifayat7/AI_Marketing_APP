"""AI post generation: local Ollama model when available, built-in templates otherwise (clearly labelled)."""
import re
from integrations import ollama_service

CONTENT_TYPES = ["Social media caption", "Promotional post", "Product description", "Educational content", "Informational post",
                 "Brand awareness post", "Sales content", "Seasonal campaign", "Promotional offer", "Hashtags only", "Call-to-action ideas"]
LANGUAGES = ["English", "Urdu", "Roman Urdu", "Arabic", "Hindi"]
OBJECTIVES = ["Increase followers", "Generate leads", "Increase sales", "Build brand awareness", "Boost engagement"]
TONES = ["Professional", "Friendly", "Funny", "Inspirational", "Luxury", "Urgent / Sales", "Casual"]
PLATFORM_RULES = {
    "Facebook": "Conversational, 1-3 short paragraphs, a question or clear call to action, 2-4 hashtags.",
    "Instagram": "Hook in the first line, emojis, line breaks, max 2200 characters, 8-15 relevant hashtags.",
    "LinkedIn": "Professional, insight-led, short paragraphs, no slang, 3-5 hashtags, end with a thought-provoking question.",
}
SECTIONS = ["HEADLINE", "CAPTION", "HASHTAGS", "CTA", "STRATEGY"]


def build_prompt(client, platform, content_type, tone, language, topic, keywords, objective, audience, industry):
    g = lambda f: (getattr(client, f, "") or "") if client is not None else ""
    return f"""You are a senior social media marketer. Write a {content_type} for {platform}.
Brand: {g('business_name')} ({industry or g('category')}). About: {g('description')}
Brand audience: {audience or g('target_audience')}. Brand goals: {g('objectives')}
Campaign objective: {objective}. Topic: {topic}. Keywords to include: {keywords or 'none'}.
Tone: {tone}. Language: {language}. Platform rules: {PLATFORM_RULES.get(platform, '')}
Answer ONLY in this exact format, each label at the start of its own line:
HEADLINE: (one short headline)
CAPTION: (the full ready-to-post text, no hashtags)
HASHTAGS: (hashtags separated by spaces)
CTA: (one call to action)
STRATEGY: (best day/time to post and one tip, 2 sentences)"""


def parse(text):
    parts = re.split(r"(?im)^\s*\**(HEADLINE|CAPTION|HASHTAGS|CTA|STRATEGY)\**\s*:\s*", text)
    out = {k.lower(): "" for k in SECTIONS}
    if len(parts) > 1:
        for i in range(1, len(parts) - 1, 2):
            out[parts[i].lower()] = parts[i + 1].strip()
    if not out["caption"]:
        out["caption"] = text.strip()
    return out


def _template(client, platform, topic, tone, keywords, objective):
    name = (getattr(client, "business_name", "") or "our brand") if client is not None else "our brand"
    tag = "".join(w.capitalize() for w in re.findall(r"\w+", topic)[:3]) or "Brand"
    kw = " ".join("#" + re.sub(r"\W", "", k) for k in (keywords or "").split(",") if k.strip())
    return {"headline": f"{topic.strip().capitalize()} with {name}",
            "caption": f"✨ {topic.strip().capitalize()}! At {name} we make it simple, reliable and made for you. "
                       f"Tell us what you think in the comments 👇",
            "hashtags": f"#{tag} #{re.sub(r'[^A-Za-z]', '', name)} {kw} #Marketing".strip(),
            "cta": "Message us today to get started!",
            "strategy": f"Post on {platform} on a weekday evening (7-9 PM) and reply to every comment within an hour. "
                        f"Goal: {objective.lower()}."}


def generate(client, platform, content_type, tone, language, topic, keywords="", objective="Boost engagement",
             audience="", industry=""):
    """Returns dict(headline, caption, hashtags, cta, strategy, mode, note)."""
    prompt = build_prompt(client, platform, content_type, tone, language, topic, keywords, objective, audience, industry)
    running, _models = ollama_service.status()
    if running:
        ok, res = ollama_service.generate(prompt)
        if ok and res:
            out = parse(res)
            out.update(mode="ollama", note="")
            return out
        note = f"Ollama error: {res}"
    else:
        note = "Ollama is not running, so a simple built-in template was used. Install Ollama for real AI writing."
    out = _template(client, platform, topic, tone, keywords, objective)
    out.update(mode="template", note=note)
    return out
