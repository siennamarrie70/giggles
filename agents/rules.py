"""The channel's rules, on everything a story shows or says (moved out of agents/story.py on 2026-12-11, word for word,
when the stickman stories came; the stickman's own rules added at the end).

  - nothing explicit (a sexual habit is only ever implied, never named), no gore, weapons, self-harm or suicide, no real
    brands or companies (RULES);
  - children: nobody under fifteen is shown; a child can be spoken of, calmly (kids_allowed, kids_rule, under_fifteen);
    none at all in a story of lust or romance;
  - a high-school hero's story: school-age habits only (school_story, SCHOOL_NEVER);
  - the stickman stories (STICK_RULES, your plan of 2026-12-11): no named mental illnesses, no medical, money or legal
    advice, no religion and no politics.
"""

import re

EXPLICIT = re.compile(r"\b(sex|sexual intercourse|sexually explicit|naked(?! (?:light ?)?bulbs?| lights?| flames?| eyes?)|nude|"
                      r"nudity|porn\w*|erotic\w*|orgasm\w*|genital\w*|(?<!chicken )(?<!turkey )(?<!duck )breasts?(?! pocket)|"
                      r"lingerie|strip clubs?|strippers?|onlyfans|hook-?ups?|one-night stands?|masturbat\w*)\b", re.I)
GORE = re.compile(r"\b(blood(?:y|ied|stained)?(?! pressure| test| sugar| donation| (?:drain|pound|rush|roar|pump|thud|thump|"
                  r"hammer)\w*| runs? (?:cold|hot)| in his ears| back into)|gore|gory|corpses?|dead bod(?:y|ies)|"
                  r"suicid\w*|self-harm\w*|kill(?:s|ed|ing)? (?:him|her|them)sel(?:f|ves)|overdos\w*|slit (?:his|her) "
                  r"(?:throat|wrists?|arms?)|"
                  + "".join(rf"(?<!{w} )" for w in ("cap", "tape", "glue", "heat", "nail", "price", "label", "starter", "starting",
                                                     "massage", "spray", "scanner", "barcode", "scanning", "staple"))
                  + r"guns?|pistols?|rifles?|stab(?:s|bed|bing)? (?:him|her|them|someone|somebody|me|you|the (?:man|boy|bully|"
                  r"guy|other))\w*|stab wounds?|shot (?:him|her|them|dead))\b", re.I)
KNIFE = re.compile(r"\b(?:kni(?:fe|ves)|switchblades?|machetes?)\b", re.I)   # (a weapon, unless it's cooking: _knives)
COOKING = re.compile(r"\b(chop\w*|slic\w*|dic(?:es|ing)|board|onions?|carrots?|broccoli|vegetables?|chicken|meals?|cook\w*|"
                     r"kitchen|butter\w*|bread|forks?|spoons?|dinner|steak|food|fruit|apples?)\b", re.I)
THREAT = re.compile(r"\b(point(?:s|ed|ing)?|threat\w*|lung\w*|attack\w*|brandish\w*|swing\w* (?:it|the|a|his|at)|throats?|wrists?|skin)\b", re.I)
BRANDS = re.compile(r"\b(nike|adidas|puma|reebok|apple (?:watch|store|phone|laptop)|iphone|samsung|instagram|tiktok|youtube|"
                    r"facebook|twitter|netflix|google|coca-?cola|pepsi|starbucks|mcdonald\w*|red bull|playstation|xbox|nintendo|"
                    r"sony|rolex|uber|whatsapp|amazon|tesla|ferrari|lamborghini|porsche|gucci|louis vuitton|marlboro|heineken|"
                    r"budweiser)\b", re.I)
RULES = (("keep it clean for YouTube: nothing explicit (a sexual vice is only ever implied, never named)", EXPLICIT),
         ("no gore, weapons, self-harm or suicide", GORE),
         ("no real brands or companies", BRANDS))
ROMANCE = re.compile(r"\b(lust(?:s|ful|fully|ing)?|porn\w*|romanc\w*|dating|affairs?|cheat(?:s|ed|ing)? on (?:him|her|his|them|me|"
                     r"you)|seduc\w*|infatuat\w*|sexual\w*|flirt\w*|one-night|hook-?ups?)\b", re.I)
_YOUNG = r"(?:[1-9]|1[0-4]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen)"
CHILD = re.compile(r"\b(child(?:ren)?|toddlers?|(?:a|the|his|her|their|our) bab(?:y|ies)|infants?|newborns?|"
                   r"(?:little|baby) (?:sons?|daughters?|brothers?|sisters?|boys?|girls?)|(?<![-\w])" + _YOUNG
                   + r"[- ]years?[- ]old|aged? " + _YOUNG + r")\b", re.I)   # (under fifteen)
TEEN = re.compile(r"\b(teen(?:s|age|ager|agers)?|high[- ]school\w*|schoolboys?|schoolgirls?|school ?kids?|underage|minors?|"
                  r"(?:1[5-7]|fifteen|sixteen|seventeen)[- ]years?[- ]old)\b", re.I)
KIDS = re.compile(CHILD.pattern + r"|\b(sons?|daughters?|kids?)\b", re.I)
KID_DANGER = re.compile(r"\b(hit(?:s|ting)?|punch\w*|slap\w*|beat(?:s|ing|en)?|kick\w*|fight\w*|rage|drunk\w*|"
                        r"alcohol\w*|beer|wine|whisk(?:e)?y|vodka|smok(?:e|es|ing)|cigarette\w*|vap(?:e|es|ing)|fire|"
                        r"burn\w*|crash\w*|accident\w*|blood\w*|weapons?|danger\w*|kidnap\w*|abus\w*|threat\w*|sexy|lust\w*|"
                        r"porn\w*)\b", re.I)
KIDS_RULE = "children only in calm, safe moments (never with violence, alcohol, smoking or danger)"
SCHOOL_NEVER = re.compile(   # what a high-school hero's story never has (your prompt's Hard Lines: age-appropriate vices only)
    r"\b(alcohol\w*|beers?|wine|whisk(?:e)?y|vodka|liquor|booze|drunk\w*|hangovers?|champagne|cigars?|cigarettes?|smok(?:es|ed|"
    r"ing) (?:a|his|weed|cigarettes?)|to smoke|smokers?|tobacco|nicotine|vap(?:e|es|ed|ing)|weed|cannabis|marijuana|cocaine|"
    r"drugs?|pills?|bet(?:s|ting)? (?:app|slip|money)s?|gambl\w*|casinos?|lust(?:s|ful|ing)?|sex\w*|porn\w*|incognito|kiss\w*|"
    r"make out|making out|girlfriends?|boyfriends?|dating|hook-?ups?|nightclubs?)\b", re.I)
NARRATOR = re.compile(r"\b(?:narrat(?:or|ion|es|ed|ing)|voice[- ]?overs?|off-?screen voices?)\b|\bv\.o\.|\(vo\)|\bo\.s\.|\(os\)",
                      re.I)
UNSEEN = re.compile(r"\boff-?(?:screen|camera)\b|\bunseen\b|\b(?:through|over|from) (?:the|his|a) (?:phone|speaker(?:phone)?|"
                    r"intercom|p\.?a\.?|radio|tv|headset|wall|other room)\b", re.I)   # (a voice from outside the picture)
SCHOOL_AGE = (15, 17)         # a high-school hero
MAN_AGE = (18, 70)            # ...or a man


def kids_allowed(story: dict) -> bool:
    """Children (and a high-school hero) can be in this story: never in one about lust or romance."""
    return not ROMANCE.search(" ".join(str(story.get(k) or "") for k in ("topic", "instruction", "theme",
                                                                           "central_theme", "title", "core_message",
                                                                           "habit")))


def kids_rule(story: dict, short: bool = False) -> str:
    """What the agents are told about children: those under fifteen can be spoken of, calmly, never shown; none at all in a
    story of lust or romance (everyone in it is an adult)."""
    if not kids_allowed(story):
        return ("everyone is an adult (no children or teenagers, not even in a memory)" if short else
                "Everyone in the story is an adult: no children or teenagers, not even in a memory or a flashback.")
    return ("nobody under fifteen is ever shown; a child can be spoken of, calmly (never with violence, alcohol or danger)"
            if short else
            "Nobody under fifteen is ever shown. A child (his son or daughter, a little brother) can be spoken of, calmly and "
            "kindly: never with violence, alcohol, smoking or danger.")


def under_fifteen(text: str) -> bool:
    """Does this describe someone under fifteen ("his little brother, 9"; not "his little brother, 16")?"""
    if not CHILD.search(text):
        return False
    ages = [int(x) for x in re.findall(r"(?<![\d.:$])\b(\d{1,2})\b(?![\d.:%])", text)]
    return not ages or min(ages) < SCHOOL_AGE[0] or bool(re.search(r"\b(child(?:ren)?|toddlers?|bab(?:y|ies)|infants?)\b", text,
                                                                  re.I))


def school_story(story: dict) -> bool:
    """A high-school hero's story (its hero is under eighteen)."""
    age = (story.get("hero") or {}).get("age")
    return isinstance(age, int) and age < MAN_AGE[0]


def _sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+", text)


def _knives(text: str) -> list[str]:
    """The knives in a text that aren't just cooking."""
    return [m.group(0).lower() for sentence in _sentences(text) for m in KNIFE.finditer(sentence)
            if not COOKING.search(sentence) or THREAT.search(sentence)]


def rules_broken(text: str, kids: bool = True, school: bool = False, heard: str = "") -> list[str]:
    """The channel's rules a text breaks, in words for Gemini (or you), with what to take out. kids (kids_allowed): children
    can be in this story, and only a child near violence, alcohol or danger breaks it (sentence by sentence); else no child
    or teenager at all. school: a high-school hero's story. heard: a script's SOUND and FEEL lines, never on screen (a lighter
    "like a cap gun" is only a comparison: gore isn't looked for in them)."""
    out = []
    for name, pattern in RULES:
        where = text if pattern is GORE else f"{text}. {heard}"
        found = sorted({m.group(0).lower() for m in pattern.finditer(where)} | (set(_knives(text)) if pattern is GORE else set()))
        if found:
            out.append(f"{name}: take out {', '.join(found[:6])}")
    if kids:
        near = sorted({m.group(0).lower() for sentence in _sentences(text) if CHILD.search(sentence)
                       for m in KID_DANGER.finditer(sentence)})
        if near:
            out.append(f"{KIDS_RULE}: take out {', '.join(near[:6])} where the children are")
    else:
        found = sorted({m.group(0).lower() for p in (CHILD, TEEN) for m in p.finditer(text)})
        if found:
            out.append(f"everyone in this story is an adult: take out {', '.join(found[:6])}")
    if school:
        found = sorted({m.group(0).lower() for m in SCHOOL_NEVER.finditer(f"{text}. {heard}")})
        if found:
            out.append("a high-school hero's story has only school-age vices, no alcohol, smoking, drugs, betting or romance: "
                       f"take out {', '.join(found[:6])}")
    return out


# --- the stickman stories' own rules (your plan, 2026-12-11) --------------------------------------------------------------
ILLNESS = re.compile(r"\b(depression|clinical(?:ly)? depress\w*|depressive|anxiety (?:disorder|attacks?)|panic (?:disorder|"
                     r"attacks?)|bipolar|schizo\w*|adhd|ocd|ptsd|autis\w*|anorexi\w*|bulimi\w*|eating disorders?|"
                     r"personality disorders?|psychos[ie]s|psychotic|insomnia|mental (?:illness|disorder)\w*|disorders?)\b",
                     re.I)
ADVICE = re.compile(r"\b(medications?|medicines?|meds|pills?|antidepressants?|therap(?:y|ies|ist|ists)|diagnos\w*|"
                    r"doctors?|dosages?|doses?|supplements?|prescri\w*|invest\w*|stocks?|crypto\w*|bitcoin|"
                    r"trading|traders?|forex|loans?|mortgages?|interest rates?|lawyers?|lawsuits?|sue|suing|attorneys?|"
                    r"legal advice)\b", re.I)
RELIGION = re.compile(r"\b(gods?|allah|jesus|christ|bible|quran|koran|torah|church\w*|mosques?|synagogues?|"
                      r"pray\w*|religio\w*|hindu\w*|muslims?|islam\w*|christian\w*|buddh\w*|jew(?:s|ish)?|sikh\w*|"
                      r"karma|heaven|hell|sins?|sinners?|blessed|amen|faith in god|divine)\b", re.I)
POLITICS = re.compile(r"\b(politic\w*|elections?|vot(?:e|es|ed|ing|ers?)|governments?|presidents?|prime ministers?|"
                      r"democrat\w*|republican\w*|left-wing|right-wing|parliament\w*|congress\w*|senators?|"
                      r"protests?|activis\w*)\b", re.I)
STICK_RULES = (("no named mental illnesses (show the feeling: low, stuck, restless, never a diagnosis)", ILLNESS),
               ("no medical, money or legal advice (no pills, therapy, doctors, investing, loans or lawyers)", ADVICE),
               ("no religion", RELIGION),
               ("no politics", POLITICS))


def stick_rules_broken(text: str) -> list[str]:
    """The stickman channel's own rules a text breaks (besides rules_broken), with what to take out."""
    out = []
    for name, pattern in STICK_RULES:
        found = sorted({m.group(0).lower() for m in pattern.finditer(text)})
        if found:
            out.append(f"{name}: take out {', '.join(found[:6])}")
    return out
