"""Picks a picture for a note from its words. Each topic has a drawing in static/notes/art/."""

import re

# Earlier topics win a tie.
TOPICS = {
    "security": "security secure password csrf injection attack cyber privacy lock أمان الأمان الأمن حماية يحمي السري",
    "git": "git github commit branch push merge",
    "chat": "prompt prompts question questions chatbot conversation voice language translate أوامر الأمر سؤال محادثة لغة ترجمة",
    "ai": "ai model models gemini gpt claude openai robot neural الذكاء الاصطناعي نموذج",
    "data": "data database list lists dictionary dictionaries sql table storage بيانات قاعدة قائمة قاموس",
    "web": "web website browser request url django html css server http رابط موقع الويب صفحة متصفح",
    "team": "team meeting people group project friends client اجتماع فريق مجموعة أصدقاء",
    "code": "python code function loop loops variable programming javascript cli bug كود برمجة متغير دالة",
    "plan": "plan steps step goal goals habit habits deadline schedule todo budget خطة الخطة خطوات هدف مشكلة المشكلة موعد",
    "music": "music song songs audio sound singer موسيقى أغنية صوت",
    "science": "science chemistry physics experiment lab fair math علوم العلوم تجربة كيمياء فيزياء الرياضيات",
    "nature": "plant plants water garden tree soil weather animal نبات ماء الماء حديقة شجرة",
    "study": "study book books exam exams reading lesson course school history كتاب مذاكرة المذاكرة اختبار درس دورة مدرسة",
}
TOPICS = {topic: words.split() for topic, words in TOPICS.items()}
DEFAULT = "idea"


def _words(text):
    words = re.findall(r"\w+", text.lower())
    # In Arabic, "and" is the letter و at the start of the next word.
    return words + [word[1:] for word in words if word.startswith("و") and len(word) > 3]


def pick_topic(title, body, tags=()):
    """Words in the title count most, then tags, then the text."""
    title_words, body_words = set(_words(title)), set(_words(body))
    tag_words = set(_words(" ".join(tags)))
    best, best_score = DEFAULT, 1  # one stray word in the text is not enough
    for topic, words in TOPICS.items():
        score = sum(
            4 * (word in title_words) + 3 * (word in tag_words) + (word in body_words)
            for word in words
        )
        if score > best_score:
            best, best_score = topic, score
    return best
