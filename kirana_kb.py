"""
Kural AI — Proprietary Kirana Domain Knowledge Base (Chennai + North India)
Contains SKU aliases, 4-digit HSN/GST slabs (GSTR-1 Table 12 B2C),
regional fractional units, UPI Soundbox echo filters, and regional festival nudges.
"""

import re
from typing import Dict, List, Optional

SKUS: List[Dict] = [
    # --- 0% GST: Fresh & Unbranded Loose Essentials ---
    {
        "sku_id": "MILK_AAVIN_GRN",
        "name": "Aavin Green Milk (500ml)",
        "tamil_name": "ஆவின் பச்சை பால்",
        "hindi_name": "आविन ग्रीन दूध",
        "aliases": ["aavin green", "pachai paal", "pacha paal", "green milk", "aavin", "paal", "milk packet", "milk", "doodh"],
        "hsn": "0401", "uqc": "PCS", "gst_rate": 0.0, "default_price": 24.0,
        "stock_qty": 18, "reorder_level": 6, "brand_group": "milk",
    },
    {
        "sku_id": "MILK_AAVIN_BLU",
        "name": "Aavin Blue Milk (500ml)",
        "tamil_name": "ஆவின் நீல பால்",
        "hindi_name": "आविन ब्लू दूध",
        "aliases": ["aavin blue", "neelam paal", "blue milk"],
        "hsn": "0401", "uqc": "PCS", "gst_rate": 0.0, "default_price": 22.0,
        "stock_qty": 14, "reorder_level": 5, "brand_group": "milk",
    },
    {
        "sku_id": "MILK_HATSUN",
        "name": "Hatsun Full Cream Milk (500ml)",
        "tamil_name": "ஹட்சன் பால்",
        "hindi_name": "हटसन दूध",
        "aliases": ["hatsun", "hatsun milk", "hatsun paal", "arokya"],
        "hsn": "0401", "uqc": "PCS", "gst_rate": 0.0, "default_price": 30.0,
        "stock_qty": 12, "reorder_level": 4, "brand_group": "milk",
    },
    {
        "sku_id": "CURD_500",
        "name": "Curd Packet (500ml)",
        "tamil_name": "தயிர் பாக்கெட்",
        "hindi_name": "दही पैकेट",
        "aliases": ["curd", "thayir", "tayir", "dahi", "curd packet", "thayir packet"],
        "hsn": "0403", "uqc": "PCS", "gst_rate": 0.0, "default_price": 20.0,
        "stock_qty": 15, "reorder_level": 5, "brand_group": "curd",
    },
    {
        "sku_id": "EGG_SINGLE",
        "name": "Eggs (Loose)",
        "tamil_name": "முட்டை",
        "hindi_name": "अंडा",
        "aliases": ["egg", "eggs", "muttai", "mutta", "anda", "ande", "tray eggs"],
        "hsn": "0407", "uqc": "PCS", "gst_rate": 0.0, "default_price": 7.0,
        "stock_qty": 90, "reorder_level": 24, "brand_group": "eggs",
    },
    {
        "sku_id": "TOOR_DAL_LOOSE",
        "name": "Toor Dal (Loose)",
        "tamil_name": "துவரம் பருப்பு",
        "hindi_name": "तूर दाल",
        "aliases": ["toor dal", "tur dal", "thuvaram paruppu", "paruppu", "arhar dal", "dal"],
        "hsn": "0713", "uqc": "KGS", "gst_rate": 0.0, "default_price": 150.0,
        "stock_qty": 25.0, "reorder_level": 5.0, "brand_group": "dal",
    },
    {
        "sku_id": "RICE_PONNI_LOOSE",
        "name": "Ponni Rice (Loose)",
        "tamil_name": "பொன்னி அரிசி",
        "hindi_name": "चावल (खुला)",
        "aliases": ["rice", "ponni rice", "ponni arisi", "arisi", "pachai arisi", "chawal"],
        "hsn": "1006", "uqc": "KGS", "gst_rate": 0.0, "default_price": 70.0,
        "stock_qty": 40.0, "reorder_level": 10.0, "brand_group": "rice",
    },
    {
        "sku_id": "AATA_LOOSE",
        "name": "Wheat Flour / Aata (Loose)",
        "tamil_name": "கோதுமை மாவு",
        "hindi_name": "आटा",
        "aliases": ["aata", "atta", "wheat flour", "godhumai maavu", "maavu"],
        "hsn": "1101", "uqc": "KGS", "gst_rate": 0.0, "default_price": 48.0,
        "stock_qty": 30.0, "reorder_level": 8.0, "brand_group": "flour",
    },
    {
        "sku_id": "ONION_LOOSE",
        "name": "Onion (Loose)",
        "tamil_name": "வெங்காயம்",
        "hindi_name": "प्याज",
        "aliases": ["onion", "vengayam", "pyaaz", "pyaz", "kanda"],
        "hsn": "0703", "uqc": "KGS", "gst_rate": 0.0, "default_price": 40.0,
        "stock_qty": 20.0, "reorder_level": 5.0, "brand_group": "veg",
    },
    {
        "sku_id": "POTATO_LOOSE",
        "name": "Potato (Loose)",
        "tamil_name": "உருளைக்கிழங்கு",
        "hindi_name": "आलू",
        "aliases": ["potato", "urulaikizhangu", "aloo", "alu"],
        "hsn": "0701", "uqc": "KGS", "gst_rate": 0.0, "default_price": 36.0,
        "stock_qty": 20.0, "reorder_level": 5.0, "brand_group": "veg",
    },
    {
        "sku_id": "JAGGERY_LOOSE",
        "name": "Jaggery / Vellam (Loose)",
        "tamil_name": "வெல்லம்",
        "hindi_name": "गुड़",
        "aliases": ["jaggery", "vellam", "gud", "gur"],
        "hsn": "1701", "uqc": "KGS", "gst_rate": 0.0, "default_price": 80.0,
        "stock_qty": 10.0, "reorder_level": 3.0, "brand_group": "sweetener",
    },
    # --- 5% GST: Packaged Oils, Sugar, Tea, Coffee, Branded Staples ---
    {
        "sku_id": "OIL_NALLENNAI",
        "name": "Idhayam Nallennai / Sesame Oil (500ml)",
        "tamil_name": "இதயம் நல்லெண்ணெய்",
        "hindi_name": "तिल का तेल (500ml)",
        "aliases": ["nallennai", "nalla ennai", "sesame oil", "til ka tel", "deepam oil", "lamp oil", "idhayam"],
        "hsn": "1515", "uqc": "PCS", "gst_rate": 5.0, "default_price": 210.0,
        "stock_qty": 4, "reorder_level": 5, "brand_group": "oil",
    },
    {
        "sku_id": "OIL_SUNFLOWER",
        "name": "Gold Winner Sunflower Oil (1L)",
        "tamil_name": "கோல்ட் வின்னர் எண்ணெய்",
        "hindi_name": "सनफ्लावर तेल (1L)",
        "aliases": ["sunflower oil", "gold winner", "cooking oil", "refined oil", "ennai", "tel"],
        "hsn": "1512", "uqc": "PCS", "gst_rate": 5.0, "default_price": 145.0,
        "stock_qty": 12, "reorder_level": 4, "brand_group": "oil",
    },
    {
        "sku_id": "SUGAR_PACK",
        "name": "Sugar (1kg Pack)",
        "tamil_name": "சர்க்கரை (1 கிலோ)",
        "hindi_name": "चीनी (1 किलो)",
        "aliases": ["sugar", "sarkarai", "cheeni", "chini"],
        "hsn": "1701", "uqc": "KGS", "gst_rate": 5.0, "default_price": 46.0,
        "stock_qty": 22.0, "reorder_level": 6.0, "brand_group": "sweetener",
    },
    {
        "sku_id": "TEA_PACK",
        "name": "3 Roses Tea Powder (250g)",
        "tamil_name": "த்ரீ ரோசஸ் டீ தூள்",
        "hindi_name": "चाय पत्ती (250g)",
        "aliases": ["tea", "tea powder", "three roses", "3 roses", "chai patti", "chai"],
        "hsn": "0902", "uqc": "PCS", "gst_rate": 5.0, "default_price": 165.0,
        "stock_qty": 9, "reorder_level": 3, "brand_group": "beverage",
    },
    {
        "sku_id": "COFFEE_PACK",
        "name": "Bru Instant Coffee (100g)",
        "tamil_name": "ப்ரூ காபி தூள்",
        "hindi_name": "ब्रू कॉफी",
        "aliases": ["coffee", "bru", "sunrise", "coffee powder"],
        "hsn": "2101", "uqc": "PCS", "gst_rate": 5.0, "default_price": 190.0,
        "stock_qty": 7, "reorder_level": 3, "brand_group": "beverage",
    },
    {
        "sku_id": "AATA_BRANDED",
        "name": "Aashirvaad Aata (5kg)",
        "tamil_name": "ஆசீர்வாத் ஆட்டா (5 கிலோ)",
        "hindi_name": "आशीर्वाद आटा (5 किलो)",
        "aliases": ["aashirvaad", "ashirvad", "aashirvaad aata", "branded aata"],
        "hsn": "1101", "uqc": "PCS", "gst_rate": 5.0, "default_price": 245.0,
        "stock_qty": 6, "reorder_level": 2, "brand_group": "flour",
    },
    # --- 12% GST: Ghee, Packaged Snacks / Noodles ---
    {
        "sku_id": "GHEE_PACK",
        "name": "Aavin Ghee (200ml)",
        "tamil_name": "ஆவின் நெய்",
        "hindi_name": "घी (200ml)",
        "aliases": ["ghee", "nei", "ney", "aavin ghee"],
        "hsn": "0405", "uqc": "PCS", "gst_rate": 12.0, "default_price": 140.0,
        "stock_qty": 8, "reorder_level": 3, "brand_group": "dairy",
    },
    {
        "sku_id": "NOODLES_MAGGI",
        "name": "Maggi Noodles Pack",
        "tamil_name": "மேகி நூடுல்ஸ்",
        "hindi_name": "मैगी नूडल्स",
        "aliases": ["maggi", "maggie", "noodles"],
        "hsn": "1902", "uqc": "PCS", "gst_rate": 12.0, "default_price": 15.0,
        "stock_qty": 30, "reorder_level": 8, "brand_group": "snacks",
    },
    # --- 18% GST: Biscuits, Soaps, Detergents, Toothpaste ---
    {
        "sku_id": "BISCUIT_MARIE",
        "name": "Britannia Marie Gold Biscuit",
        "tamil_name": "மேரி கோல்ட் பிஸ்கட்",
        "hindi_name": "मैरी गोल्ड बिस्किट",
        "aliases": ["marie", "marie gold", "biscuit", "parle g", "good day", "britannia"],
        "hsn": "1905", "uqc": "PCS", "gst_rate": 18.0, "default_price": 30.0,
        "stock_qty": 24, "reorder_level": 6, "brand_group": "biscuit",
    },
    {
        "sku_id": "SOAP_HAMAM",
        "name": "Hamam / Lifebuoy Soap",
        "tamil_name": "ஹமாம் சோப்பு",
        "hindi_name": "नहाने का साबुन",
        "aliases": ["soap", "hamam", "lifebuoy", "sabun", "soppu"],
        "hsn": "3401", "uqc": "PCS", "gst_rate": 18.0, "default_price": 38.0,
        "stock_qty": 16, "reorder_level": 5, "brand_group": "personal_care",
    },
    {
        "sku_id": "DETERGENT_SURF",
        "name": "Surf Excel Detergent (500g)",
        "tamil_name": "சர்ஃப் எக்செல்",
        "hindi_name": "सर्फ एक्सेल",
        "aliases": ["surf", "surf excel", "rin", "detergent", "washing powder"],
        "hsn": "3402", "uqc": "PCS", "gst_rate": 18.0, "default_price": 72.0,
        "stock_qty": 10, "reorder_level": 3, "brand_group": "home_care",
    },
    {
        "sku_id": "PASTE_COLGATE",
        "name": "Colgate Toothpaste (100g)",
        "tamil_name": "கோல்கேட் பேஸ்ட்",
        "hindi_name": "कोलगेट टूथपेस्ट",
        "aliases": ["colgate", "paste", "toothpaste"],
        "hsn": "3306", "uqc": "PCS", "gst_rate": 18.0, "default_price": 65.0,
        "stock_qty": 11, "reorder_level": 3, "brand_group": "personal_care",
    },
    {
        "sku_id": "MISC_ITEM",
        "name": "General Kirana Item",
        "tamil_name": "மளிகை பொருள்",
        "hindi_name": "किराना सामान",
        "aliases": ["misc", "general", "kirana", "samaan", "porul"],
        "hsn": "2106", "uqc": "PCS", "gst_rate": 5.0, "default_price": 50.0,
        "stock_qty": 999, "reorder_level": 0, "brand_group": "misc",
    },
]

# Reference customer list across Chennai & North India
SEED_CUSTOMERS: List[Dict] = [
    {"name": "Lakshmi", "phone": "+919840100101", "balance": -40.0, "language": "ta-IN", "notes": "Shop owes ₹40 for 2kg old paper"},
    {"name": "Ramesh", "phone": "+919840100102", "balance": 240.0, "language": "ta-IN", "notes": "Regular morning milk customer"},
    {"name": "Anamika", "phone": "+919811200201", "balance": 320.0, "language": "hi-IN", "notes": "Monthly grocery udhaar"},
    {"name": "Karthik (2nd Street)", "phone": "+919840100103", "balance": 450.0, "language": "ta-IN", "notes": "2nd Street apartment"},
    {"name": "Auto Karthik", "phone": "+919840100104", "balance": 120.0, "language": "ta-IN", "notes": "Auto stand near corner"},
    {"name": "Suresh", "phone": "+919811200202", "balance": 0.0, "language": "hi-IN", "notes": "Usually pays cash/UPI"},
]

# Regional fractional units (Tamil + Hindi)
FRACTIONAL_UNITS: Dict[str, float] = {
    "kaal kilo": 0.25, "kal kilo": 0.25, "paav": 0.25, "pav": 0.25, "dhai sau gram": 0.25, "250g": 0.25, "250 gram": 0.25,
    "ara kilo": 0.5, "arai kilo": 0.5, "aadha kilo": 0.5, "adha kilo": 0.5, "half kilo": 0.5, "half kg": 0.5, "500g": 0.5, "500 gram": 0.5,
    "mukkal kilo": 0.75, "paune kilo": 0.75, "750g": 0.75,
    "sawa kilo": 1.25, "dedh kilo": 1.5, "dhai kilo": 2.5,
}

# Multilingual UPI Soundbox echo patterns (to prevent double-counting)
UPI_ECHO_PATTERNS: List[str] = [
    r"paytm[\s\-]*(il|par|mein|me).*(perappattadhu|prapt|received)",
    r"received\s+on\s+(google\s*pay|gpay|paytm|phonepe|bharatpe)",
    r"(google\s*pay|gpay|phonepe|bharatpe)\s*(par|mein|il).*(prapt|perappattadhu|received)",
    r"(google\s*pay|gpay|phonepe|bharatpe)\s+.*received",
    r"rupees?\s+received\s+on",
    r"roobai\s+perappattadhu",
    r"rupay\s+prapt\s+hue",
    r"ரூபாய்\s*பெறப்பட்டது",
    r"பெறப்பட்டது",
    r"रुपये?\s*प्राप्त\s*हुए",
    r"प्राप्त\s*हुए",
]

# Loud background supplier / wholesale phone call indicators
WHOLESALE_PHONE_PATTERNS: List[str] = [
    r"\b\d+\s*(petti|carton|box|boxes|basta|gunny)\b",
    r"\b\d+\s*(laksh|laksham|lakh|lakhs)\b",
    r"\b(distributor|wholesaler|godown|agency|stockist)\b",
    r"\b(sollunga\s+anna|hello\s+sir|order\s+anupichinga)\b",
]

# Generic native packaging/unit words excluded from single-word script matching
_GENERIC_SCRIPT_WORDS = {
    "பாக்கெட்", "கிலோ", "தூள்", "பொருள்", "மளிகை",
    "पैकेट", "किलो", "का", "के", "पत्ती", "सामान", "किराना",
    "(500ml)", "(1l)", "(250g)", "(100g)", "(200ml)", "(500g)", "(खुला)", "(1", "(5",
}

# Deterministic Regional Festival & Weather Demand Nudges (v1 rule-based; Phase 2 -> SQLite time-series ML)
REGIONAL_FESTIVAL_NUDGES: Dict[str, Dict[str, str]] = {
    "ta-IN": {
        "native": "🪔 மண்டல பண்டிகை எச்சரிக்கை (தமிழ்நாடு): மார்கழி (டிச 16) மற்றும் பொங்கல் (ஜன 15) வருகிறது — நல்லெண்ணெய், பச்சரிசி, வெல்லம், நெய் ஸ்டாக் சரிபார்க்கவும்.",
        "en": "Tamil Nadu season alert: Margazhi (Dec 16) & Pongal (Jan 15) ahead — stock up sesame oil (nallennai), raw rice (pachai arisi), jaggery & ghee.",
        "rainy_native": "🌧️ வானிலை எச்சரிக்கை: இன்று மழை — மாலை டீ தூள், பால் பாக்கெட், மேகி, பிஸ்கட் ஸ்டாக் தயாராக வைக்கவும்.",
    },
    "hi-IN": {
        "native": "🪔 क्षेत्रीय सीज़न अलर्ट (उत्तर भारत): सर्दी और लोहड़ी / मकर संक्रांति (14–15 जन) आ रही है — तिल, गुड़, आटा, चाय पत्ती और घी का स्टॉक बढ़ाएं।",
        "en": "North India season alert: Winter & Lohri / Makar Sankranti (Jan 14–15) ahead — stock up sesame (til), jaggery (gur), aata, tea & ghee.",
        "rainy_native": "🌧️ मौसम अलर्ट: आज बारिश है — शाम को चाय पत्ती, दूध, मैगी और बिस्किट की मांग बढ़ सकती है।",
    },
    "te-IN": {
        "native": "🪔 ప్రాంతీయ పండుగ అలర్ట్ (తెలుగు): మకర సంక్రాంతి (జన 15) వస్తోంది — బెల్లం, నువ్వులు, కొత్త బియ్యం, నెయ్యి స్టాక్ పెంచండి.",
        "en": "AP/Telangana season alert: Makara Sankranti (Jan 15) ahead — stock up jaggery (bellam), sesame (nuvvulu), rice & ghee.",
        "rainy_native": "🌧️ వాతావరణ అలర్ట్: ఈరోజు వర్షం — సాయంత్రం టీ పొడి, పాలు, మ్యాగీ, బిస్కెట్లు స్టాక్ సిద్ధంగా ఉంచండి.",
    },
    "kn-IN": {
        "native": "🪔 ಪ್ರಾದೇಶಿಕ ಹಬ್ಬದ ಎಚ್ಚರಿಕೆ (ಕರ್ನಾಟಕ): ಮಕರ ಸಂಕ್ರಾಂತಿ (ಜನ 15) ಬರುತ್ತಿದೆ — ಎಳ್ಳು-ಬೆಲ್ಲ, ತುಪ್ಪ, ಅಕ್ಕಿ ಸ್ಟಾಕ್ ಪರಿಶೀಲಿಸಿ.",
        "en": "Karnataka season alert: Makara Sankranti (Jan 15) ahead — stock up ellu-bella (sesame & jaggery), ghee & rice.",
        "rainy_native": "🌧️ ಹವಾಮಾನ ಎಚ್ಚರಿಕೆ: ಇಂದು ಮಳೆ — ಸಂಜೆ ಚಹಾ ಪುಡಿ, ಹಾಲು, ಮ್ಯಾಗಿ, ಬಿಸ್ಕೆಟ್ ಸ್ಟಾಕ್ ಸಿದ್ಧವಿಡಿ.",
    },
    "mr-IN": {
        "native": "🪔 प्रादेशिक सण अलर्ट (महाराष्ट्र): मकर संक्रांत (15 जाने) जवळ येत आहे — तीळ, गूळ, तूप आणि पोह्यांचा स्टॉक वाढवा.",
        "en": "Maharashtra season alert: Makar Sankranti (Jan 15) ahead — stock up til-gul (sesame & jaggery), ghee & poha.",
        "rainy_native": "🌧️ हवामान अलर्ट: आज पाऊस आहे — संध्याकाळी चहा पावडर, दूध, मॅगी, बिस्किटांचा स्टॉक तयार ठेवा.",
    },
    "ml-IN": {
        "native": "🪔 പ്രാദേശിക സീസൺ അലർട്ട് (കേരളം): മകരവിളക്ക് സീസൺ (ജനു 14–15) — നല്ലെണ്ണ, ശർക്കര, നെയ്യ്, അരി സ്റ്റോക്ക് ഉറപ്പാക്കുക.",
        "en": "Kerala season alert: Makaravilakku season (Jan 14–15) ahead — stock up sesame oil, jaggery (sharkkara), ghee & rice.",
        "rainy_native": "🌧️ കാലാവസ്ഥാ മുന്നറിയിപ്പ്: ഇന്ന് മഴയാണ് — വൈകുന്നേരം ചായപ്പൊടി, പാൽ, മാഗി, ബിസ്ക്കറ്റ് സ്റ്റോക്ക് കരുതുക.",
    },
    "en-IN": {
        "native": "🪔 Regional Season Alert: Winter & Pongal / Makar Sankranti (Jan 14–15) ahead — review sesame oil, jaggery, ghee, rice & tea stock.",
        "en": "Regional season alert: Winter & Pongal / Makar Sankranti (Jan 14–15) ahead — stock up sesame oil, jaggery, ghee, rice & tea.",
        "rainy_native": "🌧️ Weather Alert: Rainy day — keep extra milk packets, tea powder, Maggi & biscuits ready for evening rush.",
    },
}


def find_sku(text: str) -> Optional[Dict]:
    """Match the best SKU from Tamil/Tanglish/Hindi/English text (including native script)."""
    lowered = text.lower()
    best_match = None
    best_len = 0
    for sku in SKUS:
        if sku["sku_id"] == "MISC_ITEM":
            continue
        candidates = list(sku["aliases"])
        if sku.get("tamil_name"):
            tn = sku["tamil_name"].lower()
            candidates.append(tn)
            for w in tn.split():
                if len(w) >= 3 and w not in _GENERIC_SCRIPT_WORDS:
                    candidates.append(w)
        if sku.get("hindi_name"):
            hn = sku["hindi_name"].lower()
            candidates.append(hn)
            for w in hn.split():
                if len(w) >= 2 and w not in _GENERIC_SCRIPT_WORDS:
                    candidates.append(w)
        for alias in candidates:
            if alias and alias in lowered and len(alias) > best_len:
                best_match = sku
                best_len = len(alias)
    return best_match


def get_sku_by_id(sku_id: str) -> Dict:
    for sku in SKUS:
        if sku["sku_id"] == sku_id:
            return sku
    return SKUS[-1]  # MISC_ITEM fallback


def is_upi_soundbox_echo(text: str) -> bool:
    """Detect Paytm/GPay/PhonePe Soundbox announcements in Tamil, Hindi, or English."""
    lowered = text.lower()
    return any(re.search(pat, lowered) for pat in UPI_ECHO_PATTERNS)


def is_wholesale_phone_call(text: str) -> bool:
    """Detect loud nearby wholesale/supplier phone calls (e.g., '10 petti', '4 laksham')."""
    lowered = text.lower()
    return any(re.search(pat, lowered) for pat in WHOLESALE_PHONE_PATTERNS)


def get_sarvam_keyterms() -> List[str]:
    """Return up to 50 high-value local shop terms for Sarvam saaras:v4 Keyterm Prompting."""
    terms = [
        "Kural", "Aavin", "Hatsun", "Idhayam", "pachai paal", "neelam paal", "thayir",
        "nallennai", "muttai", "thuvaram paruppu", "ponni arisi", "vengayam", "vellam",
        "sarkarai", "kaal kilo", "ara kilo", "mukkal kilo", "udhaar", "kanakku",
        "dahi", "chawal", "aata", "toor dal", "paav", "aadha kilo", "dedh kilo",
        "GPay", "Paytm", "PhonePe", "UPI", "GSTR-1", "auditor", "old paper",
        "Lakshmi", "Ramesh", "Anamika", "Karthik", "Auto Karthik", "Suresh",
        "Marie Gold", "Maggi", "Gold Winner", "Aashirvaad", "Surf Excel", "Colgate",
    ]
    return terms[:50]


def get_active_festival_nudge(lang: str = "ta-IN", weather: str = "Normal") -> str:
    """Return a proactive regional demand nudge tailored to the shop's language/region and weather."""
    entry = REGIONAL_FESTIVAL_NUDGES.get(lang, REGIONAL_FESTIVAL_NUDGES["ta-IN"])
    if weather.lower() == "rainy":
        return entry["rainy_native"]
    return entry["native"]


def get_active_festival_nudge_en(lang: str = "ta-IN", weather: str = "Normal") -> str:
    """Return the English judge subtitle matching the selected region and weather."""
    if weather.lower() == "rainy":
        return "Rainy day alert: stock up milk packets, tea powder, Maggi & biscuits for evening rush."
    entry = REGIONAL_FESTIVAL_NUDGES.get(lang, REGIONAL_FESTIVAL_NUDGES["ta-IN"])
    return entry["en"]


def get_kb_prompt_summary() -> str:
    """Compact SKU + alias + unit reference injected into Vertex AI Gemini prompts."""
    lines = ["KNOWN SKUS (sku_id | name | aliases | default_price | gst%):"]
    for s in SKUS:
        if s["sku_id"] == "MISC_ITEM":
            continue
        aliases = ", ".join(s["aliases"][:5])
        lines.append(f"- {s['sku_id']} | {s['name']} | {aliases} | ₹{s['default_price']} | {int(s['gst_rate'])}%")
    lines.append("FRACTIONAL UNITS: kaal kilo / paav = 0.25kg; ara kilo / aadha kilo = 0.5kg; mukkal kilo = 0.75kg; dedh kilo = 1.5kg.")
    return "\n".join(lines)