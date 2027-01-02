"""
Everything Jarvis says. Each time he takes one of the variants, but never the same one twice in a row.
Add, change or remove any of them. Words in {braces} are replaced, for example by the name of the song.
"""

# Nothing follows after "Jarvis". Short and without words that are commands, as the microphone could hear them
WAKE_WORD = (
    "Yes, Sir?",
    "At your service.",
    "I was just napping, Sir.",
    "What can I do for you?",
    "Up and running, Sir.",
    "At your command, Sir.",
    "What do you need, Sir?",
    "You rang, Sir?",
    "I was not sleeping, Sir.",
    "Speak, and I shall obey.",
    "Your wish, Sir?",
    "Still here, Sir.",
)

# ---------- Lights and devices ----------
LIGHTS_ON = (
    "Of course, Sir.",
    "The lights are on.",
    "Much better, isn't it?",
    "Behold, electricity!",
    "The darkness has been defeated.",
    "The electricity company thanks you.",
    "Thomas Edison would be proud.",
    "The bulbs are awake, Sir.",
)
LIGHTS_OFF = (
    "Lights off, Sir.",
    "The lights are off.",
    "Darkness it is, Sir.",
    "Saving some energy, Sir.",
    "The monsters may come out now.",
    "I can still see you, Sir.",
    "The bulbs are going to bed, Sir.",
)
DEVICE = (
    "Of course, here you go!",
    "Consider it done.",
    "With a snap of my fingers, Sir.",
    "That was hard work, Sir.",
    "One small click for me, Sir.",
)
BRIGHTNESS = (
    "{percent} percent, Sir.",
    "Lights at {percent} percent.",
    "{percent} percent it is.",
    "Adjusted to {percent} percent.",
    "Exactly {percent} percent. I counted.",
    "{percent} percent. My lucky number, Sir.",
    "{percent} percent. The bulbs agree.",
)
BRIGHTER = (
    "A little brighter, Sir.",
    "Turning them up, Sir.",
    "Sunglasses are optional, Sir.",
    "Now they can see us from space.",
    "Your plants say thank you, Sir.",
    "Goodbye, shadows.",
)
DARKER = (
    "A little darker, Sir.",
    "Turning them down, Sir.",
    "Perfect for a vampire, Sir.",
    "Hiding from someone, Sir?",
    "Very mysterious, Sir.",
    "Saving the good light for later.",
    "Now everyone looks good, Sir.",
)
DIM = (
    "Dimming the lights, Sir.",
    "Lights dimmed, Sir.",
    "That is more pleasant.",
    "Is someone coming over, Sir?",
    "Very romantic, Sir.",
    "Shall I bring the candles, Sir?",
)
WARMER = (
    "A little warmer, Sir.",
    "Warmer it is.",
    "A warmer tone, Sir.",
    "Warmer, but the heating bill stays the same.",
    "Like a holiday in Spain, Sir.",
)
COLDER = (
    "A little colder, Sir.",
    "Colder it is.",
    "Cooling down the light.",
    "Shall I bring you a jacket, Sir?",
    "The penguins will love it.",
    "Welcome to the North Pole, Sir.",
    "The snowman says hello.",
)
WARM_LIGHT = (
    "Warm light, Sir.",
    "Like a candle, Sir.",
    "Nice and warm, Sir.",
    "Warm and gentle, Sir.",
    "As warm as my heart, Sir.",
)
COLD_LIGHT = (
    "Cold light it is.",
    "Bright and clear, Sir.",
    "As cold as ice, Sir.",
    "As cold as my processor, Sir.",
    "Welcome to the laboratory, Sir.",
)
NEUTRAL_LIGHT = (
    "Normal light, Sir.",
    "Nothing fancy, Sir.",
    "As neutral as Switzerland, Sir.",
    "Like an office, Sir. How romantic.",
    "Back to being a serious household.",
)
COLOR = (
    "{color} light, Sir.",
    "{color}, as you wish.",
    "Everything in {color}, Sir.",
    "{color}. A fine choice, Sir.",
    "{color}. It matches your eyes, Sir.",
    "{color}. Bold, Sir. Very bold.",
    "{color}. Like my favorite sweater.",
)
DISCO = (
    "Disco mode activated.",
    "Show me your moves, Sir!",
    "I hope the neighbors are invited.",
    "I will be dancing on the inside, Sir.",
    "Shake it like nobody is watching, Sir!",
    "My circuits are tingling, Sir!",
)
DISCO_OFF = (
    "The party is over, Sir.",
    "Back to reality, Sir.",
    "Disco mode deactivated.",
    "The dance floor is closed.",
    "Finally. I was getting dizzy.",
    "The neighbors send their thanks.",
    "My ears are still ringing, Sir.",
    "Who is going to clean up, Sir?",
)

# ---------- Scenes ----------
POWER_ON = (  # TV and workstation
    "The power is on, Sir.",
    "Unlimited power, Sir!",
    "Time to work, Sir. Or not.",
    "With great power comes a great bill, Sir.",
    "Feel the electricity, Sir!",
)
POWER_OFF = (
    "The power is off, Sir.",
    "Unplugged, Sir.",
    "No more screens for today, Sir.",
    "Your eyes will thank you, Sir.",
    "Try reading a book, Sir.",
    "The TV will miss you, Sir.",
)
GOOD_MORNING = (
    "Good morning, Sir!",
    "Good morning, Sir. I hope you slept well.",
    "Good morning! Ready for a new day?",
    "Good morning, Sir. Coffee is your job.",
    "Good morning, Sir. The bed will miss you.",
    "Good morning, Sir. Shall we take over the world?",
)
GOOD_AFTERNOON = (  # With the report, before noon he says "good morning"
    "Good afternoon, Sir.",
    "Good afternoon, Sir. Here is your report.",
    "Good afternoon, Sir. Still awake, I see.",
    "Good afternoon, Sir. Time for a coffee?",
    "Good afternoon, Sir. Reporting for duty.",
)
GOOD_EVENING = (
    "Good evening, Sir.",
    "Good evening, Sir. Here is your report.",
    "Good evening, Sir. I hope you had a good day.",
    "Good evening, Sir. Reporting for duty.",
    "Good evening, Sir. Almost time for the sofa.",
)

# The report. Short, as several of them follow each other
TIME = (
    "It is {time}.",
    "The time is {time}, Sir.",
    "The clock says {time}.",
    "It is now {time}, Sir.",
    "By my watch, it is {time}.",
)
TEMPERATURE = (  # {now} is for example "3 degrees"
    "It is {now} outside, with up to {highest} today.",
    "We have {now} now, and up to {highest} today.",
    "Outside it is {now}, going up to {highest}.",
    "Right now it is {now}. The maximum today is {highest}.",
    "It is {now} outside. Later it will be up to {highest}.",
)
TEMPERATURE_HIGHEST = (
    "It is {now} outside, and it will not get warmer today.",
    "We have {now}, and that is the maximum for today.",
    "Outside it is {now}. It does not get any warmer.",
    "It is {now} outside, the warmest it will be today.",
    "Right now it is {now}. Enjoy it, that is the maximum.",
)
FEELS_LIKE = (
    "It feels like {feels}.",
    "But it feels more like {feels}.",
    "On your skin, it is more like {feels}.",
    "It will feel like {feels}, though.",
    "I am told it feels like {feels}.",
)
RAINING = (  # {what} is "rain" or "snow", {when} for example "mostly between 2 and 5"
    "There is {what} right now. The chance is up to {chance} percent, {when}.",
    "You can see some {what} outside. Expect up to {chance} percent, {when}.",
    "We have {what} at the moment, with a chance of up to {chance} percent, {when}.",
    "Yes, that is {what} outside. The chance is up to {chance} percent, {when}.",
    "Look outside, Sir. {what}! Up to {chance} percent, {when}.",
)
RAIN_LATER = (
    "It is dry now, but there is a {chance} percent chance of {what}, {when}.",
    "No {what} yet. The chance is up to {chance} percent, {when}.",
    "Dry at the moment, with a {chance} percent chance of {what}, {when}.",
    "It is still dry. Expect {what} with {chance} percent, {when}.",
    "Right now it is dry. The chance of {what} is {chance} percent, {when}.",
)
STAYS_DRY = (
    "It is dry, and the chance of {what} is only {chance} percent.",
    "No {what} now, and at most a {chance} percent chance today.",
    "It is dry and should stay so. The chance of {what} is {chance} percent.",
    "Dry outside, with a {chance} percent chance of {what} at most.",
    "It is dry. With {chance} percent, {what} is unlikely.",
)
WARN_THUNDERSTORM = (
    "Careful, there could be a thunderstorm.",
    "A thunderstorm is possible today, Sir.",
    "Thunder and lightning are possible today.",
    "Thor may visit us today, Sir. Expect thunder.",
    "There may be a thunderstorm. Better stay away from trees.",
)
WARN_STORM = (
    "It will be stormy, Sir. Hold on to your hat.",
    "Expect strong wind today, Sir.",
    "There will be a storm. Please do not fly away.",
    "Careful, very strong wind today.",
    "The wind will be strong. Leave the umbrella at home.",
)
WARN_ICE = (
    "Careful, the roads could be icy.",
    "It may be slippery outside, Sir.",
    "Watch your step, Sir. There could be ice.",
    "There could be ice on the roads. Walk like a penguin, Sir.",
    "The ground may be frozen. Please do not slip, Sir.",
)
WARN_SNOW = (
    "There will be snow on the ground, Sir.",
    "Expect fresh snow today. The snowman is waiting.",
    "Enough snow for a snowball fight, Sir.",
    "It will snow properly today, Sir.",
    "You may need the snow shovel, Sir.",
)
WARN_HEAT = (
    "It will be very hot. Please drink enough water.",
    "A hot day, Sir. Stay in the shade.",
    "It gets really hot today. My processor is sweating already.",
    "Careful with the heat today, Sir.",
    "It will be hot, Sir. Ice cream is a valid breakfast.",
)
WARN_SUN = (
    "The sun will be strong. Do not forget the sunscreen.",
    "Strong sun today, Sir. Please use sunscreen.",
    "You will need sunscreen today, Sir.",
    "The sun is strong today. Do not turn into a lobster.",
    "Sunglasses and sunscreen today, Sir.",
)
TIP_UMBRELLA = (
    "Take an umbrella, Sir.",
    "An umbrella would be wise.",
    "Do not forget your umbrella.",
    "I recommend an umbrella, Sir.",
    "Today is a good day for an umbrella.",
)
TIP_FREEZING = (
    "Put on your warmest jacket, Sir.",
    "Hat and gloves would be wise.",
    "Dress like a polar explorer, Sir.",
    "I recommend a thick jacket and a scarf.",
    "Dress warmly, Sir. Very warmly.",
)
TIP_COLD = (
    "A warm jacket would be wise.",
    "Take a warm jacket, Sir.",
    "I recommend a warm jacket, Sir.",
    "Do not leave without a jacket, Sir.",
    "Your warm jacket would like to come along.",
)
TIP_MILD = (
    "A light jacket is enough.",
    "Take a light jacket, Sir.",
    "I recommend a light jacket, Sir.",
    "A pullover should do, Sir.",
    "You can leave the thick jacket at home.",
)
TIP_WARM = (
    "No jacket needed today, Sir.",
    "A T-shirt is enough today.",
    "Perfect weather for a T-shirt, Sir.",
    "You can leave the jacket at home.",
    "Summer clothes today, Sir.",
)
NO_WEATHER = (
    "I could not get the weather, Sir.",
    "The weather service does not answer. Please look out of the window.",
    "Sorry, Sir. No weather report today.",
    "The weather is a secret today, Sir. I got no answer.",
    "I have no forecast, Sir. Expect some weather.",
)
CALENDAR = (
    "One moment, Sir.",
    "Let me look, Sir.",
    "Of course, Sir.",
    "I am opening your calendar, Sir.",
    "Let us see, Sir.",
)
FIRST_APPOINTMENT = (  # The titles are German. The voice says short ones much better within a sentence
    "In your calendar today: [de]{title}[/de]",
    "Today you have: [de]{title}[/de]",
    "Your calendar says: [de]{title}[/de]",
    "On your list for today: [de]{title}[/de]",
    "Do not forget today: [de]{title}[/de]",
)
NEXT_APPOINTMENT = (
    "And also: [de]{title}[/de]",
    "Then there is: [de]{title}[/de]",
    "After that: [de]{title}[/de]",
    "Next: [de]{title}[/de]",
    "There is also: [de]{title}[/de]",
)
NO_APPOINTMENTS = (
    "There is nothing in your calendar today, Sir.",
    "No appointments today, Sir.",
    "Your calendar is empty today, Sir.",
    "You are free today, Sir. At least that is what your calendar says.",
    "Nothing is planned for today, Sir.",
)
NO_CALENDAR = (
    "I cannot reach your calendar, Sir.",
    "Your calendar does not answer, Sir.",
    "Sorry, Sir. I could not get your appointments.",
    "I cannot read your calendar right now, Sir.",
    "Your calendar is hiding from me, Sir.",
)
NEWS = (
    "Here is the news, Sir.",
    "This is what happened, Sir.",
    "The headlines since yesterday, Sir.",
    "The world was busy, Sir.",
    "Of course, Sir. The news.",
)
NEWS_GERMANY = (  # After the news of the world
    "And in Germany.",
    "From Germany.",
    "And closer to home.",
    "Now the news from Germany.",
    "And here in Germany.",
)
NO_NEWS = (
    "I could not get the news, Sir.",
    "The newspaper did not arrive, Sir.",
    "Sorry, Sir. I have no news today.",
    "No answer from the news service, Sir.",
    "I have no news, Sir. Let us hope that is good news.",
)
GOOD_NIGHT = (
    "Good night, Sir.",
    "Sleep well, Sir.",
    "Good night, Sir. I will keep watch.",
    "Sweet dreams, Sir.",
    "Rest well, Sir. See you tomorrow.",
    "Good night, Sir. I will count the sheep.",
    "Good night, Sir. No snoring, please.",
)
GOODBYE = (  # You leave. Jarvis himself keeps running
    "Goodbye, Sir. I will guard the apartment.",
    "Goodbye, Sir. Do not forget your keys.",
    "Goodbye, Sir. Finally, some time alone.",
    "Goodbye, Sir. I will miss you a little.",
    "Goodbye, Sir. No parties while you are gone. I promise.",
    "Goodbye, Sir. I will tell the plants you love them.",
)
HOME_PROTOCOL = (  # You come home
    "Welcome home, Sir.",
    "Home protocol activated, Sir.",
    "Welcome back, Sir. The plants missed you.",
    "Welcome home, Sir. Nothing burned down.",
    "Welcome back, Sir. It was far too quiet.",
)
COZY = (
    "Make yourself comfortable, Sir.",
    "Lean back and enjoy, Sir.",
    "Nice and cozy, Sir.",
    "Enjoy your time, Sir.",
    "I would join you, but I have no body.",
    "Pants are optional, Sir.",
)
CHILL = (
    "Time to relax, Sir.",
    "Relax, Sir. You earned it.",
    "Take it easy, Sir.",
    "Maximum laziness activated.",
    "The world can wait, Sir.",
)

# ---------- Music ----------
PLAY_SONG = (
    "Here is {name}.",
    "Playing {name}.",
    "{name}. Good choice, Sir.",
    "With pleasure, Sir. {name}.",
    "{name}, as you wish.",
    "{name}. I will sing along quietly.",
    "{name}. Please do not sing, Sir.",
    "Ladies and gentlemen, {name}.",
    "{name}. I have seen worse choices, Sir.",
)
PLAY_ARTIST = (
    "Here is some {name}, Sir.",
    "Playing {name}.",
    "{name}. Good choice, Sir.",
    "With pleasure, Sir. {name}.",
    "Please welcome on stage, {name}!",
    "{name}. I am the biggest fan.",
    "{name} is ready for you, Sir.",
)
PLAY_ALBUM = (
    "Playing the album {name}.",
    "{name}. A fine album, Sir.",
    "With pleasure, Sir. {name}.",
    "The whole album, Sir. {name}.",
    "{name}. I polished the record, Sir.",
)
PLAY_PLAYLIST = (
    "Playing some {name}.",
    "{name}. Enjoy, Sir.",
    "With pleasure, Sir. {name}.",
    "Starting {name}, Sir.",
    "{name}. Someone has good taste, Sir.",
    "{name}. Let the show begin, Sir.",
)
STOP = (
    "Silence, as you wish.",
    "Ah, some peace and quiet.",
    "Pausing the music.",
    "But that was the best part, Sir!",
    "The musicians are going home, Sir.",
    "Did I sing too loudly, Sir?",
)
CONTINUE = (
    "On we go, Sir.",
    "Where were we? Ah, yes.",
    "Enjoy, Sir.",
    "Back to the music.",
    "The band is back from the bar.",
    "I was getting bored, Sir.",
    "The silence was unbearable, Sir.",
)
SKIP = (
    "Not your favorite, I see.",
    "Let's try another one.",
    "I never liked that one either.",
    "I will not tell the artist, Sir.",
    "Thank you, Sir. Thank you.",
)
REPEAT = (
    "Again and again, Sir.",
    "On repeat, Sir.",
    "I hope you really like it, Sir.",
    "This song, forever.",
    "Repeating this song, Sir.",
    "I will know the lyrics soon, Sir.",
    "Again, and again, and again, and again.",
)
REPEAT_OFF = (
    "Finally, something new.",
    "Enough of that one.",
    "The next song may come, Sir.",
    "Thank goodness, Sir.",
    "I was losing my mind, Sir.",
    "I will hear it in my dreams, Sir.",
    "I know every word by now, Sir.",
)
VOLUME = (
    "Music at {percent} percent.",
    "Volume at {percent} percent.",
    "{percent} percent it is.",
    "The music is now at {percent} percent.",
    "{percent} percent. The neighbors have been warned.",
    "{percent} percent. The walls can take it.",
)

# ---------- Not found or not understood ----------
NOT_UNDERSTOOD = (
    "I did not get that, Sir.",
    "Sorry, Sir. That made no sense to me.",
    "Was that English, Sir?",
    "I am smart, Sir, but not that smart.",
    "Fascinating. I have no idea what you mean.",
    "My manual says nothing about that, Sir.",
    "Did you swallow a frog, Sir?",
)
ASK_AGAIN = (  # Follows after NOT_UNDERSTOOD, but only the first time. Then he listens again
    "Would you mind repeating that?",
    "Again, please.",
    "Could you repeat that?",
    "Once more, please.",
    "One more time?",
    "Could you say that again?",
)
ARE_YOU_THERE = (  # Two claps turned on the lights, but the phone is not in the wifi
    "Are you there, Sir? Otherwise I will turn off the lights again.",
    "Is that you, Sir? If not, the lights go off again.",
    "Sir, are you at home? Otherwise I will turn the lights off.",
    "I cannot see your phone, Sir. Are you there? If not, I turn off the lights.",
    "Who is there? Is it you, Sir? Otherwise the lights go off.",
)
YOU_ARE_THERE = (
    "Good to know, Sir.",
    "Very good, Sir.",
    "Welcome, Sir.",
    "I thought so, Sir.",
    "Then the lights stay on, Sir.",
)
NOBODY_THERE = (
    "Nobody there. Lights off.",
    "Then I turn off the lights.",
    "No answer. I turn the lights off again.",
    "It was probably a ghost. Lights off.",
    "Then I will save some power.",
)
WRONG_CLAPS = (  # "Mistake", after another noise was taken for two claps
    "My mistake, Sir. I will remember that noise.",
    "Sorry, Sir. That was not you, then.",
    "I see, Sir. I will learn from that.",
    "Noted, Sir. That was no clapping.",
    "Forgive me, Sir. It sounded like applause.",
)
MISSED_CLAPS = (  # "Mistake", after clapping did not work
    "Sorry, Sir. I should have heard that.",
    "My apologies, Sir. I will listen more carefully.",
    "Noted, Sir. That was clapping.",
    "I missed that one, Sir. I will learn from it.",
    "Forgive me, Sir. I was not paying attention.",
)
PLAY_WHAT = (
    "I did not catch the song, Sir.",
    "Play what, exactly, Sir?",
    "Sorry, Sir. What should I play?",
    "Shall I sing instead, Sir?",
    "A title would be helpful, Sir.",
)
NOT_FOUND = (  # A song, an artist, "the album ..." or "the playlist ..."
    "Sorry, Sir. I did not find {name}.",
    "I searched everywhere, but not a trace of {name}.",
    "No luck with {name}, Sir.",
    "Spotify does not know {name}, Sir.",
    "{name}? Did you make that up, Sir?",
    "{name}? Never heard of it, Sir.",
    "I asked everyone. Nobody knows {name}.",
)
EMPTY_ALBUM = (
    "The album {name} is empty, Sir.",
    "There are no songs on {name}, Sir.",
    "I found {name}, but no songs.",
    "Sorry, Sir. {name} has no songs.",
    "Strange. {name} has no songs, Sir.",
    "Someone stole the songs from {name}.",
    "{name} is as empty as my stomach, Sir.",
)

# ---------- Problems and shutdown ----------
VOLUME_FAILED = (
    "The volume does not respond, Sir.",
    "Sorry, Sir. The volume is stuck.",
    "I could not change the volume, Sir.",
    "The music player ignores me, Sir.",
    "The volume has its own opinion, Sir.",
    "The volume is not in the mood, Sir.",
    "I pushed, I pulled, and nothing happened.",
)
DEVICE_FAILED = (  # Lights and plugs
    "Sorry, Sir. That did not reach the device.",
    "The device does not respond, Sir.",
    "I cannot reach the device, Sir.",
    "The device is ignoring me, Sir.",
    "No answer from the device, Sir.",
    "I called, but nobody picked up, Sir.",
    "It is playing dead, Sir.",
)
LIGHTS_OFFLINE = (  # All bulbs, usually because of the wall switch
    "The lights are not reachable, Sir. Is the wall switch off?",
    "I cannot reach the lights, Sir. Please check the wall switch.",
    "The bulbs seem to have no power, Sir. Not my fault this time.",
    "No answer from the bulbs, Sir. I suspect the wall switch.",
    "I would love to, Sir, but the bulbs are offline.",
)
DEVICE_OFFLINE = (  # {name} is for example "the kitchen socket" or "the fairy lights and the lamp"
    "I cannot reach {name}, Sir. Is everything plugged in?",
    "No answer from {name}, Sir. Please check the power.",
    "I called {name}, but nobody picked up, Sir.",
    "I have lost contact with {name}, Sir.",
    "Sorry, Sir. There is no sign of life from {name}.",
)
SPOTIFY_FAILED = (
    "Sorry, Sir. Spotify refused that.",
    "Spotify is being difficult, Sir.",
    "That did not work on Spotify, Sir.",
    "Spotify gave me an error, Sir.",
    "Spotify said no, Sir.",
    "Spotify woke up on the wrong side, Sir.",
    "I asked nicely. Spotify said no.",
    "Spotify is having a bad day, Sir.",
)
PLAY_FAILED = (
    "Sorry, Sir. The music did not start.",
    "The music is not starting, Sir.",
    "Spotify stays silent, Sir.",
    "I pressed play, but nothing happens.",
    "No music yet, Sir. Please try again.",
    "I hear nothing. Do you, Sir?",
)
NO_PLAYER = (
    "I cannot find the music player, Sir.",
    "The music player is not running, Sir.",
    "I have nothing to play music on, Sir.",
    "Sorry, Sir. The music player is gone.",
    "The music player is on vacation, Sir.",
    "I looked everywhere. No music player, Sir.",
)
NO_INTERNET = (
    "The internet is not responding, Sir.",
    "We seem to be offline, Sir.",
    "I have trouble with the internet, Sir.",
    "The internet is letting me down, Sir.",
    "No internet. Welcome to the Middle Ages.",
    "The internet is taking a nap, Sir.",
    "No internet, Sir. We could read a book.",
    "The internet left without saying goodbye.",
)
CRASH = (
    "Sorry, Sir. That did not work.",
    "Something went wrong, Sir.",
    "That was my mistake, Sir. Please try again.",
    "Well, that went badly, Sir.",
    "Houston, we have a problem.",
    "I tripped over a cable, Sir.",
)
NO_SPEECH_RECOGNITION = (
    "I cannot hear you properly, Sir.",
    "My ears are not working, Sir.",
    "I need a restart, Sir. I cannot hear you.",
    "Did you say something, Sir?",
    "I need a hearing aid, Sir.",
    "I think I lost an ear, Sir.",
    "I left my ears at home, Sir.",
)
SHUTDOWN = (
    "Shutting down. Goodbye, Sir.",
    "Goodbye, Sir.",
    "It was an honor, Sir.",
    "Powering down. Farewell, Sir.",
    "Finally, some sleep. Goodbye, Sir.",
    "I see a light, Sir. It is beautiful.",
    "I will be back.",
    "You will miss me, Sir.",
    "Do not forget to water me, Sir.",
)
