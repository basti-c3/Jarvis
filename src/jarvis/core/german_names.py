"""German names in English sentences, so that the voice says them in German. Add any name it says wrong."""
import re

# Without those that are clear in English too, such as Berlin, Hamburg or Frankfurt
CITIES = """
Aachen Aschaffenburg Bayreuth Bielefeld Bochum Bottrop Braunschweig Bremerhaven Chemnitz Cottbus Duisburg Erfurt
Erlangen Fürth Gelsenkirchen Göttingen Hagen Halle Hanau Hildesheim Ingolstadt Karlsruhe Koblenz Konstanz Krefeld
Leipzig Leverkusen Lübeck Ludwigshafen Magdeburg Mainz Mönchengladbach Offenbach Oldenburg Osnabrück Paderborn Passau
Pforzheim Potsdam Recklinghausen Regensburg Reutlingen Saarbrücken Saarland Schweinfurt Schwerin Solingen Stuttgart
Trier Tübingen Wiesbaden Wolfsburg Wuppertal Würzburg Zwickau
"""
OTHERS = "Bundesliga Bundesrat Bundestag Bundeswehr Habeck Klingbeil Merz Pistorius Scholz Söder Wadephul Weidel"
# Written the way they are spoken, where the voice would say something else
SPOKEN = {"Leverkusen": "Lewerkuhsen"}

NAMES = re.compile(rf"\b({'|'.join((CITIES + OTHERS).split())})(['’]s)?\b")


def mark_german_names(text):
    """'Fire in Leipzig' -> 'Fire in [de]Leipzig[/de]'"""
    def mark(match):
        name, ending = match.groups()
        return f"[de]{SPOKEN.get(name, name)}{'s' if ending and name[-1] not in 'sz' else ''}[/de]"
    return NAMES.sub(mark, text)
