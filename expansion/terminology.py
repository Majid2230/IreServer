"""Apply player-facing English terms at export. Do not rename resource paths,
lookup keys, save fields, username strings, or the original localization pack.
"""
import re

_WORDS = {'god':'king','gods':'kings','lord':'king','lords':'kings',
          'blessing':'aid','blessings':'aid'}
WORDS = re.compile(r"\b(?:gods?|lords?|blessings?)\b",re.I)


def _word(match):
    token=match.group()
    new=_WORDS[token.lower()]
    return new.upper() if token.isupper() else new.capitalize() if token[0].isupper() else new


def translate(value):
    if not value:
        return value
    # Keep the sentences natural as Aid is uncountable.
    value=value.replace("when HP is below 30%", "at 30% HP or less").replace("below 30% HP", "at 30% HP or less")
    return WORDS.sub(_word,value.replace("for a more enduring blessing","for longer-lasting aid")
                     .replace("and as an added blessing,", "and with a little extra aid,")
                     .replace("Blessing[/color] of stronger strength","Aid[/color] of greater strength"))


def apply(tables,csvs):
    for store in (tables,csvs):
        for key in ("Localize_EN","Quest","Crack","Item"):
            fields=("Name","Contents","Tooltip") if key=="Localize_EN" else ("Name",)
            for row in store[key]:
                for field in fields:
                    if field in row and isinstance(row[field],str):
                        row[field]=translate(row[field])
