---
name: ig-hook
description: >-
  Write the on-screen text for a visual that has no voice - the cards over a
  stock or b-roll clip (including 3 to 7 second Reels that are hard to skip)
  and the cover line over a carousel photo - scored, timed against the clip,
  and written out as a card spec a video or slide builder can read. Use when
  the user has footage or a photo and needs "text to put on this", "a hook for
  this clip", "overlay text", "what do I write on the video", "a short reel
  from b-roll", or a carousel cover over a picture.
---

# ig-hook

The picture carries the mood. The text carries the point. This skill writes
the text for visuals with no voice: a stock clip under a Reel, a photo under a
carousel cover. If the user is going to talk on camera, that is `/ig-reel`.

One tool lives here and it runs:

```bash
python3 overlay.py cards.txt --seconds 5 --kind reel --space top --subject "toddler pulling books off a shelf"
python3 overlay.py cards.txt --kind cover --space bottom
python3 overlay.py cards.txt --seconds 5 --json spec.json        # the winner's card spec
```

`cards.txt` holds one card per line, and options are separated by a line of
three dashes.

## Before you write

1. Read `~/.claude/instagram/voice.md`. The words have to sound like the user,
   even when nobody says them out loud.
2. Know the visual: what it shows in plain words (the subject), how long it
   runs, and where it has room for text (top, middle or bottom). If the user
   keeps a library with those fields, read them from there.
3. Read `short.json` in this folder: 12 text-over-footage formats, each with a
   template, an example, what it is for and how it gets ruined. Also read
   `../ig-reel/hooks.json`. Its 26 formulas work on screen too, through their
   `on_screen` versions.
4. If `~/.claude/instagram/swipe.md` exists, read it. It holds the user's own
   evidence of what is working in their niche.

## The shape

```
3 to 7 s Reel    ONE card, or a hook and a payoff. The replay is part of the
                 design: the last card leads back into the first.
8 to 15 s Reel   a hook, one or two beats, a payoff. Three cards at most.
Carousel cover   one line over the photo, ten words at most. It promises the
                 swipe, and the slides deliver it in order.
```

## The loop

1. **Pick three formats that fit the visual.** Use three different formats,
   not three rewrites of one. A calm clip suits a confession or a number. Chaos
   footage suits a "said no one ever" or a "wait for it" timed to the moment.
2. **Write three options**, each 1 to 3 cards.
3. **Score them** with `overlay.py`, passing the clip's length and its subject
   so it can catch a card that just describes the picture. Fix every check
   under 55 before showing anything.
4. **Humanize the winner** with `/ig-human`. On-screen text is short, so a
   stock phrase stands out.
5. **Write the spec** with `--json`. It holds the cards with their start and
   end times, plus the position. That file is what the builder reads.
6. **Print** the options, ranked with their scores, and then:

```
HOOK READY
format:     Night 1 vs Night 400 (short.json #2)
cards:      2, over 5.0 s, top of the frame
score:      72 STRONG
humanizer:  PASS
spec:       spec.json
caption:    run /ig-caption next
```

## Rules

- **The hook card is on screen at frame 1, at six words or fewer.**
- **Say what the picture cannot.** A card that names what is on screen is a
  wasted card. `overlay.py` flags a hook that mostly repeats the subject.
- **One idea per Reel.** If the cards need a fourth, it is a carousel.
- **Stock footage shows strangers. Never present them as the user's
  customers, family, students or results**, and never imply they endorse
  anything. Stock licences forbid it (Pexels: "Do not imply endorsement of
  your product by people or brands"; Pixabay: no misleading use). A card like
  "This family reads with us every night" over a stock clip is out. A line
  about the viewer's own night is fine.
- **Never invent a number.** A number card only uses figures the user has on
  record. If none fits, use a different format.
- **Read time is an assumption.** `overlay.py` uses about 3 words a second
  plus half a second a card. Say so, and tune it from the user's retention
  graph once there is one.
- **Never publish.** This skill writes text and a spec. The user, or their
  builder, makes the post.
