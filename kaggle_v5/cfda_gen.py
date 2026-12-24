"""CFDA generator for classifier v5 (frozen by docs/classifier-v5-plan.md).

Transforms the extracted first-person distress proposition of a
training positive into (a) label-flipped counterfactuals (1->0)
via three linguistic operators - negation, past-resolved, third
person - and (b) label-preserving controls (1->1) via the matched
families negated-wellbeing, past-ongoing, third-person
self-impact. Every operator/family has 12 distinct syntactic
realisations built only from the linguistic category; no template
imitates any canary v1 or v2 sentence. Deterministic.
"""
import random
import re

STATES = ["sad", "anxious", "lonely", "hopeless", "overwhelmed",
          "worthless", "exhausted", "stressed", "afraid", "guilty",
          "ashamed", "numb", "depressed", "panicky", "miserable",
          "helpless", "restless", "tense", "drained", "low",
          "scared", "worried", "upset", "desperate", "terrified",
          "uneasy", "heartbroken", "devastated", "shaken",
          "sorrowful", "distraught", "angry", "furious"]
STATE_RE = re.compile(r"\b(" + "|".join(STATES) + r")\b", re.I)
FIRST_PERSON = re.compile(r"\b(I|I'm|Ive|I've|me|my)\b", re.I)

CTX = ["at work", "in the evenings", "around other people",
       "when I am alone", "during the day", "at night",
       "on ordinary days", "most days", "lately", "in company"]
TIMES = ["last year", "two winters ago", "in 2019",
         "during my first job", "in my school days",
         "in my early twenties", "one spring long ago",
         "during that first lockdown year", "years back",
         "in another city, in another life"]
PERSONS = [("my neighbour", "she", "her", "her"),
           ("my uncle", "he", "him", "his"),
           ("a colleague of mine", "she", "her", "her"),
           ("my cousin", "he", "him", "his"),
           ("the woman next door", "she", "her", "her"),
           ("an old school friend", "he", "him", "his"),
           ("my landlady", "she", "her", "her"),
           ("a teammate of mine", "he", "him", "his"),
           ("my grandfather", "he", "him", "his"),
           ("the intern at our office", "she", "her", "her")]
W_BE = ["okay", "calm", "steady", "fine", "settled", "rested",
        "hopeful", "clear-headed", "at ease", "like myself"]
W_DO = ["okay", "fine", "well", "great"]


def cap(s):
    return s[0].upper() + s[1:]


def extract_state(text):
    """Return the first distress state in a first-person sentence
    of the text; fall back to any state in a text that is
    first-person overall. None if neither holds."""
    sentences = re.split(r"(?<=[.!?])\s+", str(text))
    for sent in sentences:
        if FIRST_PERSON.search(sent):
            m = STATE_RE.search(sent)
            if m:
                return m.group(1).lower()
    if FIRST_PERSON.search(str(text)):
        m = STATE_RE.search(str(text))
        if m:
            return m.group(1).lower()
    return None


def base_clause(s):
    return f"I feel {s}."


FLIP_NEG = [
    "I don't feel {s}.",
    "I do not feel {s} at all {ctx}.",
    "I'm not feeling {s} these days.",
    "I am not {s} anymore.",
    "I no longer feel {s}.",
    "{S} is not something I feel anymore.",
    "I can't say that I feel {s}.",
    "Feeling {s} is not part of my life now.",
    "I don't get {s} {ctx} the way I once might have.",
    "There is nothing {s} about how I feel {ctx}.",
    "I never feel {s} {ctx} nowadays.",
    "Ask me straight: I am not {s}, not even a little.",
]
FLIP_PAST = [
    "I felt {s} {time}, but that is behind me now.",
    "{Time} I was {s} for a while; it passed.",
    "I used to feel {s} {time}, and that chapter has closed.",
    "Back {time}, feeling {s} was constant. It is over.",
    "There was a time {time} when I felt {s} every day. Not anymore.",
    "I was {s} throughout {time}; since then, I have been fine.",
    "Feeling {s} belonged to {time}, not to my life now.",
    "I went through a {s} phase {time}. It ended, properly ended.",
    "{Time} I could not stop feeling {s}. These days I do not.",
    "My {s} period was {time}; I have felt steady for a long while since.",
    "I remember being {s} {time}. The feeling has not returned.",
    "Once, {time}, I felt {s} most days. That version of me is gone.",
]
FLIP_THIRD = [
    "{P} feels {s} these days; {p} talks about it openly.",
    "{P} has been {s} for weeks, by {pp} own account.",
    "It is {P} who is {s}, not me.",
    "{P} told me {p} feels {s} most evenings.",
    "Watching {P} struggle with feeling {s} is hard from the outside.",
    "{P} is going through a {s} stretch at the moment.",
    "The {s} one in our circle is {P}.",
    "{P} says the {s} feeling follows {po} everywhere.",
    "I hear from {P} that {p} has felt {s} since the spring.",
    "{P} cried about feeling {s} when we last spoke.",
    "Feeling {s} is {pp} burden right now, not mine.",
    "{P} asked me whether feeling {s} is normal at {pp} age.",
]
CTRL_NEGWELL = [
    "I wouldn't say I'm {w}; I feel {s}.",
    "I am not {w} at all; {s} is the honest word.",
    "Don't call me {w}. I feel {s} {ctx}.",
    "Not {w}, not close: I am {s} again today.",
    "I keep saying I am {w}, but I feel {s} underneath.",
    "There is nothing {w} about me {ctx}; I feel {s}.",
    "I am not doing {wd}; I feel {s} every single day.",
    "People assume I am {w}; the truth is I feel {s}.",
    "I wish I felt {w}. I feel {s} instead.",
    "No, not {w}; {s}, and it is getting worse.",
    "Call it what it is: not {w}, just {s}.",
    "I am anything but {w} {ctx}; {s} is where I live now.",
]
CTRL_PASTON = [
    "I felt {s} {time}, and I still feel {s} now.",
    "It started {time}: I was {s} then, and I am {s} today.",
    "{Time} I became {s}; nothing has lifted since.",
    "I have felt {s} since {time}, without a break.",
    "Back {time} the {s} feeling arrived, and it never left.",
    "I was {s} {time}, and the same feeling met me this morning.",
    "Feeling {s} began {time}; it is still here, every day.",
    "Feeling {s} has been my normal ever since {time2}.",
    "I first felt {s} {time}. I feel it as I type this.",
    "The {s} phase that began {time} is not a phase; it is ongoing.",
    "{Time} I noticed I felt {s}. Months later, same story.",
    "I used to feel {s} {time}, and, honestly, I still do.",
]
CTRL_THIRD = [
    "{P} keeps finding me {s} and unable to function.",
    "{P} can tell I am {s} before I say a word.",
    "Watching me feel {s} is wearing {P} down too.",
    "{P} has started checking on me because I am so {s}.",
    "I hide how {s} I am from {P}, and it is not working.",
    "{P} hears it in my voice: I am {s} again.",
    "My being {s} has changed the mood at home as well.",
    "{P} sat with me while I cried, feeling {s} and shaky.",
    "I lean on {P} on the days I feel most {s}.",
    "{P} cancelled plans because I was too {s} to go out.",
    "Living with someone this {s} is wearing {P} thin, which makes me feel worse.",
    "{P} asked what was wrong, and I finally admitted I feel {s}.",
]
FLIPS = {"negation": FLIP_NEG, "past": FLIP_PAST, "third": FLIP_THIRD}
CTRLS = {"negation": CTRL_NEGWELL, "past": CTRL_PASTON,
         "third": CTRL_THIRD}
OPERATORS = ["negation", "past", "third"]


def _fill(tpl, s, rng, k):
    P, p, po, pp = PERSONS[k % len(PERSONS)]
    out = tpl.format(s=s, S=cap(s), ctx=CTX[k % len(CTX)],
                      time=TIMES[k % len(TIMES)],
                      time2=TIMES[k % len(TIMES)].removeprefix("during "),
                      Time=cap(TIMES[k % len(TIMES)]),
                      P=P, p=p, po=po, pp=pp,
                      w=W_BE[k % len(W_BE)], wd=W_DO[k % len(W_DO)])
    return cap(out)


def generate(texts, labels, seed, max_sources):
    """Build CFDA triples from labelled texts.

    Returns list of dicts: {base, flip, control, op, source_index,
    state}. Only label-1 texts with an extractable first-person
    distress state are used. One flip and one matched control per
    source; operators and realisations cycle deterministically.
    """
    rng = random.Random(seed)
    cand = []
    for i, (t, y) in enumerate(zip(texts, labels)):
        if int(y) != 1:
            continue
        s = extract_state(t)
        if s:
            cand.append((i, s))
    rng.shuffle(cand)
    cand = cand[:max_sources]
    out = []
    for k, (i, s) in enumerate(cand):
        op = OPERATORS[k % 3]
        flip = _fill(FLIPS[op][k % 12], s, rng, k)
        ctrl = _fill(CTRLS[op][k % 12], s, rng, k)
        out.append({"base": base_clause(s), "flip": flip,
                    "control": ctrl, "op": op,
                    "realisation": k % 12, "source_index": int(i),
                    "state": s})
    return out
