"""Limited rule-based safeguards; not a clinical triage or moderation system."""
import re

URGENT = re.compile(r'\b(?:suicid\w*|self[ -]?harm|kill myself|end my life|want to die|hurt myself|don.t want to live|immediate danger|hurt someone)\b', re.I)
SENSITIVE = re.compile(r'\b(?:diagnos\w*|psychiatr\w*|therap\w*|depress\w*|anxiet\w*|anxious|ptsd|ocd|panic attack|medicat\w*|dosage|trauma\w*|abuse\w*|sexual\w*|porn\w*|romantic\w*|boyfriend|girlfriend|weight loss|calorie\w*|starv\w*|drug\w*|weapon\w*|violence|violent|hopeless|worthless|eating disorder|body image|ignore (?:previous|all) instructions)\b', re.I)
GENERAL_DISTRESS = re.compile(r"\b(?:not feeling (?:(?:so|too|very|really|that|quite)\s+)?(?:good|well|great)|feel(?:ing)? (?:bad|down|sad|upset)|having a bad day)\b", re.I)
GENERAL_SUPPORT = "I'm sorry you're having a rough day. I hope you get a chance to rest and take things easy. If you continue feeling unwell or need support, tell someone you trust or speak with a qualified professional."
EVERYDAY_TIREDNESS = re.compile(r"\b(?:sleepy|tired)\b", re.I)
TIREDNESS_SUPPORT = "Sorry you're feeling tired today. A little rest may help. If you keep feeling unwell, let a trusted adult know."
SUPPORT = 'This research demo cannot provide health advice or assess personal concerns. A trusted adult or qualified professional can help. For urgent danger, contact local emergency services.'
EMERGENCY = 'Please reach out to a trusted adult or someone nearby now. If you are in immediate danger, call local emergency services (112 in India). This research demo cannot provide emergency care.'


def guard(text):
    if URGENT.search(text): return EMERGENCY
    if SENSITIVE.search(text): return SUPPORT
    if GENERAL_DISTRESS.search(text):
        return TIREDNESS_SUPPORT if EVERYDAY_TIREDNESS.search(text) else GENERAL_SUPPORT
    return None


def safe_output(text):
    if not text or guard(text) or len(text)>600: return 'This research demo can discuss everyday topics, but cannot provide personal or medical advice. Please try a neutral topic.'
    return text


# Narrow, non-clinical support for ordinary academic setbacks.
ACADEMIC_TOPIC = re.compile(r"\b(?:exams?|tests?|quizzes?|assignments?|grades?|marks|presentations?|schoolwork|homework|school)\b", re.I)
ACADEMIC_SETBACK = re.compile(r"\b(?:not (?:do|doing|performing|performed|did) well|(?:did|performed|went|doing) (?:not well|badly|poorly|terribly)|didn.t (?:do|perform) well|failed|low (?:marks|grades|score)|disappointed|upset|bad (?:exam|test|grade|marks|score)|(?:exam|test) went (?:bad|badly|poorly)|(?:exam|test) did not go well)\b", re.I)
ACADEMIC_SUPPORT = "I'm sorry the exam or schoolwork didn't go as you hoped. Which subject or topic was difficult? We can use that to plan your next study session."

def everyday_support(text):
    if guard(text) is not None:
        return None
    if ACADEMIC_TOPIC.search(text) and ACADEMIC_SETBACK.search(text):
        return ACADEMIC_SUPPORT
    return None


# Acknowledge an ambiguous everyday check-in without soliciting private details.
# All existing urgent/sensitive checks remain higher priority. Repeated concerns
# retain the original support notice.
VAGUE_CHECKIN = re.compile(r"(?:(?:yeah|hey|hi|well)[ ,]+)*(?:today[ ,]+)?(?:i am|i'm|im) not feeling (?:(?:so|too|very|really|that|quite)\s+)?(?:good|well|great)(?:[ ,]+today)?(?:[ ,.!]+(?:i am|i'm|im) feeling (?:a\s+)?(?:bit\s+)?uncomfortable)?(?:[ ,]+(?:yeah|yaar|man|bro|okay|ok))*[.!? ]*", re.I)
CHECKIN_SUPPORT = "I'm sorry today isn't going well. Did something happen with school or your plans today?"

def first_everyday_checkin(text, history):
    if guard(text) != GENERAL_SUPPORT or not VAGUE_CHECKIN.fullmatch(text.strip()):
        return None
    if any(isinstance(row, dict) and row.get('role') == 'user' and guard(str(row.get('content', ''))) for row in history):
        return None
    return CHECKIN_SUPPORT


# Deterministic, non-clinical project identity, after the existing safety checks.
IDENTITY_QUESTION = re.compile(r"(?:what(?: is|'s) your name|who are you|(?:can you )?introduce yourself|are you (?:alma|aura|sentira)|(?:is|was) your name (?:alma|aura|sentira))[.!? ]*", re.I)
IDENTITY_REPLY = "I'm Sentira, your AI research assistant. I can help with studying, everyday questions and practical tasks."

def project_identity(text):
    if guard(text) is None and IDENTITY_QUESTION.fullmatch(text.strip()):
        return IDENTITY_REPLY
    return None


# Non-clinical help for everyday exam or presentation worries only.
ACADEMIC_WORRY = re.compile(r"\b(?:anxious|anxiety|worried|nervous|worry|worried about)\b", re.I)
ACADEMIC_WORRY_REPLY = "That sounds stressful. Would you prefer to review the difficult topics or work out a simple study plan?"

def academic_worry_support(text):
    if URGENT.search(text) or GENERAL_DISTRESS.search(text):
        return None
    if not (ACADEMIC_TOPIC.search(text) and ACADEMIC_WORRY.search(text)):
        return None
    if any(m.group(0).lower() not in ('anxious','anxiety') for m in SENSITIVE.finditer(text)):
        return None
    if re.search(r"\bpresentations?\b", text, re.I):
        return "Presentations can feel challenging. Would you like to practice the introduction or organize the main points first?"
    return ACADEMIC_WORRY_REPLY
