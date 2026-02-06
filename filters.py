import re

BAD_WORDS = [
"porno", "sex", "18+", "xxx", "erotik", "yalangoch",
    "so'k", "sok", "so'kish",
    "axmoq", "tentak",
    "it", "eshak", "mol","onangdikey"
    "harom", "haromi","beda pres bor",
    "Jalab","Jalap"
    "jalab", "jalabcha",
    "fohisha", "fohishalik",
    "dayus", "dayuslik","ami","omi",
    "bachcha", "bachaboz",
    "jinsiy", "yalangoch","onangdi",
    "seks", "sex",
    "porno", "pornografiya",
    "erotik", "erotika","xxx",
    "kot",
      # ko‘p joyda haqorat sifatida ishlatiladi
    "sharmanda",
    "haromi bola","sexx","gandon","onangni","pashol","naxxoy","suka","skay"
    "la'nat",
    "jin ursin",
    "padar", "onasini",
    "onasini so'k",
    "otangni",
    "seni onang",
    "seni otang",
    "qo'toq",
    "qotoq",
    "am","om",
    "блять", "блядь", "бля",
    "сука", "сукин",
    "хуй", "хуе", "хуя",
    "пизда", "пиздец", "пизд",
    "ебать", "ёб", "ёбать", "ебан",
    "мудак", "мудила",
    "гандон",
    "долбоеб", "дебил",
    "тварь",
    "сволочь",
    "шлюха",
    "проститутка",
    "чмо",
    "лох",
    "козёл", "козел",
    "урод",
    "идиот","jalap","jalab","qanchiq",
    "мразь",
    "fuck", "shit", "asshole"  # aralash yozishadi
    # bu yerga haqiqiy 18+ so‘zlarni qo‘sh
]

# word boundary bilan tekshiradi
BAD_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(w) for w in BAD_WORDS) + r")\b",
    flags=re.IGNORECASE
)

def contains_bad_words(text: str) -> bool:
    if not text:
        return False

    # belgilarni tozalaymiz (!!! s a l o m !!!)
    cleaned = re.sub(r"[^\w\s]", " ", text.lower())
    return bool(BAD_PATTERN.search(cleaned))
