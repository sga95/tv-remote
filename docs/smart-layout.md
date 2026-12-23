# Smart: why the keys are where they are

Smart is the default layout, for a phone held and used with one hand. Two rules place every key:

1. **The touchpad sits under the resting thumb**, so the action used most (move the focus, OK) needs no reach.
2. **Keys that do harm when pressed by mistake sit away from the keys used most**, so a thumb that lands a little off does nothing worse than a step that one more press undoes.

This page records how each rule was applied, with the figures, so that a later change can be checked against the same rules.

<p align="center"><img src="smart-layout.jpg" alt="Smart before (2.1.7) and after (3.0.0), right hand. Before: channels, Power, Play/Pause, Input in one row, Power outlined in red with risk 41; Keyboard, Menu, Home, Back above the touchpad, Home with risk 43; Vol+, Mute, Vol- in the volume pill, Mute with risk 26. After: Power, Input, Play/Pause, channels, Power outlined in green with risk 15; Keyboard, Home, Menu, Back, Home with risk 23; Mute, Vol+, Vol-, Mute with risk 20; Input with risk 27 before and 23 after. Blue arrows show the main moves: Power and the channels swap ends of their row, Home and Menu swap, Mute goes to the top. A red circle marks where the thumb rests, on the centre of the touchpad in both" width="660"></p>

Left: Smart in 2.1.7. Right: after the reorder (3.0.0). The badges are the risk of a wrong press of the four keys that changed most: red 30 or more, amber 20 to 30, green under 20 (how it is computed: [below](#the-criteria)). The blue arrows are the main moves; Input also moves, next to Power. Power is outlined: red before, green after. The red circle is where the maintainer's thumb rests. Both at 430 x 932 CSS px, the screen of the maintainer's iPhone, right hand.

## 1. The touchpad under the thumb

**What the thumb does most.** Move the focus and OK: the touchpad does both (swipe, hold, tap). Then Back, the volume, Home, Play/Pause. So the touchpad gets the place under the thumb, and the others go around it in that order.

**Where it is:**

- Two thirds of the width, on the side of the hand that holds the phone; 300 px tall.
- Back just above it, at the edge on the side of the hand: the key used most after the touchpad, reached by bending the thumb up.
- The volume pill next to it on the inner side, as tall as the touchpad.
- The keys used less (apps, Sound, Power, Play/Pause, Input, channels) higher up, where the thumb goes only on purpose.
- **Hand: Left hand** mirrors the whole layout; app names and Sound keep their reading order.

**How low.** The maintainer tried each version on the phone and said what was still wrong. The positions below are measured in Chromium at the phone's size (430 x 932, with its safe areas); the 59 px come from the maintainer's screenshot of where the thumb rests:

| Version | Change | Touchpad (top to bottom, px of 932) | Centre |
| --- | --- | --- | --- |
| 2.1.5 | Smart added | 412-712 | 562 |
| 2.1.6 | 44 px gap under the apps (two dots of the touchpad; the dots are 22 px apart) | 456-756 | 606 |
| 2.1.7 | The whole remote, apps included, up to 59 px lower: the screenshot of where the thumb rests put it 59 px (about 2.7 dots) under the centre | 515-815 | 665 |

The 59 px come only from the height the screen has left: the remote never gets smaller and the page never scrolls for it. On a small screen (375 x 667) there is no height left and nothing moves.

## 2. Keys away from unwanted actions

**Why position matters here.** Every key but Keyboard acts when the finger lands on it, not when it lifts (it feels instant; Keyboard acts on the lift and only opens a panel on the phone). So a finger that lands on the wrong key cannot slide off to cancel: where a key sits is the only protection.

### The criteria

Each key has two scores, from 1 to 5.

**S, the harm of a wrong press:**

| S | Keys | What a wrong press does |
| --- | --- | --- |
| 5 | Power | The TV goes to standby. The remote cannot reach it again until it is on: someone has to find the TV's own remote or button. From 3.2.1 the key reads Standby and asks for a confirmation; the scores here are for the press itself. |
| 3 | Input, Home, the six apps | What is on screen goes away (another source, the home screen, another app); getting back takes several presses. |
| 2 | Back, Ch+, Ch-, Mute, the four Sound presets, a tap on the touchpad | A step away, undone with one or two presses. |
| 1 | Play/Pause, Vol+, Vol-, Menu, Keyboard | Undone with the same or the opposite key; Keyboard only opens a panel on the phone. |

**F, how often the key is used on purpose:** touchpad and Back 5; Vol+ and Vol- 4; Home, Play/Pause, Ch+ and Ch- 3; Mute and Menu 2; Input, Power, Keyboard, the apps and Sound 1.

**The risk of a key** = S of the key x the sum, over its direct neighbours, of F of the neighbour x the share of the key's edge that the neighbour faces. A direct neighbour is a key or the touchpad at most 24 px away, side by side or one above the other. In words: a key is at risk when it does harm and it borders keys that the thumb aims at often.

**Reach**, to make sure the frequent keys do not move away from the thumb: the sum over the keys of F x the distance of the key's centre from where the thumb rests. Lower is better.

### What was compared

Every order of the keys inside the slots they already had, so no space, gap or size changes: 2 x 6 x 6 x 3 = 216 orders.

- The channel pill on the inner side or on the side of the hand of the Power, Play/Pause, Input group (2).
- The order inside that group (6).
- The order of Keyboard, Menu and Home (6). Back stays at the edge on the side of the hand: it is the key used most.
- Mute at the top, in the middle or at the bottom of the volume pill, Vol+ always above Vol- (3).
- The touchpad, the volume pill, the apps and Sound do not move.

The rule to pick one: first the lowest risk for Power, the only key whose wrong press the remote cannot undo (6 orders share it); among those, the lowest total.

The positions are the boxes of the keys measured in Chromium at 430 x 932, with the iPhone's top and bottom safe areas (59 and 34 px). [`smart-layout-risk.py`](smart-layout-risk.py) holds those boxes and recomputes every figure on this page: `python3 docs/smart-layout-risk.py` (standard library only).

### The choice

| Row (right hand, left to right) | Before | After |
| --- | --- | --- |
| Under Sound | Ch, Power, Play/Pause, Input | Power, Input, Play/Pause, Ch |
| Above the touchpad | Keyboard, Menu, Home, Back | Keyboard, Home, Menu, Back |
| Volume pill (top to bottom) | Vol+, Mute, Vol- | Mute, Vol+, Vol- |

| Risk | Before | After |
| --- | --- | --- |
| Power | 41.3 | 14.7 |
| Home | 43.3 | 23.1 |
| Input | 26.8 | 22.6 |
| Mute | 26.0 | 20.4 |
| All keys | 281.8 | 249.5 (-11%) |
| Reach | 12478 | 12200 (frequent keys nearer the thumb) |

- **Power** is at the inner end of its row and borders only Input, Sound and Keyboard, all used rarely. Before, it bordered the channels and sat above Menu and Home.
- **Home** is no longer next to Back: Menu, which is harmless, is between them. A thumb that misses Back now opens a menu that Back closes.
- **Mute** is no longer between Vol+ and Vol-: a thumb that misses a volume key now lands on the other volume key.
- **The channels** go to the side of the hand, nearer the thumb.
- **The risk moves to harmless keys**: the channels from 4.0 and 6.1 to 12.8 and 12.0, Menu from 8.9 to 15.4, Vol+ from 8.1 to 11.0. All have S 1 or 2.

**Why not the lowest total.** The lowest of the 216 scores 244.4 in all (2% less), but it keeps Power next to the channels, the very problem this change fixes (Power 26.9), and it moves the frequent keys away from the thumb (reach 12635, worse than before). The lowest that does not move them away scores 245.9, but it puts Home under Power, so aiming at Home could turn the TV off (Power 24.7). The one taken: Power 14.7, the lowest of all; total 249.5; reach 12200, joint 5th of 216 (4 orders are nearer the thumb).

### Limits

- S and F are estimates, not measured on real use.
- The score counts direct neighbours only, not the path of the thumb between keys.
- What Input does depends on the TV: on some it opens a list of sources (Back closes it), on others it switches the source at once.
- Measured in Chromium with the iPhone's screen size; other phones have other sizes, so the figures move, but the order of the keys is the same on all of them.

## Checking a later change

Before moving a key in Smart:

1. Give it S and F with the tables above.
2. Measure the key boxes in Smart at 430 x 932 (the browser's `getBoundingClientRect`), put them in `smart-layout-risk.py` and run it: it gives the risk of each key, the total and the reach.
3. Keep the change only if Power's risk does not go up and the total and the reach do not get worse, or say in the CHANGELOG why.
