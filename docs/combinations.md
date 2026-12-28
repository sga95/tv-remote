<sub>[SGA SecRemote](../README.md) / [Docs](README.md) / Key combinations</sub>

# Key combinations: every key after every other key

A key can work alone and fail after another one. `test_combos.py` opens the real page in a real browser, taps it like a phone, and compares what reaches the TV with the word written on each key.

```
python3 test_combos.py
```

**You should see** ten lines and `nothing found in ...`. It needs Python and Chrome (or Chromium), on Linux or macOS: no package, no TV, no network.

## What it presses, and how long it takes

Measured on 2026-12-27 on a computer with four processors.

| Part | What it does | Seconds |
| --- | --- | ---: |
| `walk` | 3,537 pairs of keys in the five layouts, each key right after each other one | 16 |
| `lg` | 1,901 pairs on the page of an LG TV, where the keys that are off must send nothing | 10 |
| `hands` | 487 gestures (twice in a row, sliding off, a scroll begun on a key, a touch the phone takes back) and 2,231 pairs of two fingers | 48 |
| `panels` | 121 pairs of switches, each time waiting for the TV: page and TV must agree | 27 |
| `questions` | the ten questions before a critical button, five answers each: only the red button is a yes | 31 |
| `volume` | eight ways to touch the volume bar, with one finger and with two | 9 |
| `typing` | text, then each of 24 keys at once; 64 pairs of edits: the TV's field must match the phone's | 5 |
| `busy` | each of eight switches at work, and its whole panel tapped twice | 5 |
| `off` | 21 keys and four switches with the TV off, then on again | 3 |
| `screens` | five layouts and the left hand on 60 sizes of screen, from a closed folding phone to a 4K monitor: nothing cut, nothing over something else, the remote in one screen; then turned, resized, and with the keyboard open | 16 |

More than 8,400 combinations and 360 looks at the screen in about 80 seconds, because the parts that only wait run side by side. It runs on every push to a pull request, and on main and before a release when those files have not been tried yet.

To press each of `n` keys after each other one takes `n x n` presses, not twice as many: the order is chosen so that every press ends one pair and starts the next.

## What it found the first day

All fixed in 3.4.1. None had been noticed in daily use.

| What happened | Why |
| --- | --- |
| Text typed on the phone, then Home at once: Home reached the TV first and the letters after it, on another screen. With Prime Video, where the text opens its search, Prime would have opened again by itself. | The letters wait 0.4 s; the keys of the remote did not wait for them. |
| A second finger that only touched the volume bar moved the volume: from 20 to 30, or down to 7. | The bar followed any finger. Now it follows the first one, like the touchpad. |
| A very quick swipe on the touchpad could count as OK. | Its last movement was told only when the finger left, and was not looked at. |
| After a tap and a very quick swipe the page itself could scroll, and the next taps landed on other keys. | The touchpad trusted the style of the page to stop that. Now it takes the whole touch. |

One more was seen in the pictures taken while the screens were checked: with the left hand chosen, the Smart layout wrote `+Vol` and `-Ch`, because the mirrored page also read the words from right to left.

And one that works though nobody planned it: with a finger resting on the touchpad, pushed to one side, the TV keeps scrolling while another finger changes the volume or presses any other key. Seen in this test, not yet on a real TV.

## The same in every browser

Checked by hand on 2026-12-27, not at every push. The same page in the three engines that all browsers are made of, at phone width: position, size, colours, letters and borders of 1,008 elements, in the five layouts and with the question open.

| Engine | Browsers | Against Chrome 158 |
| --- | --- | --- |
| Blink | Chrome, Brave and Edge on Android and on a computer | the reference |
| WebKit (WebKitGTK 2.52) | Safari, and every browser on the iPhone, Brave too | the same colours; the small words of Future and 90s up to 7 px wider, inside their keys |
| Gecko (Firefox 162) | Firefox | no difference in style; the page behind the question is dark but not blurred |

The letters are the ones of the device, so they change from phone to phone. A real iPhone was not used.

## What it does not tell

- The TV is a stand-in: what a real Android does with a command is the work of the [virtual TVs](virtual-tvs.md), and what a real app does with a key is seen only on a real TV.
- The browser that is tapped is Chrome, by a program. A phone's own habits (its keyboard, its gestures at the edge of the screen) are not in it.
- **Known, and left as it is**: the keys act when the finger lands, so a scroll that begins on a key also sends that key. The switches below the remote act on release, and a scroll never flips them.
