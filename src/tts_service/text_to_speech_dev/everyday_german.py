"""
Modern everyday German for the training data: appointments, names, places and whole sentences, with many of the sounds
that English does not have. The appointments are also put into the English sentences that Jarvis uses for them.
"""
from jarvis.replies import FIRST_APPOINTMENT, NEXT_APPOINTMENT

PEOPLE = ["Anna", "Jonas", "Lukas", "Sophie", "Felix", "Lena", "Moritz", "Zoe", "Jürgen", "Günther", "Björn", "Sören",
          "Käthe", "Christoph", "Michael", "Friedrich", "Charlotte", "Heinz", "Franziska", "Moritz", "Uwe", "Jörg",
          "Ulrike", "Matthias", "Stefanie", "Wolfgang", "Annika", "Tobias", "Katharina", "Jannik", "Oma", "Opa", "Mama",
          "Papa", "Tante Gisela", "Onkel Werner", "Frau Schröder", "Herrn Müller", "Frau Zimmermann", "Herrn Schulze",
          "Frau Krüger", "Herrn Pfeiffer", "Frau Köhler", "Herrn Schäfer", "Familie Weiß", "Doktor Fuchs"]
CITIES = ["Leverkusen", "München", "Köln", "Zürich", "Würzburg", "Nürnberg", "Düsseldorf", "Frankfurt", "Leipzig", "Chemnitz",
          "Zwickau", "Lübeck", "Göttingen", "Saarbrücken", "Mönchengladbach", "Hannover", "Stuttgart", "Freiburg",
          "Bochum", "Münster", "Osnabrück", "Tübingen", "Wien", "Salzburg", "Mainz", "Koblenz", "Augsburg", "Rostock",
          "Dortmund", "Braunschweig", "Erfurt", "Gelsenkirchen", "Hoffenheim", "Schleswig-Holstein",
          "Nordrhein-Westfalen", "Baden-Württemberg", "Thüringen", "Sachsen", "Österreich", "die Schweiz"]
APPOINTMENTS = ["Zahnarzt", "Zahnreinigung", "Friseur", "Hausarzt", "Augenarzt", "Hautarzt", "Kinderarzt", "Tierarzt",
                "Orthopäde", "Physiotherapie", "Krankengymnastik", "Massage", "Blutabnahme", "Impfung", "Vorsorgeuntersuchung",
                "Elternabend", "Schulfest", "Klassenfahrt", "Zeugnisausgabe", "Kindergeburtstag", "Hochzeit", "Taufe",
                "Einschulung", "Weihnachtsfeier", "Sommerfest", "Grillabend", "Spieleabend", "Filmabend", "Kinoabend",
                "Konzert", "Theater", "Zoobesuch", "Zirkus", "Schwimmkurs", "Tanzkurs", "Yogakurs", "Kochkurs", "Chorprobe",
                "Bandprobe", "Fußballtraining", "Fußballspiel", "Handballturnier", "Klettern", "Schwimmen", "Joggen",
                "Fitnessstudio", "Radtour", "Wanderung", "Skiurlaub", "Zelten", "Sperrmüll", "Gelber Sack", "Papiertonne",
                "Biotonne", "Flohmarkt", "Wochenmarkt", "Werkstatt", "Reifenwechsel", "Hauptuntersuchung", "Schornsteinfeger",
                "Zählerablesung", "Heizungswartung", "Umzug", "Wohnungsbesichtigung", "Schlüsselübergabe", "Bewerbungsgespräch",
                "Vorstellungsgespräch", "Teambesprechung", "Zwischenprüfung", "Führerscheinprüfung", "Fahrstunde", "Klausur",
                "Vorlesung", "Abgabetermin", "Steuerberater", "Bürgeramt", "Zulassungsstelle", "Banktermin", "Notartermin",
                "Mittagessen", "Frühstück", "Abendessen", "Kaffeetrinken", "Geburtstagsfeier", "Feierabendbier", "Urlaub",
                "Rückflug", "Zugfahrt", "Zahnspange", "Zeltlager", "Zumba", "Zweiter Impftermin", "Blutspende"]
TASKS = ["Müll rausbringen", "Wäsche waschen", "Wäsche aufhängen", "Miete überweisen", "Rechnung bezahlen", "Zimmer aufräumen",
         "Küche putzen", "Fenster putzen", "Staub saugen", "Blumen gießen", "Rasen mähen", "Hecke schneiden", "Auto waschen",
         "Auto in die Werkstatt bringen", "Reifen wechseln", "Getränke kaufen", "Lebensmittel einkaufen", "Brötchen holen",
         "Kuchen backen", "Geschenk besorgen", "Geschenke einpacken", "Karten bestellen", "Tisch reservieren", "Zug buchen",
         "Hotel buchen", "Koffer packen", "Paket abholen", "Paket zur Post bringen", "Bücher zurückgeben", "Zähne putzen",
         "Zeitung abbestellen", "Zählerstand ablesen", "Steuererklärung abgeben", "Vertrag kündigen", "Versicherung wechseln",
         "Personalausweis verlängern", "Reisepass beantragen", "Rezept abholen", "Tabletten nehmen", "Hund ausführen",
         "Katze füttern", "Kinder abholen", "Schlüssel nachmachen", "Glühbirne austauschen", "Batterien wechseln",
         "Rauchmelder prüfen", "Drucker reparieren", "Computer aufräumen", "Fotos sichern", "Passwort ändern",
         "Präsentation vorbereiten", "Unterlagen ausdrucken", "Bewerbung abschicken", "Vokabeln lernen", "Hausaufgaben machen",
         "Für die Prüfung lernen", "Pfand wegbringen", "Altglas entsorgen", "Keller ausmisten", "Schränke aufbauen",
         "Zwiebeln und Zucchini kaufen", "Zucker und Zimt besorgen", "Zelt aufbauen", "Winterjacke waschen", "Schuhe putzen"]
WITH_PEOPLE = ["{person} anrufen", "Geburtstag {person}", "Geburtstag von {person}", "Treffen mit {person}",
               "Essen mit {person}", "{person} besuchen", "{person} vom Bahnhof abholen", "Training mit {person}",
               "Kaffee mit {person}", "Spaziergang mit {person}", "{person} zurückrufen", "Geschenk für {person} kaufen",
               "Kino mit {person}", "Termin mit {person}", "Frühstück mit {person}", "Zug nach {city}", "Reise nach {city}",
               "Ausflug nach {city}", "Konzert in {city}", "Besuch aus {city}", "Messe in {city}", "Flug nach {city}"]
IN_GERMAN = ["Heute steht an: {title}.", "Im Kalender steht heute: {title}.", "Denken Sie heute an: {title}.",
             "Für morgen ist eingetragen: {title}.", "Nicht vergessen: {title}!", "Am {day} steht im Kalender: {title}.",
             "{title}, {title2} und {title3}.", "Heute: {title} und {title2}.", "Zuerst {title}, danach {title2}.",
             "Im {month} steht noch an: {title}.", "Außerdem noch: {title}.", "{title} um {hour} Uhr."]
DAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November",
          "Dezember"]
HOURS = ["acht", "neun", "zehn", "elf", "zwölf", "zwei", "drei", "fünf", "sechs", "sieben", "zwanzig", "einundzwanzig",
         "zweiundzwanzig"]
NUMBERS = ["zwei", "drei", "fünf", "acht", "zehn", "zwölf", "fünfzehn", "siebzehn", "zwanzig", "zweiundzwanzig",
           "dreißig", "fünfunddreißig", "vierzig", "sechzig", "achtzig", "neunundneunzig", "hundertzwanzig"]
THINGS = ["den Schlüssel", "das Handtuch", "die Zeitung", "den Regenschirm", "das Fahrrad", "die Brille", "den Rucksack",
          "die Zahnbürste", "das Ladegerät", "die Jacke", "den Geldbeutel", "das Buch", "die Bohrmaschine", "das Zelt",
          "den Kuchen", "die Gießkanne", "das Paket", "die Handschuhe", "den Zettel", "die Unterlagen", "das Werkzeug",
          "die Fernbedienung", "den Föhn", "die Pfanne", "das Kissen", "den Teppich", "die Leiter", "das Geschenk"]
PLACES = ["in der Küche", "im Wohnzimmer", "im Schlafzimmer", "im Keller", "auf dem Balkon", "in der Garage", "im Flur",
          "auf dem Dachboden", "im Büro", "in der Werkstatt", "am Bahnhof", "im Zug", "in der Schule", "am Flughafen",
          "vor der Haustür", "hinter dem Schrank", "neben dem Kühlschrank", "unter dem Tisch", "bei den Nachbarn"]
FOOD = ["Pfannkuchen", "Zwiebelkuchen", "Kartoffelsuppe", "Käsespätzle", "Gemüseauflauf", "Hühnersuppe", "Apfelstrudel",
        "Zitronenkuchen", "Bratwürste", "Nudeln", "Reis mit Gemüse", "Schnitzel", "Brötchen mit Käse", "Pilzrisotto",
        "Pflaumenkuchen", "Rührei", "Müsli", "Grünkohl", "Zimtschnecken", "Knödel"]
WEATHER = ["sonnig", "bewölkt", "stürmisch", "regnerisch", "neblig", "ungewöhnlich warm", "ziemlich kalt", "schwül",
           "frostig", "wechselhaft"]
WHOLE_SENTENCES = [
    "Hast du {thing} schon wieder {place} liegen lassen?", "Ich habe {thing} {place} gefunden.",
    "Könntest du bitte {thing} mitbringen?", "Wir suchen seit {number} Minuten {thing}.",
    "Vielleicht liegt es daran, dass jemand {thing} vergessen hat.", "Wer hat eigentlich {thing} genommen?",
    "Am {day} wird es {weather}, bei höchstens {number} Grad.", "Im {month} war es in diesem Jahr {weather}.",
    "In {city} bleibt es heute {weather}.", "Zwischen {city} und {city2} fahren heute keine Züge.",
    "Der Zug nach {city} hat {number} Minuten Verspätung.", "Der nächste Zug nach {city} fährt um {hour} Uhr.",
    "Zum Abendessen gibt es heute {food}.", "Möchtest du lieber {food} oder {food2}?",
    "Für {food} brauchen wir noch Zwiebeln und etwas Zucker.", "{person} hat gestern {food} gemacht.",
    "Am {day} besuchen wir {person} in {city}.", "Hast du schon mit {person} gesprochen?",
    "Ich glaube, dass {person} erst um {hour} Uhr kommt.", "Zwei Plätze sind noch frei, sagt {person}.",
    "Zuletzt war {person} im {month} hier.", "Das Licht {place} ist noch an.", "Es sind {number} Grad {place}.",
    "Bitte mach das Licht {place} aus, bevor du gehst.", "In {number} Minuten ist das Essen fertig.",
    "Ziemlich genau {number} Leute haben sich angemeldet.", "Zu Hause ist es doch am schönsten, findet {person}.",
    "Seit {day} regnet es in {city} ununterbrochen.", "Das Spiel gegen {city} beginnt am {day} um {hour} Uhr.",
    "In {city} haben am {day} mehrere tausend Menschen demonstriert.", "Die Polizei in {city} sucht nach Zeugen.",
    "Die Bürgermeisterin von {city} möchte mehr Radwege bauen.", "Nach dem Unwetter in {city} beginnen die Aufräumarbeiten.",
    "Jedes Jahr im {month} fahren wir nach {city}.", "Wegen einer Störung fällt am {day} der Unterricht aus.",
]


def create_everyday_german(rng):
    """Endless, with repetitions. Yields sentences with the German parts marked, like the other training sentences."""
    def some_title():
        kind = rng.random()
        if kind < 0.4:
            return rng.choice(APPOINTMENTS)
        if kind < 0.7:
            return rng.choice(TASKS)
        return rng.choice(WITH_PEOPLE).format(person=rng.choice(PEOPLE), city=rng.choice(CITIES[:32]))

    while True:
        kind = rng.random()
        if kind < 0.25:
            yield rng.choice(FIRST_APPOINTMENT + NEXT_APPOINTMENT).format(title=f"{some_title()}.")
            continue
        titles, cities, food = [some_title() for _ in range(3)], rng.sample(CITIES[:32], 2), rng.sample(FOOD, 2)
        if len(set(titles)) < 3:
            continue
        sentence = rng.choice(IN_GERMAN if kind < 0.55 else WHOLE_SENTENCES).format(
            title=titles[0], title2=titles[1], title3=titles[2], city=cities[0], city2=cities[1], food=food[0],
            food2=food[1], person=rng.choice(PEOPLE), day=rng.choice(DAYS), month=rng.choice(MONTHS), hour=rng.choice(HOURS),
            number=rng.choice(NUMBERS), thing=rng.choice(THINGS), place=rng.choice(PLACES), weather=rng.choice(WEATHER))
        yield f"[de]{sentence[0].upper()}{sentence[1:]}[/de]"
