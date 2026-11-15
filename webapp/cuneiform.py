#!/usr/bin/env python3
"""ATF transliteration to Unicode cuneiform, verified against the ORACC Sign List.

Every sign mapping comes from the OSL value map (scripts/osl_value_map.json),
itself derived from the ORACC Sign List (https://github.com/oracc/osl,
CC0). A sign is used only when exactly one distinct Unicode codepoint or
sequence carries that ATF value. Anything else (homophone with two distinct
signs, unmapped value, damaged or uncertain reading, fraction, unknown
number unit) falls back to the ATF transliteration and is flagged, never
guessed.

Numerals use the verified Unicode numeric signs (Unicode 18.0.0 NamesList,
confirmed with Python unicodedata):
  1 = ASH U+12038; 2-9 = TWO ASH U+12400 .. NINE ASH U+12407
  10 = U U+1230B; 20 = U U; 30 = U U U (repeated angle wedges)
  60 = ONE GESH2 U+12415; 3600 = ONE GESHU U+1241E
The brief's earlier codepoints U+12079-U+12081 for 1-9 and U+1200B for 10
are wrong: those are DISH, DU, DU OVER DU and AB TIMES ASH2. Do not use them.
The ITI determinative is U+12317 (UD TIMES U PLUS U PLUS U), confirmed by
the OSL value 'iti'.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VALUEMAP = ROOT / "scripts" / "osl_value_map.json"

ASH = "\U00012038"
ASH_N = {2: "\U00012400", 3: "\U00012401", 4: "\U00012402", 5: "\U00012403",
         6: "\U00012404", 7: "\U00012405", 8: "\U00012406", 9: "\U00012407"}
U_SIGN = "\U0001230B"
GESH2_N = {1: "\U00012415", 2: "\U00012416", 3: "\U00012417", 4: "\U00012418",
           5: "\U00012419", 6: "\U0001241A", 7: "\U0001241B", 8: "\U0001241C",
           9: "\U0001241D"}
GESHU_N = {1: "\U0001241E", 2: "\U0001241F", 3: "\U00012420", 4: "\U00012421",
           5: "\U00012422"}
# SHAR2 (3600): ONE SHAR2 is the sign SHAR2 itself (U+122B9); TWO through
# NINE SHAR2 are the numeric signs U+12423, U+12424, U+12426-U+1242B.
# (U+12425 is a variant form of THREE SHAR2, not used.) The GESHU series
# (U+1241E-U+12422) is 600-3000, NOT 3600: an earlier draft mapped szar2
# to GESHU, which rendered 3600 as 600. Verified against Unicode 18.0.0
# NamesList: U+122B9 CUNEIFORM SIGN SHAR2, U+12423 TWO SHAR2, and the
# cross-reference under U+12423 points to U+122B9 as ONE SHAR2.
SHAR2_N = {1: "\U000122B9", 2: "\U00012423", 3: "\U00012424", 4: "\U00012426",
           5: "\U00012427", 6: "\U00012428", 7: "\U00012429", 8: "\U0001242A",
           9: "\U0001242B"}

# Determinatives are markup in ATF, not sign values. The tablets write them
# as the sign itself: {d} is the AN sign, {ki} the KI sign, {munus} the SAL
# sign. Codepoints verified against the OSL value map (values 'an', 'ki',
# 'sal' each map to a single sign).
DET_SIGN = {"d": "\U0001202D", "ki": "\U000121A0", "munus": "\U000122A9"}

SUB = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def load_value_map():
    with open(VALUEMAP, encoding="utf-8") as f:
        return json.load(f)["values"]


def _code_to_str(code):
    """'U+12226' or 'SEQ:x12313.x1207A' to the actual string, or None when
    the code is not a single known sign (a SEQ part of 'X' means part of
    the compound sign is unidentified, so the whole sign is unconvertible)."""
    if code.startswith("SEQ:"):
        out = ""
        for part in code[4:].split("."):
            try:
                out += chr(int(part[1:], 16))
            except (ValueError, IndexError):
                return None
        return out
    try:
        return chr(int(code[2:], 16))
    except ValueError:
        return None


def sign_for(token, valmap):
    """ATF sign token (e.g. 'da3', 'gu7', 'sag11') to its cuneiform string,
    or None when the mapping is not exactly one distinct codepoint."""
    t = token.replace("sz", "š")
    m = re.match(r"^([a-zĝš]+?)(\d*)$", t)
    if not m:
        return None
    base, num = m.group(1), m.group(2)
    if num in ("", "1"):
        key = base
    else:
        key = base + num.translate(SUB)
    codes = valmap.get(key)
    if not codes or len(codes) != 1:
        return None
    return _code_to_str(codes[0])


def render_int(n):
    """Integer 1-59 as cuneiform numerals (tens as repeated U, ones as the
    ASH-series sign). Returns None outside 1-59."""
    if not isinstance(n, int) or n < 1 or n > 59:
        return None
    tens, ones = divmod(n, 10)
    out = U_SIGN * tens
    if ones == 1:
        out += ASH
    elif ones > 1:
        out += ASH_N[ones]
    return out


def render_number_token(count, unit):
    """One ATF (count, unit) pair to cuneiform, or None if not convertible."""
    if count < 1 or count > 9:
        return None
    if unit in ("disz", "asz"):
        return ASH if count == 1 else ASH_N[count]
    if unit == "u":
        return U_SIGN * count
    if unit == "gesz2":
        return GESH2_N[count]
    if unit == "szar2":
        return SHAR2_N[count]
    return None


NUM_RE = re.compile(r"(\d+)(?:/(\d+))?\(([a-z0-9]+)\)")
DET_RE = re.compile(r"\{(d|ki|munus)\}")
WORD_RE = re.compile(r"[a-z][a-z0-9\-\.šĝḫŋřž]*")


def convert_line(atf_text, valmap):
    """Convert one ATF content line to cuneiform.

    Returns (text, is_cuneiform). is_cuneiform is False when any token is
    ambiguous, unmapped, damaged, uncertain, a fraction, or an unknown
    number unit; then text is the ATF transliteration as stored.
    """
    t = atf_text.strip()
    if not t:
        return "", False
    # Damage, uncertainty, illegible signs, brackets, scribal marks: do not
    # convert. The ATF keeps these visible instead.
    if any(ch in t for ch in ("#", "?", "[", "]", "<", ">")):
        return t, False
    if re.search(r"(?<![a-z])x(?![a-z])", t):
        return t, False
    # Determinatives first, as separate tokens.
    det_signs = {}

    def det_sub(m):
        det_signs[m.group(0)] = DET_SIGN[m.group(1)]
        return " \u0001DET" + m.group(1) + "\u0001 "

    work = DET_RE.sub(det_sub, t)
    # Numbers: each (count, unit) pair must convert.
    def num_sub(m):
        if m.group(2) is not None:
            return "\u0001BAD\u0001"
        s = render_number_token(int(m.group(1)), m.group(3))
        if s is None:
            return "\u0001BAD\u0001"
        return " \u0001NUM\u0001" + s + "\u0001 "

    work = NUM_RE.sub(num_sub, work)
    if "\u0001BAD\u0001" in work:
        return t, False
    # Remaining words: split hyphenated sign sequences.
    out_words = []
    # Rebuild token by token, preserving word order. Split the working text
    # on whitespace; each chunk is a word, a DET marker, or a NUM marker.
    for chunk in work.split():
        if chunk.startswith("\u0001DET"):
            kind = chunk[len("\u0001DET"):-1]
            out_words.append(DET_SIGN[kind])
            continue
        if chunk.startswith("\u0001NUM\u0001"):
            out_words.append(chunk[len("\u0001NUM\u0001"):-1])
            continue
        # A chunk may mix a number marker and a word; handle by splitting.
        signs = []
        ok = True
        # Split chunk into hyphen-separated sign tokens, but keep any
        # embedded NUM markers (they sit as their own chunk after split).
        for part in chunk.split("-"):
            if not part:
                continue
            if part.startswith("\u0001NUM\u0001"):
                signs.append(part[len("\u0001NUM\u0001"):-1])
                continue
            if part.startswith("\u0001DET"):
                signs.append(DET_SIGN[part[len("\u0001DET"):-1]])
                continue
            s = sign_for(part, valmap)
            if s is None:
                ok = False
                break
            signs.append(s)
        if not ok:
            return t, False
        if signs:
            out_words.append("".join(signs))
    return " ".join(out_words), True


def to_roman(n):
    """Integer 1-30 as a Roman numeral."""
    table = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for value, sym in table:
        while n >= value:
            out += sym
            n -= value
    return out


# ---------------------------------------------------------------------------
# Verified month labels. Cuneiform spellings were derived sign by sign from
# the OSL value map and cross-checked against the CDLI list tablet P273834
# (Wilson 2008), whose JTF gives the sign values and indices for months
# 2-12. Every month name is written with the ITI determinative (U+12317),
# as the tablets write it. The divine determinative {d} is written before
# Inanna in month 6, as in the list tablet.
#
# Sign-by-sign (OSL sign name in brackets):
#  1 maš-da3-gu7 : MAŠ U+12226 + KAK U+12195 (value da3) + KA×GAR U+12165 (gu7)
#  2 gu4-si-su   : GUD U+1211E (gu4) + SI U+122DB + SU U+122E2
#  3 sig4-ga     : SIG4 U+122DE + GA U+120B5
#  4 šu-numun    : SHU U+122D7 + KUL U+121B0 (value numun)
#  5 izi-izi-gar : NE U+12248 (izi) + NE + GAR U+120FB
#  6 kin-inanna  : KIN U+121A5 + AN U+1202D (dingir) + MUŠ3 U+12239 (inanna)
#  7 du6-ku3     : LAGAR@g U+121EF (du6) + KU3 U+121AC
#  8 apin-du8-a  : APIN U+12033 + DUH U+12083 (du8) + A U+12000
#  9 gan-gan-e3  : GAN U+120F6 + GAN + UD U+12313 + DU U+1207A (e3 is the
#                  two-sign sequence UD.DU; the variant ed3 is LAGAR@g.DU)
# 10 ab-e3       : AB U+1200A + UD + DU
# 11 ziz-a       : ZIZ2 U+12369 (the CDLI index is ziz2, not ziz) + A
# 12 še-sag11-ku5: SHE U+122BA + KIN U+121A5 (value sag11) + TAR U+122FB (ku5)
#
# English glosses: months 1 and 12 are verified per the CDLI article
# (month 1 "Gazelle feast", month 12 "Harvest"; the list tablet glosses
# month 12 as "barley cutting"). Months 2-8 are glossed from the CDLI list
# tablet P273834. Months 9, 10 and 11 have NO verified English gloss: the
# list tablet leaves month 9 untranslated, month 10 is missing from it, and
# month 11's gloss breaks off at "emmer ...". Those three show
# transliteration plus cuneiform only, and are flagged here.
# ---------------------------------------------------------------------------
ITI = "\U00012317"
MONTH_LABELS = {
    1: {"trans": "maš-da₃-gu₇",
        "cun": ITI + "\U00012226\U00012195\U00012165",
        "gloss": "Gazelle feast", "gloss_ok": True},
    2: {"trans": "gu₄-si-su",
        "cun": ITI + "\U0001211E\U000122DB\U000122E2",
        "gloss": "the horned ox marches forth", "gloss_ok": True},
    3: {"trans": "sig₄-ga",
        "cun": ITI + "\U000122DE\U000120B5",
        "gloss": "the brick", "gloss_ok": True},
    4: {"trans": "šu-numun",
        "cun": ITI + "\U000122D7\U000121B0",
        "gloss": "to seed", "gloss_ok": True},
    5: {"trans": "izi-izi-gar",
        "cun": ITI + "\U00012248\U00012248\U000120FB",
        "gloss": "the lamps are lit", "gloss_ok": True},
    6: {"trans": "kin-inanna",
        "cun": ITI + "\U000121A5\U0001202D\U00012239",
        "gloss": "the work of Inanna", "gloss_ok": True},
    7: {"trans": "du₆-ku₃",
        "cun": ITI + "\U000121EF\U000121AC",
        "gloss": "the shining mound", "gloss_ok": True},
    8: {"trans": "apin-du₈-a",
        "cun": ITI + "\U00012033\U00012083\U00012000",
        "gloss": "the plow is released", "gloss_ok": True},
    9: {"trans": "gan-gan-e₃",
        "cun": ITI + "\U000120F6\U000120F6\U00012313\U0001207A",
        "gloss": None, "gloss_ok": False},
    10: {"trans": "ab-e₃",
         "cun": ITI + "\U0001200A\U00012313\U0001207A",
         "gloss": None, "gloss_ok": False},
    11: {"trans": "ziz-a",
         "cun": ITI + "\U00012369\U00012000",
         "gloss": None, "gloss_ok": False},
    12: {"trans": "še-sag₁₁-ku₅",
         "cun": ITI + "\U000122BA\U000121A5\U000122FB",
         "gloss": "Harvest", "gloss_ok": True},
}

# Regnal year headings: the king's name in cuneiform, as written in the
# tablets (most common ATF form), plus the year numeral. Sign by sign from
# the OSL value map. The full year-name formula is an event name, not a
# number, so it is not shown; the heading is the king's name plus the
# regnal year number, and the page says so.
#  Šulgi:     {d}šul-gi      = AN U+1202D + DUN U+12084 (šul) + GI U+12100
#  Amar-Suen: {d}amar-{d}suen = AN + AMAR U+1202B + AN + EN U+12097 + ZU U+1236A
#             (suen is the two-sign sequence EN.ZU)
#  Šū-Suen:   šu-{d}suen     = SHU U+122D7 + AN + EN + ZU
#  Ibbi-Suen: i-bi2-{d}suen  = I U+1213F + NE U+12248 (bi2) + AN + EN + ZU
KING_CUN = {
    "Šulgi": "\U0001202D\U00012084\U00012100",
    "Amar-Suen": "\U0001202D\U0001202B\U0001202D\U00012097\U0001236A",
    "Šū-Suen": "\U000122D7\U0001202D\U00012097\U0001236A",
    "Ibbi-Suen": "\U0001213F\U00012248\U0001202D\U00012097\U0001236A",
}
