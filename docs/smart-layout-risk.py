"""Risk of a wrong press for the keys of the Smart layout: every figure in docs/smart-layout.md.

Run: python3 docs/smart-layout-risk.py   (standard library only)

S = harm of a wrong press, F = use on purpose, both 1 to 5 (tables in docs/smart-layout.md).
Risk of a key = S x the sum, over its direct neighbours (side by side or one above the other, at most 24 px apart), of
F of the neighbour x the share of the key's edge that the neighbour faces.
Reach = the sum over the keys of F x the distance of the key's centre from where the thumb rests (284, 665).
The boxes are [left, top, right, bottom] in CSS px, measured in Chromium at 430 x 932 with the iPhone safe areas (59 and
34 px), right hand, release 2.1.7: CUR as it was, SWAP with the Power/Play/Input group and the channel pill swapped.
Every order is the keys moved between the slots of the same group, so no size or gap changes.
"""
import itertools, math

APPS = ("Netflix", "Prime", "YouTube", "Spotify", "Twitch", "Free My TV")
SOUND = ("Voice", "Movie", "Night", "Normal")
S = {"Power": 5, "Input": 3, "Home": 3, "Back": 2, "Ch+": 2, "Ch-": 2, "Mute": 2, "Touchpad": 2,
     "Play/Pause": 1, "Vol+": 1, "Vol-": 1, "Menu": 1, "Keyboard": 1, **{a: 3 for a in APPS}, **{s: 2 for s in SOUND}}
F = {"Touchpad": 5, "Back": 5, "Vol+": 4, "Vol-": 4, "Home": 3, "Play/Pause": 3, "Ch+": 3, "Ch-": 3, "Mute": 2, "Menu": 2,
     "Input": 1, "Power": 1, "Keyboard": 1, **{a: 1 for a in APPS}, **{s: 1 for s in SOUND}}
THUMB = (284, 665)
CUR = {
    'Back': (323, 447, 416, 503),
    'Ch+': (21, 376, 60, 428),
    'Ch-': (94, 376, 133, 428),
    'Free My TV': (287, 172, 416, 218),
    'Home': (220, 447, 313, 503),
    'Input': (333, 369, 416, 435),
    'Keyboard': (14, 447, 107, 503),
    'Menu': (117, 447, 210, 503),
    'Movie': (118, 310, 213, 352),
    'Mute': (21, 620, 133, 710),
    'Netflix': (14, 118, 143, 164),
    'Night': (217, 310, 312, 352),
    'Normal': (316, 310, 411, 352),
    'Play/Pause': (243, 369, 325, 435),
    'Power': (152, 369, 235, 435),
    'Prime': (151, 118, 279, 164),
    'Spotify': (14, 172, 143, 218),
    'Touchpad': (152, 515, 416, 815),
    'Twitch': (151, 172, 279, 218),
    'Voice': (19, 310, 114, 352),
    'Vol+': (21, 522, 133, 612),
    'Vol-': (21, 718, 133, 808),
    'YouTube': (287, 118, 416, 164),
}
SWAP = {
    'Back': (323, 447, 416, 503),
    'Ch+': (297, 376, 336, 428),
    'Ch-': (370, 376, 409, 428),
    'Free My TV': (287, 172, 416, 218),
    'Home': (220, 447, 313, 503),
    'Input': (195, 369, 278, 435),
    'Keyboard': (14, 447, 107, 503),
    'Menu': (117, 447, 210, 503),
    'Movie': (118, 310, 213, 352),
    'Mute': (21, 620, 133, 710),
    'Netflix': (14, 118, 143, 164),
    'Night': (217, 310, 312, 352),
    'Normal': (316, 310, 411, 352),
    'Play/Pause': (105, 369, 187, 435),
    'Power': (14, 369, 97, 435),
    'Prime': (151, 118, 279, 164),
    'Spotify': (14, 172, 143, 218),
    'Touchpad': (152, 515, 416, 815),
    'Twitch': (151, 172, 279, 218),
    'Voice': (19, 310, 114, 352),
    'Vol+': (21, 522, 133, 612),
    'Vol-': (21, 718, 133, 808),
    'YouTube': (287, 118, 416, 164),
}


def share(a, b):
    """The share of a's edge that b faces, if b is a direct neighbour of a; else 0."""
    ox, oy = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    gx, gy = max(a[0], b[0]) - min(a[2], b[2]), max(a[1], b[1]) - min(a[3], b[3])
    if ox > 0 and 0 <= gy <= 24:
        return ox / (a[2] - a[0])
    if oy > 0 and 0 <= gx <= 24:
        return oy / (a[3] - a[1])
    return 0


def risks(boxes):
    return {k: S[k] * sum(F[n] * share(b, c) for n, c in boxes.items() if n != k) for k, b in boxes.items()}


def reach(boxes):
    return sum(F[k] * math.dist(THUMB, ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)) for k, b in boxes.items() if k != "Touchpad")


def orders():
    """All 216 orders: channel pill side (2) x Power/Play/Input (6) x Keyboard/Menu/Home (6) x Mute's place (3)."""
    for side, g in (("channels on the inner side", CUR), ("channels on the side of the hand", SWAP)):
        slots = lambda keys, i: sorted((g[k] for k in keys), key=lambda b: b[i])
        mid, nav, vol = slots(("Power", "Play/Pause", "Input"), 0), slots(("Keyboard", "Menu", "Home"), 0), slots(("Vol+", "Mute", "Vol-"), 1)
        for m in itertools.permutations(("Power", "Play/Pause", "Input")):
            for n in itertools.permutations(("Keyboard", "Menu", "Home")):
                for v in (("Vol+", "Mute", "Vol-"), ("Mute", "Vol+", "Vol-"), ("Vol+", "Vol-", "Mute")):
                    boxes = dict(g)
                    boxes.update(zip(m, mid)); boxes.update(zip(n, nav)); boxes.update(zip(v, vol))
                    r = risks(boxes)
                    yield {"name": "%s; %s; %s, Back; volume %s" % (side, ", ".join(m), ", ".join(n), ", ".join(v)),
                           "risk": r, "total": sum(r.values()), "reach": reach(boxes), "boxes": boxes}


def under(boxes, key):
    """The keys right above `key` (the row over it), to say what sits over what."""
    b = boxes[key]
    return [k for k, c in boxes.items() if k != key and min(b[2], c[2]) - max(b[0], c[0]) > 0 and 0 <= b[1] - c[3] <= 24]


def show(label, o):
    r = o["risk"]
    print("%s: %s" % (label, o["name"]))
    print("  total %.1f, reach %.0f; Power %.1f, Home %.1f, Input %.1f, Mute %.1f; over Home: %s"
          % (o["total"], o["reach"], r["Power"], r["Home"], r["Input"], r["Mute"], ", ".join(under(o["boxes"], "Home"))))


if __name__ == "__main__":
    all_ = list(orders())
    before = next(o for o in all_ if o["name"] == "channels on the inner side; Power, Play/Pause, Input; Keyboard, Menu, Home, Back; volume Vol+, Mute, Vol-")
    low = min(o["risk"]["Power"] for o in all_)
    ties = [o for o in all_ if abs(o["risk"]["Power"] - low) < 1e-9]
    taken = min(ties, key=lambda o: o["total"])
    print("%d orders compared" % len(all_))
    show("Before (2.1.7)", before)
    show("Taken (lowest risk for Power, %d orders share it; then the lowest total)" % len(ties), taken)
    better = sum(o["reach"] < taken["reach"] - 1e-9 for o in all_)
    print("  reach: %d orders are nearer the thumb, %d share this reach" % (better, sum(abs(o["reach"] - taken["reach"]) < 0.5 for o in all_)))
    print("  channels %.1f and %.1f (before %.1f and %.1f), Menu %.1f (%.1f), Vol+ %.1f (%.1f)" % (
        taken["risk"]["Ch+"], taken["risk"]["Ch-"], before["risk"]["Ch+"], before["risk"]["Ch-"],
        taken["risk"]["Menu"], before["risk"]["Menu"], taken["risk"]["Vol+"], before["risk"]["Vol+"]))
    show("Lowest total of all", min(all_, key=lambda o: o["total"]))
    show("Lowest total with reach not worse than before", min((o for o in all_ if o["reach"] <= before["reach"]), key=lambda o: o["total"]))
