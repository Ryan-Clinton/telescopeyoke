"""The stars watched for dimming: where each is and what it is called.

A table alone, so anything that names a star need not import what watches it
(starwatch.py).
"""
STARS = {
    "tabby": {"name": "Tabby", "programme": "tabby", "id": "KIC 8462852", "aka": "Tabby's star, Boyajian's star",
              "ra": 301.564392, "dec": 44.456839, "v": 11.7},
}


def named(name):
    """The key of the star with this name, by any it is known by, or None."""
    def plain(words):
        return "".join(str(words).replace("'", "").replace("’", "").split()).lower()
    for key, s in STARS.items():
        if plain(name) in {plain(n) for n in (key, s["id"], s["name"], *s["aka"].split(","))}:
            return key
    return None
