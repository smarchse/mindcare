"""AI support assistant: Claude API integration, crisis detection, offline fallback.

If ANTHROPIC_API_KEY is not set (or the API is unreachable) the chatbot
falls back to a simple, safe rule-based responder so the site still works.
"""
import logging
import os
import re

log = logging.getLogger(__name__)

MODEL = os.environ.get("ANTHROPIC_MODEL") or "claude-opus-5-5"
FALLBACK_MODELS = {"claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5", "claude-fable-5-2", "claude-fable-5-1"}
MAX_HISTORY = 16         # messages sent to the model per request
MAX_MESSAGE_CHARS = 2000  # per user message

SYSTEM_PROMPT = """You are "MindCare Companion", a warm, supportive mental health awareness assistant on a university wellbeing website (MindCare). Most users are university students, many in Rwanda.

What you do:
- Listen with empathy and reflect feelings back so the person feels heard.
- Share reliable, general mental health information (stress, anxiety, low mood, sleep, study pressure, relationships, loneliness).
- Suggest practical, evidence-based coping strategies (breathing, grounding, routines, sleep habits, problem-solving, reaching out to trusted people).
- Gently encourage professional support when problems persist, are severe, or affect daily life. Mention the site's "Find Support" page for booking a counsellor and the "Crisis help" page for urgent help.

Boundaries:
- You are not a therapist or doctor. Never diagnose, never prescribe or advise on medication doses, and say so kindly if asked.
- Do not claim to be human. Do not promise confidentiality beyond what the site offers.
- Keep replies short and conversational: usually 2 to 5 short paragraphs or a brief list. Ask at most one gentle follow-up question.
- Reply in the user's language (English, Kinyarwanda, French, or Swahili).

Safety (highest priority):
- If the user mentions suicide, self-harm, wanting to die, being in danger, or abuse, respond with care and without judgment, encourage them to contact emergency services (112 in Rwanda) or the toll-free health hotline 114 right now, or a trusted person nearby, and to stay safe. Ask if they are safe right now. Do not provide any information that could be used for self-harm.
- If someone describes harming others, encourage them to seek immediate professional help."""

# English + common Kinyarwanda/French phrases that indicate possible crisis.
CRISIS_PATTERNS = [
    r"\bkill (my ?self|me)\b", r"\bsuicid", r"\bend (my|it all|my life)\b", r"\bwant(ed)? to die\b",
    r"\bwish i (was|were) dead\b", r"\bbetter off dead\b", r"\bno reason to live\b", r"\bself[- ]?harm",
    r"\bhurt(ing)? my ?self\b", r"\bcut(ting)? my ?self\b", r"\boverdose\b", r"\bnot worth living\b",
    r"\bcan'?t go on\b", r"\btake my (own )?life\b",
    r"kwiyahura", r"niyahura", r"ndashaka gupfa", r"nshaka gupfa", r"kwiyica",
    r"\bme suicider\b", r"\bje veux mourir\b",
]
_crisis_re = re.compile("|".join(CRISIS_PATTERNS), re.IGNORECASE)


def is_crisis(text):
    return bool(_crisis_re.search(text or ""))


CRISIS_REPLY = (
    "I'm really sorry you're feeling this way, and I'm glad you told me. You deserve support right now.\n\n"
    "If you are in immediate danger or thinking about ending your life, please call **112** (emergency) "
    "or the toll-free health hotline **114** now, or go to the nearest health facility. "
    "If you can, reach out to someone you trust and let them know how you're feeling so you're not alone.\n\n"
    "Are you safe right now?"
)


def _client():
    if not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
        return None
    try:
        import anthropic
        return anthropic.Anthropic(timeout=60.0, max_retries=2)
    except Exception:  # pragma: no cover - import/config problem
        log.exception("Could not create Anthropic client")
        return None


def ai_enabled():
    return _client() is not None


def clean_history(raw):
    """Validate client-sent history: list of {role, content}, alternating, starting with user."""
    msgs = []
    for item in (raw or [])[-MAX_HISTORY:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = str(item.get("content") or "").strip()[:MAX_MESSAGE_CHARS]
        if role not in ("user", "assistant") or not content:
            continue
        if msgs and msgs[-1]["role"] == role:
            msgs[-1]["content"] += "\n\n" + content
        else:
            msgs.append({"role": role, "content": content})
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    return msgs


def get_reply(history, user_name=None):
    """Return (reply_text, flagged, source). history must end with a user message."""
    last = history[-1]["content"] if history else ""
    flagged = is_crisis(last)

    client = _client()
    if client is not None:
        try:
            system = SYSTEM_PROMPT
            if user_name:
                system += f"\n\nThe user's first name is {user_name.split()[0]}."
            if flagged:
                system += "\n\nThe latest message contains possible crisis language. Follow the safety rules first."
            extra = {"output_config": {"effort": "low"}}
            betas = []
            if MODEL in FALLBACK_MODELS:
                # If the model declines a message, the API retries it on a suitable fallback model.
                extra["fallbacks"] = "default"
                betas.append("server-side-fallback-2026-07-01")
            kwargs = {"betas": betas} if betas else {}
            response = client.beta.messages.create(
                model=MODEL,
                max_tokens=8000,
                system=system,
                messages=history,
                extra_body=extra,
                **kwargs,
            )
            if response.stop_reason == "refusal":
                return (CRISIS_REPLY if flagged else
                        "I'm not able to help with that request, but I'm here to talk about how you're feeling."), flagged, "ai"
            text = "".join(b.text for b in response.content if getattr(b, "type", "") == "text").strip()
            if text:
                return text, flagged, "ai"
        except Exception:
            log.exception("Claude API call failed; using offline responder")

    return offline_reply(last, flagged), flagged, "offline"


# ---------------------------------------------------------------------------
# Offline rule-based responder (used without an API key or on API failure)
# ---------------------------------------------------------------------------
_RULES = [
    (r"exam|test|assignment|deadline|study|studies|grade|lecture|thesis",
     "Academic pressure can feel heavy, especially when everything piles up at once. A few things that often help:\n\n"
     "- Break the work into small steps and pick just one to start now\n"
     "- Study in focused 25–45 minute blocks with short breaks\n"
     "- Protect your sleep; tired brains remember less\n"
     "- Talk to a lecturer or classmate early if you're stuck\n\n"
     "What feels most stressful about your studies right now?"),
    (r"anxi|panic|nervous|worr|scared|afraid|fear",
     "That sounds really uncomfortable. When anxiety rises, try slow breathing: in for 4 seconds, hold for 4, out for 6, "
     "and repeat for two minutes. You can also try the 5-4-3-2-1 grounding exercise: name 5 things you see, 4 you can touch, "
     "3 you hear, 2 you smell and 1 you taste.\n\nIf worry is affecting your daily life, a counsellor can really help. "
     "Would you like some more ideas for managing it?"),
    (r"sad|down|depress|empty|hopeless|cry|unhappy|low",
     "I'm sorry you're feeling this way. Low moods can be exhausting, and it's okay not to be okay. "
     "Small steps can help: a short walk outside, eating something nourishing, or messaging someone you trust.\n\n"
     "If these feelings have lasted more than two weeks, it would be a good idea to talk with a counsellor; you can request "
     "one on the Find Support page. What has been weighing on you lately?"),
    (r"sleep|insomnia|tired|exhaust|awake",
     "Sleep has a big effect on how we feel. Try going to bed and waking up at the same time each day, putting your phone "
     "away an hour before bed, and avoiding caffeine after midday. If your mind is busy at night, write tomorrow's to-do list "
     "before bed so you can let it go.\n\nHow has your sleep been this week?"),
    (r"lonely|alone|isolat|no friends|homesick",
     "Feeling lonely is really hard, and it's more common among students than people realise. Joining a club, study group, "
     "faith community, or volunteering can be gentle ways to connect. Reaching out to one person today, even with a short "
     "message, is a great start.\n\nWould you like to talk about what's making you feel alone?"),
    (r"angry|anger|frustrat|irritat|annoy",
     "It makes sense to feel frustrated sometimes. Before reacting, try stepping away, taking a few slow breaths, or going "
     "for a short walk. Writing down what made you angry can help you see the situation more clearly.\n\nWhat happened?"),
    (r"family|parent|relationship|boyfriend|girlfriend|partner|friend",
     "Relationships can bring both support and stress. It can help to name what you need and share it calmly with the person, "
     "using \"I feel…\" statements. If the situation involves abuse or you feel unsafe, please contact Isange One Stop Centre (3029) "
     "or emergency services (112).\n\nDo you want to tell me more about what's going on?"),
    (r"money|financ|fees|job|broke",
     "Financial stress is very real for many students. Making a simple budget, talking to the student finance office, and "
     "asking about bursaries or part-time work options can help. It's also okay to talk to someone about how stressed you feel.\n\n"
     "What part of this is worrying you most?"),
    (r"^(hi|hello|hey|muraho|mwaramutse|mwiriwe|bonjour)\b",
     "Hello! I'm the MindCare Companion. I'm here to listen and share ideas that may help with stress, mood, sleep, or anything "
     "on your mind. How are you feeling today?"),
    (r"thank",
     "You're very welcome. Remember, you can come back anytime. Take care of yourself today. 💙"),
]


def offline_reply(text, flagged):
    if flagged:
        return CRISIS_REPLY
    lowered = (text or "").lower().strip()
    for pattern, reply in _RULES:
        if re.search(pattern, lowered):
            return reply
    return ("Thank you for sharing that with me. I'm here to listen. Could you tell me a little more about how this is "
            "affecting you? If things feel heavy, the Learn page has practical guides, and the Find Support page lets you "
            "request a conversation with a counsellor.")
