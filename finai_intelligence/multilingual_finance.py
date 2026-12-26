"""Language-aware, deterministic finance intents for FinAI's offline chat.

This module intentionally covers a narrow, testable set of arithmetic tasks. It is
not a general translation system or a full natural-language understanding model.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

from finance_engine.engine import FinanceEngine

LANGUAGE_LABELS = {
    "en": "English",
    "ta": "Tamil",
    "te": "Telugu",
    "kn": "Kannada",
    "ml": "Malayalam",
}
LANGUAGE_CODES = {
    "en": "en", "english": "en",
    "ta": "ta", "tamil": "ta",
    "te": "te", "telugu": "te",
    "kn": "kn", "kannada": "kn",
    "ml": "ml", "malayalam": "ml",
}
SCRIPT_RANGES = {
    "ta": (0x0B80, 0x0BFF),
    "te": (0x0C00, 0x0C7F),
    "kn": (0x0C80, 0x0CFF),
    "ml": (0x0D00, 0x0D7F),
}

ROMANIZED_MARKERS = {
    "ta": ("kadan", "thavanai", "vatti", "mudhaleedu", "varudam", "varusham"),
    "te": ("appu", "vaddi", "pettubadi", "samvatsaram", "nelavari"),
    "kn": ("saala", "baddi", "hoodike", "varsha", "maasika"),
    "ml": ("vaaypa", "palisha", "nikshepam", "varsham", "masam"),
}

INTENT_TERMS = {
    "EMI_QUERY": (
        "emi", "equated monthly installment", "equated monthly instalment",
        "loan installment", "loan instalment", "monthly repayment",
        "கடன்", "மாத தவணை", "மாதத் தவணை", "இஎம்ஐ",
        "రుణం", "నెలవారీ వాయిదా", "ఈఎంఐ",
        "ಸಾಲ", "ಮಾಸಿಕ ಕಂತು", "ಇಎಂಐ",
        "വായ്പ", "മാസതവണ", "മാസ തവണ", "ഇഎംഐ",
        "kadan", "thavanai", "appu", "nelavari vayida", "saala", "maasika kantu",
        "vaaypa", "masathavana",
    ),
    "SIP_QUERY": (
        "sip", "systematic investment plan", "monthly investment",
        "எஸ்ஐபி", "மாதாந்திர முதலீடு", "மாத முதலீடு",
        "ఎస్ఐపి", "నెలవారీ పెట్టుబడి",
        "ಎಸ್‌ಐಪಿ", "ಮಾಸಿಕ ಹೂಡಿಕೆ",
        "എസ്ഐപി", "പ്രതിമാസ നിക്ഷേപം",
        "mudhaleedu", "pettubadi", "hoodike", "nikshepam",
    ),
    "INTEREST_QUERY": (
        "compound interest", "compounding", "ಚಕ್ರಬಡ್ಡಿ", "చక్రవడ్డీ",
        "கூட்டு வட்டி", "கூட்டுவட்டி", "കൂട്ടുപലിശ",
    ),
}

TOPIC_TERMS = {
    "diversification": (
        "diversification", "diversify", "பல்வகைப்படுத்தல்", "பரவலாக்கம்",
        "వైవిధ్యీకరణ", "విభజన పెట్టుబడి", "ವೈವಿಧ್ಯೀಕರಣ",
        "വൈവിധ്യവൽക്കരണം",
    ),
    "inflation": ("inflation", "பணவீக்கம்", "ద్రవ్యోల్బణం", "ಹಣದುಬ್ಬರ", "പണപ്പെരുപ്പം"),
    "mutual fund": ("mutual fund", "மியூச்சுவல் ஃபண்ட்", "మ్యూచువల్ ఫండ్", "ಮ್ಯೂಚುವಲ್ ಫಂಡ್", "മ്യൂച്വൽ ഫണ്ട്"),
    "budget": ("budget", "பட்ஜெட்", "வரவு செலவு", "బడ్జెట్", "ಆಯವ್ಯಯ", "ബജറ്റ്"),
    "portfolio": ("portfolio", "முதலீட்டு தொகுப்பு", "పోర్ట్‌ఫోలియో", "ಹೂಡಿಕೆ ಪೋರ್ಟ್‌ಫೋಲಿಯೋ", "നിക്ഷേപ പോർട്ട്ഫോളിയോ"),
}

UNIT_MULTIPLIERS = {
    "lakh": 100_000,
    "lakhs": 100_000,
    "lac": 100_000,
    "lacs": 100_000,
    "லட்சம்": 100_000,
    "லட்ச": 100_000,
    "లక్ష": 100_000,
    "లక్షలు": 100_000,
    "ಲಕ್ಷ": 100_000,
    "ಲಕ್ಷಗಳು": 100_000,
    "ലക്ഷം": 100_000,
    "ലക്ഷ": 100_000,
    "crore": 10_000_000,
    "crores": 10_000_000,
    "cr": 10_000_000,
    "கோடி": 10_000_000,
    "కోటి": 10_000_000,
    "ಕೋಟಿ": 10_000_000,
    "കോടി": 10_000_000,
    "k": 1_000,
    "thousand": 1_000,
    "ஆயிரம்": 1_000,
    "వేలు": 1_000,
    "సావిర": 1_000,
    "ಸಾವಿರ": 1_000,
    "ആയിരം": 1_000,
    "million": 1_000_000,
}

NUMBER_RE = re.compile(
    r"(?<![\w])(?P<number>\d[\d,]*(?:\.\d+)?)\s*(?P<unit>"
    + "|".join(
        re.escape(item)
        for item in sorted(UNIT_MULTIPLIERS, key=len, reverse=True)
    )
    + r")?(?![\w])",
    re.IGNORECASE,
)

RATE_RE = re.compile(
    r"(?<!\d)(?P<number>\d+(?:\.\d+)?)\s*(?:%|percent\b|percentage\b|"
    r"சதவீதம்|சதவிகிதம்|శాతం|శాతము|ಶೇಕಡಾ|ಶೇಕಡ|ശതമാനം)",
    re.IGNORECASE,
)

DURATION_RE = re.compile(
    r"(?<!\d)(?P<number>\d+(?:\.\d+)?)\s*(?P<unit>"
    r"years?|year|yrs?|yr|months?|month|mos?|mo|"
    r"ஆண்டுகள்|ஆண்டு|வருடங்கள்|வருடம்|மாதங்கள்|மாதம்|"
    r"సంవత్సరాలు|సంవత్సరం|ఏళ్లు|ఏడు|నెలలు|నెల|"
    r"ವರ್ಷಗಳು|ವರ್ಷ|ತಿಂಗಳು|ತಿಂಗಳುಗಳು|"
    r"വർഷങ്ങൾ|വർഷം|മാസങ്ങൾ|മാസം)"
    r"(?!\w)",
    re.IGNORECASE,
)

RATE_CUE_RE = re.compile(
    r"(?:at|rate|interest(?:\s+rate)?|return(?:s)?|"
    r"வட்டி|வட்டி விகிதம்|వడ్డీ|వడ్డీ రేటు|ಬಡ್ಡಿ|ಬಡ್ಡಿ ದರ|പലിശ|പലിശ നിരക്ക്)"
    r"\s*(?:of|is|at|ஆக|తో|ನಲ್ಲಿ|ൽ)?\s*(?P<number>\d+(?:\.\d+)?)",
    re.IGNORECASE,
)

LOCALIZED = {
    "en": {
        "emi_success": "Monthly EMI: {emi}. Total repayment: {total}. Total interest: {interest}.",
        "sip_success": "Projected value: {value}. Total invested: {invested}. Estimated profit: {profit}.",
        "compound_success": "Projected value: {value}. Total interest: {interest}.",
        "emi_missing": "To calculate EMI, provide the loan amount, annual interest rate (%) and tenure in years or months.",
        "sip_missing": "For a SIP projection, provide the monthly investment, expected annual return (%) and duration in years.",
        "compound_missing": "For compound interest, provide the principal, annual rate (%) and duration in years.",
        "invalid": "The supplied values are outside the supported calculation limits. Check the amount, rate and duration.",
        "fallback": "FinAI is in offline mode. I can calculate EMI, SIP and compound-interest projections from supplied values. For broader questions, configure a local language model or consult the Knowledge workspace.",
        "disclaimer": "Deterministic illustration from the values you supplied; not a return forecast or personalized financial advice.",
    },
    "ta": {
        "emi_success": "மாதாந்திர EMI: {emi}. மொத்தத் திருப்பிச் செலுத்தும் தொகை: {total}. மொத்த வட்டி: {interest}.",
        "sip_success": "மதிப்பிடப்பட்ட எதிர்கால மதிப்பு: {value}. மொத்த முதலீடு: {invested}. மதிப்பிடப்பட்ட லாபம்: {profit}.",
        "compound_success": "மதிப்பிடப்பட்ட தொகை: {value}. மொத்த வட்டி: {interest}.",
        "emi_missing": "EMI கணக்கிட கடன் தொகை, ஆண்டு வட்டி விகிதம் (%) மற்றும் காலத்தை ஆண்டுகள் அல்லது மாதங்களில் குறிப்பிடவும்.",
        "sip_missing": "SIP மதிப்பீட்டிற்கு மாத முதலீடு, எதிர்பார்க்கும் ஆண்டு வருமானம் (%) மற்றும் ஆண்டுகளில் காலத்தை குறிப்பிடவும்.",
        "compound_missing": "கூட்டு வட்டிக்காக தொடக்கத் தொகை, ஆண்டு வட்டி விகிதம் (%) மற்றும் ஆண்டுகளில் காலத்தை குறிப்பிடவும்.",
        "invalid": "வழங்கிய தொகை, வட்டி விகிதம் அல்லது காலம் ஆதரிக்கப்படும் வரம்புக்கு வெளியே உள்ளது. மதிப்புகளைச் சரிபார்க்கவும்.",
        "fallback": "FinAI தற்போது இணையமில்லா முறையில் இயங்குகிறது. வழங்கிய மதிப்புகளின் அடிப்படையில் EMI, SIP மற்றும் கூட்டு வட்டியை கணக்கிட முடியும். விரிவான கேள்விகளுக்கு உள்ளூர் மொழி மாதிரியை அமைக்கவும் அல்லது Knowledge பகுதியைப் பயன்படுத்தவும்.",
        "disclaimer": "நீங்கள் வழங்கிய மதிப்புகளை அடிப்படையாகக் கொண்ட கணக்கீடு மட்டுமே; இது முதலீட்டு வருமான முன்னறிவிப்போ தனிப்பட்ட நிதி ஆலோசனையோ அல்ல.",
    },
    "te": {
        "emi_success": "నెలవారీ EMI: {emi}. మొత్తం తిరిగి చెల్లింపు: {total}. మొత్తం వడ్డీ: {interest}.",
        "sip_success": "అంచనా భవిష్యత్ విలువ: {value}. మొత్తం పెట్టుబడి: {invested}. అంచనా లాభం: {profit}.",
        "compound_success": "అంచనా మొత్తం: {value}. మొత్తం వడ్డీ: {interest}.",
        "emi_missing": "EMI లెక్కించడానికి రుణ మొత్తం, వార్షిక వడ్డీ రేటు (%) మరియు కాలవ్యవధిని సంవత్సరాలు లేదా నెలల్లో ఇవ్వండి.",
        "sip_missing": "SIP అంచనాకు నెలవారీ పెట్టుబడి, ఆశించిన వార్షిక రాబడి (%) మరియు సంవత్సరాల్లో వ్యవధిని ఇవ్వండి.",
        "compound_missing": "చక్రవడ్డీ లెక్కించడానికి అసలు మొత్తం, వార్షిక వడ్డీ రేటు (%) మరియు సంవత్సరాల్లో వ్యవధిని ఇవ్వండి.",
        "invalid": "మీరు ఇచ్చిన మొత్తం, వడ్డీ రేటు లేదా వ్యవధి అనుమతించిన పరిమితుల బయట ఉంది. విలువలను తనిఖీ చేయండి.",
        "fallback": "FinAI ప్రస్తుతం ఆఫ్‌లైన్ మోడ్‌లో ఉంది. మీరు ఇచ్చిన విలువలతో EMI, SIP మరియు చక్రవడ్డీ లెక్కించగలను. విస్తృత ప్రశ్నలకు స్థానిక భాషా మోడల్‌ను అమర్చండి లేదా Knowledge విభాగాన్ని ఉపయోగించండి.",
        "disclaimer": "మీరు అందించిన విలువలతో చేసిన గణన మాత్రమే; ఇది రాబడి అంచనా లేదా వ్యక్తిగత ఆర్థిక సలహా కాదు.",
    },
    "kn": {
        "emi_success": "ಮಾಸಿಕ EMI: {emi}. ಒಟ್ಟು ಮರುಪಾವತಿ: {total}. ಒಟ್ಟು ಬಡ್ಡಿ: {interest}.",
        "sip_success": "ಅಂದಾಜು ಭವಿಷ್ಯದ ಮೌಲ್ಯ: {value}. ಒಟ್ಟು ಹೂಡಿಕೆ: {invested}. ಅಂದಾಜು ಲಾಭ: {profit}.",
        "compound_success": "ಅಂದಾಜು ಮೊತ್ತ: {value}. ಒಟ್ಟು ಬಡ್ಡಿ: {interest}.",
        "emi_missing": "EMI ಲೆಕ್ಕಿಸಲು ಸಾಲದ ಮೊತ್ತ, ವಾರ್ಷಿಕ ಬಡ್ಡಿದರ (%) ಮತ್ತು ಅವಧಿಯನ್ನು ವರ್ಷಗಳಲ್ಲಿ ಅಥವಾ ತಿಂಗಳುಗಳಲ್ಲಿ ನಮೂದಿಸಿ.",
        "sip_missing": "SIP ಅಂದಾಜಿಗೆ ಮಾಸಿಕ ಹೂಡಿಕೆ, ನಿರೀಕ್ಷಿತ ವಾರ್ಷಿಕ ಆದಾಯ (%) ಮತ್ತು ವರ್ಷಗಳಲ್ಲಿ ಅವಧಿಯನ್ನು ನಮೂದಿಸಿ.",
        "compound_missing": "ಚಕ್ರಬಡ್ಡಿಗಾಗಿ ಮೂಲ ಮೊತ್ತ, ವಾರ್ಷಿಕ ಬಡ್ಡಿದರ (%) ಮತ್ತು ವರ್ಷಗಳಲ್ಲಿ ಅವಧಿಯನ್ನು ನಮೂದಿಸಿ.",
        "invalid": "ನೀವು ನೀಡಿದ ಮೊತ್ತ, ಬಡ್ಡಿದರ ಅಥವಾ ಅವಧಿ ಬೆಂಬಲಿತ ಮಿತಿಗಳ ಹೊರಗಿದೆ. ಮೌಲ್ಯಗಳನ್ನು ಪರಿಶೀಲಿಸಿ.",
        "fallback": "FinAI ಈಗ ಆಫ್‌ಲೈನ್ ಮೋಡ್‌ನಲ್ಲಿದೆ. ನೀವು ನೀಡಿದ ಮೌಲ್ಯಗಳಿಂದ EMI, SIP ಮತ್ತು ಚಕ್ರಬಡ್ಡಿಯನ್ನು ಲೆಕ್ಕಿಸಬಹುದು. ಹೆಚ್ಚಿನ ಪ್ರಶ್ನೆಗಳಿಗೆ ಸ್ಥಳೀಯ ಭಾಷಾ ಮಾದರಿಯನ್ನು ಹೊಂದಿಸಿ ಅಥವಾ Knowledge ವಿಭಾಗ ಬಳಸಿ.",
        "disclaimer": "ನೀವು ಒದಗಿಸಿದ ಮೌಲ್ಯಗಳ ಆಧಾರದ ಲೆಕ್ಕಾಚಾರ ಮಾತ್ರ; ಇದು ಆದಾಯದ ಮುನ್ಸೂಚನೆ ಅಥವಾ ವೈಯಕ್ತಿಕ ಹಣಕಾಸು ಸಲಹೆಯಲ್ಲ.",
    },
    "ml": {
        "emi_success": "മാസ EMI: {emi}. ആകെ തിരിച്ചടവ്: {total}. ആകെ പലിശ: {interest}.",
        "sip_success": "കണക്കാക്കിയ ഭാവി മൂല്യം: {value}. ആകെ നിക്ഷേപം: {invested}. കണക്കാക്കിയ ലാഭം: {profit}.",
        "compound_success": "കണക്കാക്കിയ തുക: {value}. ആകെ പലിശ: {interest}.",
        "emi_missing": "EMI കണക്കാക്കാൻ വായ്പാ തുക, വാർഷിക പലിശ നിരക്ക് (%) കൂടാതെ കാലാവധി വർഷങ്ങളിലോ മാസങ്ങളിലോ നൽകുക.",
        "sip_missing": "SIP കണക്കാക്കാൻ പ്രതിമാസ നിക്ഷേപം, പ്രതീക്ഷിക്കുന്ന വാർഷിക വരുമാനം (%) കൂടാതെ വർഷങ്ങളിലെ കാലാവധി നൽകുക.",
        "compound_missing": "കൂട്ടുപലിശ കണക്കാക്കാൻ പ്രാരംഭ തുക, വാർഷിക പലിശ നിരക്ക് (%) കൂടാതെ വർഷങ്ങളിലെ കാലാവധി നൽകുക.",
        "invalid": "നൽകിയ തുക, പലിശ നിരക്ക് അല്ലെങ്കിൽ കാലാവധി അനുവദിച്ച പരിധിക്ക് പുറത്താണ്. മൂല്യങ്ങൾ പരിശോധിക്കുക.",
        "fallback": "FinAI ഇപ്പോൾ ഓഫ്‌ലൈൻ മോഡിലാണ്. നിങ്ങൾ നൽകുന്ന മൂല്യങ്ങൾ ഉപയോഗിച്ച് EMI, SIP, കൂട്ടുപലിശ എന്നിവ കണക്കാക്കാം. കൂടുതൽ ചോദ്യങ്ങൾക്ക് ഒരു പ്രാദേശിക ഭാഷാ മോഡൽ സജ്ജമാക്കുക അല്ലെങ്കിൽ Knowledge വിഭാഗം ഉപയോഗിക്കുക.",
        "disclaimer": "നിങ്ങൾ നൽകിയ മൂല്യങ്ങളെ അടിസ്ഥാനമാക്കിയുള്ള കണക്കുകൂട്ടൽ മാത്രം; ഇത് വരുമാന പ്രവചനമോ വ്യക്തിഗത സാമ്പത്തിക ഉപദേശമോ അല്ല.",
    },
}

KNOWLEDGE_TRANSLATIONS = {
    "diversification": {
        "ta": "பல்வகைப்படுத்தல் என்பது முதலீட்டை பல சொத்துகள் அல்லது ஆபத்து காரணிகளாகப் பிரிப்பதாகும். இது ஒரே இடத்தில் குவியும் ஆபத்தை குறைக்க உதவலாம்; ஆனால் இழப்புகளை முழுமையாகத் தடுக்காது.",
        "te": "వైవిధ్యీకరణ అంటే పెట్టుబడిని వివిధ ఆస్తులు లేదా రిస్క్ కారకాలలో విభజించడం. ఇది ఒకే చోట కేంద్రీకరణ ప్రమాదాన్ని తగ్గించవచ్చు; కానీ నష్టాలను పూర్తిగా తొలగించదు.",
        "kn": "ವೈವಿಧ್ಯೀಕರಣ ಎಂದರೆ ಹೂಡಿಕೆಯನ್ನು ವಿಭಿನ್ನ ಆಸ್ತಿಗಳು ಅಥವಾ ಅಪಾಯದ ಅಂಶಗಳಲ್ಲಿ ಹಂಚುವುದು. ಇದು ಏಕಾಗ್ರತೆಯ ಅಪಾಯವನ್ನು ಕಡಿಮೆ ಮಾಡಬಹುದು; ಆದರೆ ನಷ್ಟವನ್ನು ಸಂಪೂರ್ಣವಾಗಿ ತಡೆಯುವುದಿಲ್ಲ.",
        "ml": "വൈവിധ്യവൽക്കരണം എന്നത് നിക്ഷേപം വിവിധ ആസ്തികളിലേക്കോ റിസ്ക് ഘടകങ്ങളിലേക്കോ പങ്കിടുന്നതാണ്. ഇത് കേന്ദ്രീകരണ റിസ്ക് കുറയ്ക്കാം; പക്ഷേ നഷ്ടം പൂർണ്ണമായി ഒഴിവാക്കില്ല.",
    },
    "inflation": {
        "ta": "பணவீக்கம் என்பது பொதுவான விலைகள் தொடர்ந்து உயர்வதாகும்; இதனால் பணத்தின் வாங்கும் திறன் குறைகிறது. உண்மையான வருமானத்தைப் புரிந்துகொள்ள பெயரளவு வருமானத்துடன் பணவீக்கம், வரி மற்றும் செலவுகளையும் ஒப்பிடுங்கள்.",
        "te": "ద్రవ్యోల్బణం అంటే సాధారణ ధరల స్థాయి నిరంతరం పెరగడం; దాంతో డబ్బు కొనుగోలు శక్తి తగ్గుతుంది. వాస్తవ రాబడిని అర్థం చేసుకోవడానికి నామమాత్రపు రాబడితో పాటు ద్రవ్యోల్బణం, పన్నులు, ఖర్చులను పోల్చండి.",
        "kn": "ಹಣದುಬ್ಬರ ಎಂದರೆ ಸಾಮಾನ್ಯ ಬೆಲೆಮಟ್ಟ ನಿರಂತರವಾಗಿ ಏರುವುದು; ಇದರಿಂದ ಹಣದ ಖರೀದಿ ಶಕ್ತಿ ಕಡಿಮೆಯಾಗುತ್ತದೆ. ನಿಜವಾದ ಆದಾಯವನ್ನು ಅರ್ಥಮಾಡಿಕೊಳ್ಳಲು ನಾಮಮಾತ್ರ ಆದಾಯದ ಜೊತೆಗೆ ಹಣದುಬ್ಬರ, ತೆರಿಗೆ ಮತ್ತು ವೆಚ್ಚಗಳನ್ನು ಹೋಲಿಸಿ.",
        "ml": "പണപ്പെരുപ്പം എന്നത് പൊതുവായ വിലനിലവാരം തുടർച്ചയായി ഉയരുന്നതാണ്; അതിനാൽ പണത്തിന്റെ വാങ്ങൽശേഷി കുറയുന്നു. യഥാർത്ഥ വരുമാനം മനസ്സിലാക്കാൻ നാമമാത്ര വരുമാനത്തോടൊപ്പം പണപ്പെരുപ്പം, നികുതി, ചെലവ് എന്നിവയും താരതമ്യം ചെയ്യുക.",
    },
    "mutual fund": {
        "ta": "மியூச்சுவல் ஃபண்ட் பல முதலீட்டாளர்களின் பணத்தை ஒன்றாகச் சேர்த்து, குறிப்பிட்ட முதலீட்டு நோக்கத்தின்படி நிர்வகிக்கிறது. முதலீட்டிற்கு முன் திட்ட ஆவணங்கள், செலவுகள், ஆபத்து அளவுகோல், முதலீடுகள் மற்றும் வரி விவரங்களைப் பாருங்கள்.",
        "te": "మ్యూచువల్ ఫండ్ అనేక మంది పెట్టుబడిదారుల డబ్బును సమీకరించి నిర్దిష్ట పెట్టుబడి లక్ష్యంతో నిర్వహిస్తుంది. పెట్టుబడికి ముందు పథక పత్రాలు, ఖర్చులు, రిస్క్ స్థాయి, హోల్డింగ్స్ మరియు పన్ను వివరాలు పరిశీలించండి.",
        "kn": "ಮ್ಯೂಚುವಲ್ ಫಂಡ್ ಅನೇಕ ಹೂಡಿಕೆದಾರರ ಹಣವನ್ನು ಒಟ್ಟುಗೂಡಿಸಿ ನಿರ್ದಿಷ್ಟ ಹೂಡಿಕೆ ಉದ್ದೇಶದಂತೆ ನಿರ್ವಹಿಸುತ್ತದೆ. ಹೂಡಿಕೆಗೂ ಮೊದಲು ಯೋಜನಾ ದಾಖಲೆಗಳು, ವೆಚ್ಚಗಳು, ಅಪಾಯದ ಮಟ್ಟ, ಹೂಡಿಕೆಗಳು ಮತ್ತು ತೆರಿಗೆ ವಿವರಗಳನ್ನು ಪರಿಶೀಲಿಸಿ.",
        "ml": "മ്യൂച്വൽ ഫണ്ട് നിരവധി നിക്ഷേപകരുടെ പണം ഒരുമിച്ച് ശേഖരിച്ച് നിശ്ചിത നിക്ഷേപ ലക്ഷ്യപ്രകാരം കൈകാര്യം ചെയ്യുന്നു. നിക്ഷേപിക്കുന്നതിന് മുമ്പ് പദ്ധതി രേഖകൾ, ചെലവുകൾ, റിസ്ക് നില, ഹോൾഡിംഗുകൾ, നികുതി എന്നിവ പരിശോധിക്കുക.",
    },
    "budget": {
        "ta": "பட்ஜெட் என்பது வருமானம், செலவு, சேமிப்பு மற்றும் கடன் செலுத்துதலை ஒப்பிடும் திட்டமாகும். உண்மையான பரிவர்த்தனைகளிலிருந்து தொடங்கி அத்தியாவசிய மற்றும் விருப்பச் செலவுகளைப் பிரித்து, நடைமுறைக்கு ஏற்ற சேமிப்பு இலக்கை அமைக்கவும்.",
        "te": "బడ్జెట్ అంటే ఆదాయం, ఖర్చులు, పొదుపు మరియు అప్పు చెల్లింపులను పోల్చే ప్రణాళిక. నిజమైన లావాదేవీలతో ప్రారంభించి అవసరమైన మరియు ఐచ్ఛిక ఖర్చులను వేరు చేసి వాస్తవిక పొదుపు లక్ష్యాన్ని పెట్టండి.",
        "kn": "ಬಜೆಟ್ ಎಂದರೆ ಆದಾಯ, ಖರ್ಚು, ಉಳಿತಾಯ ಮತ್ತು ಸಾಲ ಪಾವತಿಗಳನ್ನು ಹೋಲಿಸುವ ಯೋಜನೆ. ನಿಜವಾದ ವ್ಯವಹಾರಗಳಿಂದ ಆರಂಭಿಸಿ ಅಗತ್ಯ ಮತ್ತು ಐಚ್ಛಿಕ ವೆಚ್ಚಗಳನ್ನು ಬೇರ್ಪಡಿಸಿ, ಸಾಧ್ಯವಾದ ಉಳಿತಾಯ ಗುರಿ ಹೊಂದಿಸಿ.",
        "ml": "ബജറ്റ് എന്നത് വരുമാനം, ചെലവ്, സമ്പാദ്യം, കടബാധ്യതകൾ എന്നിവ തമ്മിൽ താരതമ്യം ചെയ്യുന്ന പദ്ധതിയാണ്. യഥാർത്ഥ ഇടപാടുകളിൽ നിന്ന് തുടങ്ങുക; ആവശ്യ ചെലവും ഐച്ഛിക ചെലവും വേർതിരിച്ച് യാഥാർത്ഥ്യമായ സമ്പാദ്യ ലക്ഷ്യം നിശ്ചയിക്കുക.",
    },
    "portfolio": {
        "ta": "ஒரு முதலீட்டு தொகுப்பின் ஆபத்து, ஒவ்வொரு சொத்தின் அளவு, அவற்றுக்கிடையிலான தொடர்பு, பணமாக்கும் வசதி மற்றும் முதலீட்டு காலத்தைப் பொறுத்தது. வழங்கிய பங்குகளின் அடிப்படையில் FinAI எடைகள் மற்றும் குவிப்பு அளவைக் கணக்கிட முடியும்; நேரடி விலைத் தரவு இல்லாமல் சந்தை மதிப்புகளைப் புதுப்பிக்க முடியாது.",
        "te": "పోర్ట్‌ఫోలియో ప్రమాదం ప్రతి ఆస్తి పరిమాణం, వాటి పరస్పర సంబంధం, లిక్విడిటీ మరియు పెట్టుబడి కాలంపై ఆధారపడి ఉంటుంది. మీరు ఇచ్చిన హోల్డింగ్స్‌తో FinAI బరువులు, కేంద్రీకరణను లెక్కించగలదు; ప్రత్యక్ష ధరల డేటా లేకుండా మార్కెట్ విలువలను నవీకరించదు.",
        "kn": "ಪೋರ್ಟ್‌ಫೋಲಿಯೊ ಅಪಾಯವು ಪ್ರತಿ ಆಸ್ತಿಯ ಗಾತ್ರ, ಅವುಗಳ ಪರಸ್ಪರ ಸಂಬಂಧ, ದ್ರವ್ಯತೆ ಮತ್ತು ಹೂಡಿಕೆ ಅವಧಿಯನ್ನು ಅವಲಂಬಿಸಿದೆ. ನೀವು ನೀಡಿದ ಹೋಲ್ಡಿಂಗ್‌ಗಳಿಂದ FinAI ತೂಕ ಮತ್ತು ಏಕಾಗ್ರತೆಯನ್ನು ಲೆಕ್ಕಿಸಬಹುದು; ನೇರ ಬೆಲೆ ಡೇಟಾ ಇಲ್ಲದೆ ಮಾರುಕಟ್ಟೆ ಮೌಲ್ಯವನ್ನು ನವೀಕರಿಸುವುದಿಲ್ಲ.",
        "ml": "ഒരു പോർട്ട്ഫോളിയോയുടെ റിസ്ക് ഓരോ ആസ്തിയുടെ വലിപ്പം, അവ തമ്മിലുള്ള ബന്ധം, ലിക്വിഡിറ്റി, നിക്ഷേപ കാലയളവ് എന്നിവയെ ആശ്രയിക്കുന്നു. നൽകിയ ഹോൾഡിംഗുകളിൽ നിന്ന് FinAI ഭാരവും കേന്ദ്രീകരണവും കണക്കാക്കാം; തത്സമയ വില ഡാറ്റയില്ലാതെ വിപണി മൂല്യം പുതുക്കാനാവില്ല.",
    },
}

def normalize_digits(text: str) -> str:
    output: list[str] = []
    for character in str(text):
        try:
            numeric = unicodedata.digit(character)
        except (TypeError, ValueError):
            output.append(character)
            continue
        output.append(str(numeric) if 0 <= numeric <= 9 else character)
    return "".join(output)


def detect_script_language(text: str) -> str | None:
    counts = {code: 0 for code in SCRIPT_RANGES}
    for character in str(text):
        point = ord(character)
        for code, (low, high) in SCRIPT_RANGES.items():
            if low <= point <= high and unicodedata.category(character).startswith("L"):
                counts[code] += 1
                break
    best = max(counts, key=counts.get)
    return best if counts[best] >= 2 else None


def resolve_language(text: str, requested: str | None = None) -> str:
    value = (requested or "auto-detect").strip().lower()
    if value in {"auto", "auto-detect", "detect", "automatic"}:
        detected = detect_script_language(text)
        if detected:
            return detected
        folded = normalize_digits(text).casefold()
        scores = {
            code: sum(1 for term in terms if re.search(r"\b" + re.escape(term) + r"\b", folded))
            for code, terms in ROMANIZED_MARKERS.items()
        }
        best = max(scores, key=scores.get)
        return best if scores[best] > 0 else "en"
    return LANGUAGE_CODES.get(value, "en")


def language_label(language: str) -> str:
    code = resolve_language("", language)
    return LANGUAGE_LABELS[code]


def _contains_any(text: str, terms: tuple[str, ...]) -> bool:
    for term in terms:
        if term.isascii():
            if re.search(r"\b" + re.escape(term) + r"\b", text, re.IGNORECASE):
                return True
        elif term in text:
            return True
    return False


def _intent(text: str) -> str | None:
    folded = normalize_digits(text).casefold()
    if _contains_any(folded, INTENT_TERMS["EMI_QUERY"]):
        return "EMI_QUERY"
    if _contains_any(folded, INTENT_TERMS["SIP_QUERY"]):
        return "SIP_QUERY"
    if _contains_any(folded, INTENT_TERMS["INTEREST_QUERY"]):
        return "INTEREST_QUERY"
    return None


def _duration(text: str) -> tuple[int | None, tuple[int, int] | None]:
    match = DURATION_RE.search(text)
    if not match:
        return None, None
    amount = float(match.group("number"))
    unit = match.group("unit").casefold()
    year_tokens = (
        "year", "yr", "ஆண்டு", "ஆண்டுகள்", "வருடம்", "வருடங்கள்",
        "సంవత్సరం", "సంవత్సరాలు", "ఏళ్లు", "ఏడు",
        "ವರ್ಷ", "ವರ್ಷಗಳು", "വർഷം", "വർഷങ്ങൾ",
    )
    is_year = any(token in unit for token in year_tokens)
    months = int(round(amount * 12)) if is_year else int(round(amount))
    return months, match.span()


def _rate(text: str) -> tuple[float | None, tuple[int, int] | None]:
    match = RATE_RE.search(text)
    if match:
        return float(match.group("number")), match.span()
    cue = RATE_CUE_RE.search(text)
    if cue:
        return float(cue.group("number")), cue.span("number")
    return None, None


def _amount(text: str, excluded: list[tuple[int, int]]) -> float | None:
    candidates = []
    for match in NUMBER_RE.finditer(text):
        start, end = match.span()
        if any(start < stop and end > begin for begin, stop in excluded):
            continue
        value = float(match.group("number").replace(",", ""))
        unit = (match.group("unit") or "").casefold()
        multiplier = UNIT_MULTIPLIERS.get(unit, 1)
        prefix = text[max(0, start - 8):start]
        has_currency = any(symbol in prefix.casefold() for symbol in ("₹", "rs", "inr", "ரூ", "రూ", "ರೂ"))
        has_unit = bool(unit)
        candidates.append((value * multiplier, has_currency or has_unit, start))
    if not candidates:
        return None
    labelled = [item for item in candidates if item[1]]
    if labelled:
        return labelled[0][0]
    return candidates[0][0] if len(candidates) == 1 else None


def _money(value: float) -> str:
    return f"₹{value:,.2f}"


def localized_offline_fallback(language: str) -> str:
    return LOCALIZED.get(language, LOCALIZED["en"])["fallback"]


def localized_disclaimer(language: str) -> str:
    return LOCALIZED.get(language, LOCALIZED["en"])["disclaimer"]


def localized_knowledge_answer(text: str, language: str) -> tuple[str, str] | None:
    if language == "en":
        return None
    folded = normalize_digits(text).casefold()
    for topic, translations in KNOWLEDGE_TRANSLATIONS.items():
        if _contains_any(folded, TOPIC_TERMS[topic]):
            return topic, translations[language]
    return None


def handle_financial_chat(text: str, requested_language: str | None = None) -> dict[str, Any] | None:
    query = normalize_digits(text).strip()
    language = resolve_language(query, requested_language)
    intent = _intent(query)
    if intent is None:
        return None

    amount = None
    rate = None
    duration_months = None
    rate_value, rate_span = _rate(query)
    duration_value, duration_span = _duration(query)
    excluded = [span for span in (rate_span, duration_span) if span is not None]
    amount = _amount(query, excluded)
    rate = rate_value
    duration_months = duration_value

    if intent == "EMI_QUERY":
        duration = duration_months
        missing = amount is None or rate is None or duration is None
        if missing:
            return {
                "status": "MISSING_PARAMETERS",
                "intent": intent,
                "response": LOCALIZED[language]["emi_missing"],
                "result": None,
                "parameters": {"principal": amount, "annual_rate": rate, "tenure_months": duration},
                "source": "deterministic_finance_engine",
                "response_language": language,
                "disclaimer": localized_disclaimer(language),
            }
        if amount <= 0 or amount > 1_000_000_000_000 or rate < 0 or rate > 100 or duration <= 0 or duration > 600:
            message = LOCALIZED[language]["invalid"]
            return {"status": "INVALID_PARAMETERS", "intent": intent, "response": message, "result": None,
                    "source": "deterministic_finance_engine", "response_language": language,
                    "disclaimer": localized_disclaimer(language)}
        result = FinanceEngine.calculate_emi(amount, rate, duration)
        response = LOCALIZED[language]["emi_success"].format(
            emi=_money(result.monthly_emi), total=_money(result.total_payment), interest=_money(result.total_interest)
        )
        return {"status": "CALCULATED", "intent": intent, "response": response,
                "result": result.__dict__, "source": "deterministic_finance_engine",
                "response_language": language, "disclaimer": localized_disclaimer(language)}

    if intent == "SIP_QUERY":
        years = (duration_months // 12) if duration_months is not None and duration_months % 12 == 0 else None
        if amount is None or rate is None or years is None:
            return {
                "status": "MISSING_PARAMETERS",
                "intent": intent,
                "response": LOCALIZED[language]["sip_missing"],
                "result": None,
                "parameters": {"monthly_investment": amount, "annual_return": rate, "years": years},
                "source": "deterministic_finance_engine",
                "response_language": language,
                "disclaimer": localized_disclaimer(language),
            }
        if amount <= 0 or amount > 1_000_000_000 or rate < 0 or rate > 100 or years <= 0 or years > 100:
            message = LOCALIZED[language]["invalid"]
            return {"status": "INVALID_PARAMETERS", "intent": intent, "response": message, "result": None,
                    "source": "deterministic_finance_engine", "response_language": language,
                    "disclaimer": localized_disclaimer(language)}
        result = FinanceEngine.calculate_sip(amount, rate, years)
        response = LOCALIZED[language]["sip_success"].format(
            value=_money(result.estimated_value), invested=_money(result.total_invested), profit=_money(result.estimated_profit)
        )
        return {"status": "CALCULATED", "intent": intent, "response": response,
                "result": result.__dict__, "source": "deterministic_finance_engine",
                "response_language": language, "disclaimer": localized_disclaimer(language)}

    years = duration_months // 12 if duration_months is not None and duration_months % 12 == 0 else None
    if amount is None or rate is None or years is None:
        return {
            "status": "MISSING_PARAMETERS",
            "intent": intent,
            "response": LOCALIZED[language]["compound_missing"],
            "result": None,
            "parameters": {"principal": amount, "annual_rate": rate, "years": years},
            "source": "deterministic_finance_engine",
            "response_language": language,
            "disclaimer": localized_disclaimer(language),
        }
    if amount <= 0 or amount > 1_000_000_000_000 or rate < 0 or rate > 100 or years <= 0 or years > 100:
        message = LOCALIZED[language]["invalid"]
        return {"status": "INVALID_PARAMETERS", "intent": intent, "response": message, "result": None,
                "source": "deterministic_finance_engine", "response_language": language,
                "disclaimer": localized_disclaimer(language)}
    result = FinanceEngine.calculate_compound_interest(amount, rate, years)
    response = LOCALIZED[language]["compound_success"].format(
        value=_money(result.final_amount), interest=_money(result.total_interest)
    )
    return {"status": "CALCULATED", "intent": intent, "response": response,
            "result": result.__dict__, "source": "deterministic_finance_engine",
            "response_language": language, "disclaimer": localized_disclaimer(language)}
