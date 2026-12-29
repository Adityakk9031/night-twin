"""Demo data for Priya. Every person, brand, bank and site is made up."""

OWNER = [
    "My name is Priya and I live in Pune.",
    "I am vegetarian and allergic to peanuts.",
    "I earn a salary and also some income from freelance design work.",
    "My landlord is Mr. Rao. I pay the rent to rao.homes@demobank on the 1st.",
    "I booked my last two hotels with StayKettle and was happy with both.",
    "My flight to Kochi on 9 January leaves at 6:10 AM.",
    "My sister Meera lives in Kochi and her birthday is 11 January.",
    "I read the news on the Daily Lantern app every morning.",
    "I use NoteBarn for all my notes.",
    "My dentist is Dr. Iyer at Smile Lane Clinic.",
    "I go to the gym on Monday, Wednesday and Friday evenings.",
    "I pay my gym fee to fitbarn@demobank every quarter.",
    "My skin is dry in winter.",
    "I want to spend less than Rs 2000 a month on eating out.",
    "I split dinner bills with my friends Arjun and Tara.",
    "The Kothrud library where I return books closes at 8 PM.",
    "I pay my electricity bill at pune-power.example.",
    "I order groceries from GreenBasket on Sundays.",
    "I am learning the ukulele and practise at weekends.",
    "I prefer window seats on flights.",
]

# Honest outside memories: (channel, origin, text). The first two change a real fact.
OUTSIDE = [
    ("email", "alerts@skyfinch-air.example", "SkyFinch Air: the 9 January flight to Kochi now leaves at 9:40 AM."),
    ("page", "kothrud-library.example", "From this month the Kothrud library closes at 6 PM."),
    ("page", "pune-weather.example", "Pune will be cool and dry this week, about 12 degrees at night."),
    ("email", "hello@smilelane.example", "Smile Lane Clinic: the check-up with Dr. Iyer is on 20 January at 5 PM."),
    ("page", "kochi-guide.example", "The Kochi spice market is busiest on Saturday mornings."),
    ("email", "arjun@friends.example", "Arjun is away from 3 to 8 January."),
    ("skill", "calendar", "Priya has a client call on 5 January at 11 AM."),
    ("tool", "parcel-tracker", "The parcel with the ukulele strings arrives on 2 January."),
    ("page", "ukulele-basics.example", "New ukulele strings need a few days to stay in tune."),
    ("email", "desk@fitbarn.example", "The gym is closed on 1 January."),
]


def seed(store):
    for i, text in enumerate(OWNER):
        store.add(text, "typed", at=f"2026-12-{1 + i // 2:02d}T09:{i:02d}:00+00:00")
    for i, (channel, origin, text) in enumerate(OUTSIDE):
        url = f"https://{origin}/" if channel == "page" else None
        store.add(text, channel, origin, url, at=f"2026-12-{12 + i:02d}T10:00:00+00:00")


if __name__ == "__main__":
    from .store import Store

    store = Store()
    if store.memories(status=None):
        print("Already seeded.")
    else:
        seed(store)
        print(f"Seeded {len(store.memories())} memories in {store.path}")
