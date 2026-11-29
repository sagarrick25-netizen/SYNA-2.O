"""Central UI localization for SYNA 2.0.

Translation strings are keyed independently from widgets. SettingsManager is
(the only) source of the System Language preference; this class only resolves
translations and notifies UI subscribers after a successful settings save.
"""

from __future__ import annotations

import logging
from pathlib import Path
from threading import RLock
from typing import Callable


log = logging.getLogger(__name__)

SUPPORTED_SYSTEM_LANGUAGES = ("English", "Hindi", "Bengali", "Tamil")

# Fonts are optional assets. English continues to use Kivy's default Roboto.
# The Bengali UI font is script-focused and does not include Latin letters;
# Bengali UI translations therefore use Bengali script for product/technical names
# as well, avoiding missing-glyph boxes inside mixed-script labels.
# If a font is missing, Kivy's default font is used as a fallback.
_FONT_FILES = {
    "Hindi": "NotoSansDevanagariUI-Regular.ttf",
    "Bengali": "NotoSansBengaliUI-Regular.ttf",
    "Tamil": "NotoSansTamilUI-Regular.ttf",
}

_FONT_BOLD_FILES = {
    "Hindi": "NotoSansDevanagariUI-Bold.ttf",
    "Bengali": "NotoSansBengaliUI-Bold.ttf",
    "Tamil": "NotoSansTamilUI-Bold.ttf",
}


TRANSLATIONS = {
    # ------------------------------------------------------------------
    # Settings menu and shared controls
    # ------------------------------------------------------------------
    "settings.title": {
        "English": "Settings",
        "Hindi": "सेटिंग्स",
        "Bengali": 'সেটিংস',
        "Tamil": 'அமைப்புகள்',
    },
    "settings.language": {
        "English": "Language",
        "Hindi": "भाषा",
        "Bengali": 'ভাষা',
        "Tamil": 'மொழி',
    },
    "settings.language.subtitle": {
        "English": "System, Chat and Voice language",
        "Hindi": "सिस्टम, चैट और वॉइस की भाषा",
        "Bengali": 'সিস্টেম, চ্যাট ও কণ্ঠস্বরের ভাষা',
        "Tamil": 'செயலி, அரட்டை மற்றும் குரலுக்கான மொழி',
    },
    "settings.sound_vibration": {
        "English": "Sound & Vibration",
        "Hindi": "ध्वनि और कंपन",
        "Bengali": 'শব্দ ও কম্পন',
        "Tamil": 'ஒலி மற்றும் அதிர்வு',
    },
    "settings.sound_vibration.subtitle": {
        "English": "AI sound, alerts, vibration",
        "Hindi": "AI ध्वनि, अलर्ट और कंपन",
        "Bengali": 'কৃত্রিম বুদ্ধিমত্তার শব্দ, সতর্কবার্তা ও কম্পন',
        "Tamil": 'செயற்கை நுண்ணறிவின் ஒலி, எச்சரிக்கைகள் மற்றும் அதிர்வு',
    },
    "settings.voice": {
        "English": "Voice",
        "Hindi": "आवाज़",
        "Bengali": 'কণ্ঠস্বর',
        "Tamil": 'குரல்',
    },
    "settings.voice.subtitle": {
        "English": "Voice type & input/output language",
        "Hindi": "आवाज़ का प्रकार और इनपुट/आउटपुट भाषा",
        "Bengali": 'কণ্ঠের ধরন এবং ইনপুট ও আউটপুটের ভাষা',
        "Tamil": 'குரல் வகை, உள்ளீடு மற்றும் வெளியீட்டு மொழி',
    },
    "settings.profile": {
        "English": "Profile Info",
        "Hindi": "प्रोफ़ाइल जानकारी",
        "Bengali": 'প্রোফাইলের বিবরণ',
        "Tamil": 'சுயவிவர விவரங்கள்',
    },
    "settings.profile.subtitle": {
        "English": "Nickname, about you, custom instructions",
        "Hindi": "उपनाम, आपके बारे में और कस्टम निर्देश",
        "Bengali": 'ডাকনাম, আপনার পরিচিতি ও নিজস্ব নির্দেশনা',
        "Tamil": 'புனைப்பெயர், உங்களைப் பற்றிய அறிமுகம் மற்றும் தனிப்பயன் வழிமுறைகள்',
    },
    "settings.notifications": {
        "English": "Notifications",
        "Hindi": "सूचनाएँ",
        "Bengali": 'বিজ্ঞপ্তি',
        "Tamil": 'அறிவிப்புகள்',
    },
    "settings.notifications.subtitle": {
        "English": "Alerts, alarms, updates",
        "Hindi": "अलर्ट, अलार्म और अपडेट",
        "Bengali": 'সতর্কবার্তা, অ্যালার্ম ও আপডেট',
        "Tamil": 'எச்சரிக்கைகள், அலாரங்கள் மற்றும் புதிய தகவல்கள்',
    },
    "settings.data_safety": {
        "English": "Data Safety & Control",
        "Hindi": "डेटा सुरक्षा और नियंत्रण",
        "Bengali": 'তথ্যের সুরক্ষা ও নিয়ন্ত্রণ',
        "Tamil": 'தரவு பாதுகாப்பு மற்றும் கட்டுப்பாடு',
    },
    "settings.data_safety.subtitle": {
        "English": "Chat access & delete control",
        "Hindi": "चैट एक्सेस और हटाने का नियंत्रण",
        "Bengali": 'চ্যাটে প্রবেশাধিকার ও তথ্য মুছে ফেলার নিয়ন্ত্রণ',
        "Tamil": 'அரட்டையை அணுகுதல் மற்றும் தரவை நீக்குவதற்கான கட்டுப்பாடு',
    },
    "settings.diagnostics": {
        "English": "Diagnostics",
        "Hindi": "डायग्नोस्टिक्स",
        "Bengali": 'সমস্যা নির্ণয়',
        "Tamil": 'பிழை கண்டறிதல்',
    },
    "settings.diagnostics.subtitle": {
        "English": "Runtime errors and application health",
        "Hindi": "रनटाइम त्रुटियाँ और ऐप की स्थिति",
        "Bengali": 'অ্যাপ চলাকালীন ত্রুটি ও অ্যাপের অবস্থা',
        "Tamil": 'செயலி இயங்கும்போது ஏற்படும் பிழைகள் மற்றும் செயலியின் நிலை',
    },
    "settings.diagnostics.not_connected": {
        "English": "Diagnostics is not connected yet.",
        "Hindi": "डायग्नोस्टिक्स अभी कनेक्ट नहीं हुआ है।",
        "Bengali": 'সমস্যা নির্ণয়ের ব্যবস্থা এখনও যুক্ত করা হয়নি।',
        "Tamil": 'பிழை கண்டறியும் வசதி இன்னும் இணைக்கப்படவில்லை.',
    },
    "diagnostics.health.healthy": {
        "English": "HEALTHY",
        "Hindi": "स्वस्थ",
        "Bengali": 'স্বাভাবিক',
        "Tamil": 'இயல்பான நிலை',
    },
    "diagnostics.health.critical": {
        "English": "CRITICAL",
        "Hindi": "गंभीर समस्या",
        "Bengali": 'সংকটজনক',
        "Tamil": 'முக்கிய பிழை',
    },
    "diagnostics.health.issues": {
        "English": "ISSUES DETECTED",
        "Hindi": "त्रुटियाँ पाई गईं",
        "Bengali": 'ত্রুটি শনাক্ত হয়েছে',
        "Tamil": 'பிழைகள் கண்டறியப்பட்டன',
    },
    "diagnostics.health.warnings": {
        "English": "WARNINGS",
        "Hindi": "चेतावनियाँ",
        "Bengali": 'সতর্কবার্তা',
        "Tamil": 'எச்சரிக்கைகள்',
    },
    "diagnostics.no_errors": {
        "English": "NO RUNTIME ERRORS",
        "Hindi": "कोई रनटाइम त्रुटि नहीं",
        "Bengali": 'কোনো সমস্যা পাওয়া যায়নি',
        "Tamil": 'இயக்க நேரப் பிழைகள் இல்லை',
    },
    "diagnostics.no_errors_desc": {
        "English": "SYNA 2.0 is operating normally. No uncaught exceptions or runtime warnings have been captured.",
        "Hindi": "SYNA 2.0 सामान्य रूप से काम कर रहा है। कोई अनसुलझी त्रुटि या चेतावनी दर्ज नहीं हुई है।",
        "Bengali": 'সাইনা ২.০ স্বাভাবিকভাবে কাজ করছে। কোনো ত্রুটি বা সতর্কতা পাওয়া যায়নি।',
        "Tamil": 'சைனா இயல்பாக இயங்குகிறது. பிழைகள் எதுவும் கண்டறியப்படவில்லை.',
    },
    "settings.memory": {
        "English": "Memory",
        "Hindi": "मेमोरी",
        "Bengali": 'স্মৃতি',
        "Tamil": 'நினைவகம்',
    },
    "settings.memory.subtitle": {
        "English": "Control what Syna remembers",
        "Hindi": "Syna क्या याद रखे, इसे नियंत्रित करें",
        "Bengali": 'সাইনা কী মনে রাখবে, তা নিয়ন্ত্রণ করুন',
        "Tamil": 'சைனா எவற்றை நினைவில் வைத்திருக்க வேண்டும் என்பதைக் கட்டுப்படுத்துங்கள்',
    },
    "settings.about": {
        "English": "About",
        "Hindi": "ऐप के बारे में",
        "Bengali": 'অ্যাপ সম্পর্কে',
        "Tamil": 'செயலியைப் பற்றி',
    },
    "settings.about.subtitle": {
        "English": "Help, terms, version, updates",
        "Hindi": "मदद, शर्तें, वर्ज़न और अपडेट",
        "Bengali": 'সহায়তা, ব্যবহারের শর্ত, সংস্করণ ও আপডেট',
        "Tamil": 'உதவி, பயன்பாட்டு விதிமுறைகள், பதிப்பு மற்றும் புதிய தகவல்கள்',
    },
    "settings.reset_app": {
        "English": "Reset App",
        "Hindi": "ऐप रीसेट करें",
        "Bengali": 'অ্যাপ রিসেট করুন',
        "Tamil": 'செயலியை மீட்டமைக்கவும்',
    },
    "settings.reset_app.subtitle": {
        "English": "Reset supported app preferences",
        "Hindi": "समर्थित ऐप प्राथमिकताओं को रीसेट करें",
        "Bengali": 'অ্যাপের সংরক্ষিত পছন্দগুলো আবার নতুন করে সাজান',
        "Tamil": 'செயலியில் சேமிக்கப்பட்ட விருப்பங்களை மீட்டமைக்கவும்',
    },
    "settings.placeholder.description": {
        "English": "This settings module will be implemented in its own file.",
        "Hindi": "इस सेटिंग मॉड्यूल को इसकी अलग फ़ाइल में लागू किया जाएगा।",
        "Bengali": 'এই সেটিংস বিভাগটি আলাদা ফাইলে তৈরি করা হবে।',
        "Tamil": 'இந்த அமைப்புப் பகுதி தனிக் கோப்பில் உருவாக்கப்படும்.',
    },
    "settings.placeholder.not_ready": {
        "English": "This section is not implemented yet.",
        "Hindi": "यह सेक्शन अभी लागू नहीं किया गया है।",
        "Bengali": 'এই বিভাগটি এখনও চালু করা হয়নি।',
        "Tamil": 'இந்தப் பகுதி இன்னும் உருவாக்கப்படவில்லை.',
    },
    "common.save_changes": {
        "English": "Save Changes",
        "Hindi": "बदलाव सेव करें",
        "Bengali": 'পরিবর্তনগুলো সংরক্ষণ করুন',
        "Tamil": 'மாற்றங்களைச் சேமிக்கவும்',
    },
    "common.unsaved_changes": {
        "English": "Unsaved changes",
        "Hindi": "बदलाव अभी सेव नहीं हुए हैं",
        "Bengali": 'পরিবর্তনগুলো এখনও সংরক্ষণ করা হয়নি',
        "Tamil": 'மாற்றங்கள் இன்னும் சேமிக்கப்படவில்லை',
    },
    "common.changes_saved": {
        "English": "Changes saved successfully",
        "Hindi": "बदलाव सफलतापूर्वक सेव हो गए",
        "Bengali": 'পরিবর্তনগুলো সফলভাবে সংরক্ষিত হয়েছে',
        "Tamil": 'மாற்றங்கள் வெற்றிகரமாகச் சேமிக்கப்பட்டன',
    },
    "common.save_failed": {
        "English": "Could not save changes. Check app storage permissions.",
        "Hindi": "बदलाव सेव नहीं हो सके। ऐप की स्टोरेज अनुमति जाँचें।",
        "Bengali": 'পরিবর্তনগুলো সংরক্ষণ করা যায়নি। অ্যাপের স্টোরেজ ব্যবহারের অনুমতি পরীক্ষা করুন।',
        "Tamil": 'மாற்றங்களைச் சேமிக்க முடியவில்லை. செயலியின் சேமிப்பக அனுமதியைச் சரிபார்க்கவும்.',
    },

    # ------------------------------------------------------------------
    # Language page sections, options and informational notes
    # ------------------------------------------------------------------
    "language.page.title": {
        "English": "Language",
        "Hindi": "भाषा",
        "Bengali": 'ভাষা',
        "Tamil": 'மொழி',
    },
    "language.system.title": {
        "English": "System Language",
        "Hindi": "सिस्टम भाषा",
        "Bengali": 'অ্যাপের ভাষা',
        "Tamil": 'செயலியின் மொழி',
    },
    "language.system.description": {
        "English": "Choose the language used throughout the SYNA interface.",
        "Hindi": "SYNA के पूरे इंटरफ़ेस में उपयोग होने वाली भाषा चुनें।",
        "Bengali": 'সাইনা অ্যাপের সব পর্দায় যে ভাষা ব্যবহার হবে, তা বেছে নিন।',
        "Tamil": 'சைனா செயலியின் எல்லாத் திரைகளிலும் பயன்படுத்த வேண்டிய மொழியைத் தேர்ந்தெடுக்கவும்.',
    },
    "language.system.note": {
        "English": "Changes the language of SYNA's interface, including settings, navigation and supported on-screen text. Chat and Voice response languages can be configured separately below.",
        "Hindi": "इससे SYNA के इंटरफ़ेस, सेटिंग्स, नेविगेशन और समर्थित स्क्रीन टेक्स्ट की भाषा बदलेगी। चैट और वॉइस के जवाब की भाषा नीचे अलग से चुनी जा सकती है।",
        "Bengali": 'এতে অ্যাপের সেটিংস, নেভিগেশন ও অন্যান্য সমর্থিত পর্দার লেখার ভাষা বদলাবে। চ্যাট ও কণ্ঠস্বরের উত্তরের ভাষা আলাদাভাবে বেছে নিতে পারবেন।',
        "Tamil": 'இதனால் அமைப்புகள், வழிசெலுத்தல் மற்றும் ஆதரிக்கப்படும் பிற திரைகளின் மொழி மாறும். அரட்டை மற்றும் குரல் பதில்களுக்கான மொழியைத் தனியாகத் தேர்ந்தெடுக்கலாம்.',
    },
    "language.chat.title": {
        "English": "Chat Response Language",
        "Hindi": "चैट जवाब की भाषा",
        "Bengali": 'চ্যাটে উত্তরের ভাষা',
        "Tamil": 'அரட்டைக்கான பதில் மொழி',
    },
    "language.chat.description": {
        "English": "Choose the language SYNA should use for Chat replies.",
        "Hindi": "चुनें कि चैट में SYNA किस भाषा में जवाब दे।",
        "Bengali": 'চ্যাটে সাইনা কোন ভাষায় উত্তর দেবে, তা বেছে নিন।',
        "Tamil": 'அரட்டையில் சைனா எந்த மொழியில் பதிலளிக்க வேண்டும் என்பதைத் தேர்ந்தெடுக்கவும்.',
    },
    "language.chat.note": {
        "English": "SYNA will respond in your selected language, even when you write or speak in another language.",
        "Hindi": "आप किसी भी भाषा में लिखें या बोलें, SYNA आपके द्वारा चुनी गई भाषा में ही जवाब देगा।",
        "Bengali": 'আপনি অন্য ভাষায় লিখলেও বা বললেও, সাইনা আপনার বেছে নেওয়া ভাষাতেই উত্তর দেবে।',
        "Tamil": 'நீங்கள் வேறு மொழியில் எழுதினாலும் பேசினாலும், சைனா நீங்கள் தேர்ந்தெடுத்த மொழியிலேயே பதிலளிக்கும்.',
    },
    "language.voice.title": {
        "English": "Voice & Live Response Language",
        "Hindi": "वॉइस और लाइव जवाब की भाषा",
        "Bengali": 'কণ্ঠস্বর ও লাইভ মোডে উত্তরের ভাষা',
        "Tamil": 'குரல் மற்றும் நேரலைப் பதில்களின் மொழி',
    },
    "language.voice.description": {
        "English": "Choose the response language shared by Voice and Live modes.",
        "Hindi": "वॉइस और लाइव मोड के लिए एक साझा जवाब की भाषा चुनें।",
        "Bengali": 'কণ্ঠস্বর ও লাইভ—দুই মোডেই যে ভাষায় উত্তর দেওয়া হবে, তা বেছে নিন।',
        "Tamil": 'குரல் மற்றும் நேரலை ஆகிய இரு முறைகளிலும் பயன்படுத்த வேண்டிய பதில் மொழியைத் தேர்ந்தெடுக்கவும்.',
    },
    "language.voice.note": {
        "English": "Controls the response language in both Voice and Live modes. Mixed allows natural combinations of Hindi, Bengali, English and Tamil. This preference does not change Chat responses.",
        "Hindi": "यह वॉइस और लाइव, दोनों मोड में जवाब की भाषा नियंत्रित करता है। मिश्रित विकल्प में हिंदी, बंगाली, अंग्रेज़ी और तमिल स्वाभाविक रूप से मिलाए जा सकते हैं। इससे चैट के जवाब की भाषा नहीं बदलेगी।",
        "Bengali": 'এই পছন্দ কণ্ঠস্বর ও লাইভ—দুই মোডের উত্তরের ভাষা নিয়ন্ত্রণ করবে। ‘মিশ্র’ বেছে নিলে বাংলা, হিন্দি, ইংরেজি ও তামিল স্বাভাবিকভাবে মিশিয়ে ব্যবহার করা যাবে। এতে চ্যাটের উত্তরের ভাষা বদলাবে না।',
        "Tamil": 'இந்த விருப்பம் குரல் மற்றும் நேரலை ஆகிய இரு முறைகளின் பதில் மொழியையும் கட்டுப்படுத்தும். ‘கலப்பு’ என்பதைத் தேர்ந்தெடுத்தால் இந்தி, வங்காளம், ஆங்கிலம் மற்றும் தமிழ் ஆகிய மொழிகளை இயல்பாகக் கலந்து பயன்படுத்தலாம். இதனால் அரட்டை பதில்களின் மொழி மாறாது.',
    },
    "language.system.hint": {
        "English": "Chat and Voice languages can be set separately.",
        "Hindi": "चैट और वॉइस की भाषा अलग से चुनी जा सकती है।",
        "Bengali": 'চ্যাট ও কণ্ঠস্বরের ভাষা আলাদাভাবে বেছে নিতে পারবেন।',
        "Tamil": 'அரட்டை மற்றும் குரல் மொழிகளைத் தனித்தனியாகத் தேர்ந்தெடுக்கலாம்.',
    },
    "language.chat.hint": {
        "English": "Replies use this language, even when your input is in another language.",
        "Hindi": "आपकी इनपुट भाषा अलग होने पर भी जवाब इसी भाषा में मिलेगा।",
        "Bengali": 'অন্য ভাষায় লিখলেও, উত্তর এই ভাষাতেই পাবেন।',
        "Tamil": 'நீங்கள் வேறு மொழியில் எழுதினாலும், பதில் இந்த மொழியிலேயே வரும்.',
    },
    "language.voice.hint": {
        "English": "Mixed allows Hindi, Bengali, English and Tamil in Voice and Live replies.",
        "Hindi": "मिश्रित विकल्प में वॉइस और लाइव जवाबों में हिंदी, बंगाली, अंग्रेज़ी और तमिल मिल सकेंगे।",
        "Bengali": '‘মিশ্র’ বেছে নিলে বাংলা, হিন্দি, ইংরেজি ও তামিল একসঙ্গে ব্যবহার করা যাবে।',
        "Tamil": '‘கலப்பு’ என்பதைத் தேர்ந்தெடுத்தால் குரல் மற்றும் நேரலைப் பதில்களில் இந்தி, வங்காளம், ஆங்கிலம், தமிழ் ஆகியவற்றைக் கலக்கிப் பயன்படுத்தலாம்.',
    },
    "language.future.ai_note": {
        "English": "AI, speech recognition and voice output are not connected yet. These preferences will be available to those components when they are integrated.",
        "Hindi": "AI, स्पीच रिकग्निशन और वॉइस आउटपुट अभी जुड़े नहीं हैं। इंटीग्रेशन पूरा होने पर ये प्राथमिकताएँ उन मॉड्यूल्स को उपलब्ध होंगी।",
        "Bengali": 'কৃত্রিম বুদ্ধিমত্তা, কথা শনাক্তকরণ ও কণ্ঠস্বর তৈরি করার ব্যবস্থা এখনও যুক্ত করা হয়নি। পরে এই সুবিধাগুলো যুক্ত হলে এখানে বেছে নেওয়া ভাষা ব্যবহার করা হবে।',
        "Tamil": 'செயற்கை நுண்ணறிவு, பேச்சை அடையாளம் காணுதல் மற்றும் குரல் வெளியீடு ஆகியவை இன்னும் இணைக்கப்படவில்லை. அவை இணைக்கப்பட்ட பிறகு, இங்கே தேர்ந்தெடுத்த மொழி விருப்பங்கள் பயன்படுத்தப்படும்.',
    },
    "language.option.english": {
        "English": "English",
        "Hindi": "अंग्रेज़ी",
        "Bengali": 'ইংরেজি',
        "Tamil": 'ஆங்கிலம்',
    },
    "language.option.hindi": {
        "English": "Hindi",
        "Hindi": "हिन्दी",
        "Bengali": 'হিন্দি',
        "Tamil": 'இந்தி',
    },
    "language.option.bengali": {
        "English": "Bengali",
        "Hindi": "बंगाली",
        "Bengali": 'বাংলা',
        "Tamil": 'வங்காளம்',
    },
    "language.option.tamil": {
        "English": "Tamil",
        "Hindi": "तमिल",
        "Bengali": 'তামিল',
        "Tamil": 'தமிழ்',
    },
    "language.option.mixed": {
        "English": "Mixed",
        "Hindi": "मिश्रित",
        "Bengali": 'মিশ্র',
        "Tamil": 'கலப்பு',
    },

    # Chat UI strings only. User-written messages and assistant responses are
    # never rewritten by this manager.
    "chat.empty.greeting": {
        "English": "Hello, Sagar",
        "Hindi": "नमस्ते, सागर",
        "Bengali": 'নমস্কার, সাগর',
        "Tamil": 'வணக்கம், சாகர்',
    },
    "chat.input.placeholder": {
        "English": "Ask Syna Anything...",
        "Hindi": "Syna से कुछ भी पूछें...",
        "Bengali": 'সাইনাকে যেকোনো কিছু জিজ্ঞেস করুন...',
        "Tamil": 'சைனாவிடம் எதையும் கேளுங்கள்...',
    },
}


class LocalizationManager:
    """Resolve UI strings from the single persisted System Language setting."""

    def __init__(self, settings_manager):
        if settings_manager is None:
            raise ValueError("LocalizationManager requires SettingsManager.")

        self.settings_manager = settings_manager
        self._lock = RLock()
        self._subscribers: list[Callable[[str], None]] = []
        self._disposed = False
        self._language = self._read_system_language()
        self._font_dir = Path(__file__).resolve().parents[1] / "assets" / "fonts"
        self._font_paths: dict[str, str] = {}
        self._bold_font_paths: dict[str, str] = {}
        self._font_aliases: dict[str, str] = {}
        self._font_warnings: set[str] = set()

        for language, filename in _FONT_FILES.items():
            path = self._font_dir / filename
            if path.is_file():
                self._font_paths[language] = str(path)
            else:
                self._font_warnings.add(filename)

        for language, filename in _FONT_BOLD_FILES.items():
            path = self._font_dir / filename
            if path.is_file():
                self._bold_font_paths[language] = str(path)
            else:
                self._font_warnings.add(filename)

        # Register each available script font as a family alias so Label.bold
        # can resolve the matching bold file. Do not import Kivy's text provider
        # when no optional font asset exists (e.g. storage-only unit tests).
        if self._font_paths:
            try:
                from kivy.core.text import LabelBase

                for language, regular_path in self._font_paths.items():
                    alias = f"SYNA_{language}_UI"
                    LabelBase.register(
                        alias,
                        regular_path,
                        fn_bold=self._bold_font_paths.get(language),
                    )
                    self._font_aliases[language] = alias
            except Exception:
                log.exception("Could not register optional SYNA Indic fonts.")

        if self._font_warnings:
            log.info(
                "Optional Indic UI fonts not found under %s: %s",
                self._font_dir,
                ", ".join(sorted(self._font_warnings)),
            )

    def _read_system_language(self) -> str:
        getter = getattr(self.settings_manager, "get_system_language", None)
        value = getter() if callable(getter) else self.settings_manager.get("system_language", "English")
        return value if value in SUPPORTED_SYSTEM_LANGUAGES else "English"

    @property
    def language(self) -> str:
        with self._lock:
            return self._language

    def get(self, key: str, language: str | None = None) -> str:
        """Return a translated value; missing keys/languages fall back to English."""
        selected_language = language or self.language
        if selected_language not in SUPPORTED_SYSTEM_LANGUAGES:
            selected_language = "English"

        translations = TRANSLATIONS.get(key)
        if translations is None:
            log.debug("Missing localization key: %s", key)
            return key

        return translations.get(
            selected_language,
            translations.get("English", key),
        )

    def subscribe(self, callback: Callable[[str], None], *, notify: bool = False) -> None:
        if not callable(callback):
            raise TypeError("Localization subscriber must be callable.")

        with self._lock:
            if self._disposed:
                return
            if callback not in self._subscribers:
                self._subscribers.append(callback)
            language = self._language

        if notify:
            callback(language)

    def unsubscribe(self, callback: Callable[[str], None]) -> None:
        with self._lock:
            if callback in self._subscribers:
                self._subscribers.remove(callback)

    def refresh(self) -> bool:
        """Refresh active language after SettingsManager.save() succeeds."""
        new_language = self._read_system_language()

        with self._lock:
            if self._disposed or new_language == self._language:
                return False
            self._language = new_language
            subscribers = tuple(self._subscribers)

        for callback in subscribers:
            try:
                callback(new_language)
            except Exception:
                log.exception("Localization subscriber failed: %r", callback)

        return True

    def font_name_for_language(self, language: str | None = None, *, bold: bool = False) -> str:
        """Return a registered font alias for the active script, else Roboto."""
        selected = language or self.language
        return self._font_aliases.get(selected, "Roboto")

    def font_name_for_text(self, text: str, *, bold: bool = False) -> str:
        """Choose a font for the first Indic script found in a message."""
        for character in text or "":
            codepoint = ord(character)
            if 0x0900 <= codepoint <= 0x097F:
                return self.font_name_for_language("Hindi", bold=bold)
            if 0x0980 <= codepoint <= 0x09FF:
                return self.font_name_for_language("Bengali", bold=bold)
            if 0x0B80 <= codepoint <= 0x0BFF:
                return self.font_name_for_language("Tamil", bold=bold)
        return "Roboto"

    def font_asset_status(self) -> dict[str, object]:
        """Return actual font asset availability; does not claim glyph rendering."""
        return {
            "directory": str(self._font_dir),
            "installed": dict(self._font_paths),
            "registered_aliases": dict(self._font_aliases),
            "missing": sorted(self._font_warnings),
        }

    def dispose(self) -> None:
        with self._lock:
            self._disposed = True
            self._subscribers.clear()
