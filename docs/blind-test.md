# Blind test: with and without the plugin

Before a release, the owner compares tracks Claude made with this plugin and without it, at the
same loudness and without knowing which is which. Agents cannot listen: only the owner judges.

## 1. Make the tracks

Choose at least 3 requests of different kinds: a loop, a piece, and a melody given by the user.
For each request, start two new sessions, in two empty projects:

- one with the plugin, one without it (disabled or not installed);
- the same request, word for word, and the same answers if Claude asks something;
- the same model, and the same SoundFonts available;
- the first finished track of each session, not the best of several.

Put the tracks in `blind-tests/` at the root of this repository. Git ignores this folder: the
tracks, and any recording you bring, are never committed.

## 2. Make the page

```sh
python3 scripts/blind_test.py make blind-tests/page.html blind-tests/key.json --pair <with> <without> --pair <with> <without> --pair <with> <without>
```

In each pair, the track made **with** the plugin comes first. The script:

- lowers the louder track to the loudness of the other one. When a true peak is above -2 dBTP, both
  go down by the same amount, to stay under the limit of -1 dBTP once encoded. Nothing is limited,
  and your files are not changed;
- draws at random which track is A, and writes that only in the key file. `--seed <number>` repeats
  the same order: it is for trying the script, not for a real test;
- refuses a missing file, a silent one, or one shorter than 0.4 s.

Do not open `key.json` before you have answered.

## 3. Listen

Open `page.html` in a browser, or send it to your phone: it is one file and needs no network. On an
iPhone, turn silent mode off. Press A and B to switch at the same position, choose A, B or no
preference, and type a short reason. Once every pair has an answer, the page shows a text to copy:
save it as `blind-tests/answers.txt`. Reloading the page loses the answers.

Do not judge a pair you recognise, from its melody for example: answer "no preference" and say so
in the reason.

## 4. Count

```sh
python3 scripts/blind_test.py count blind-tests/key.json blind-tests/answers.txt
```

It prints the count: with, without, no preference. You may now open the key, to read which side each
reason is about.

## 5. Record and decide

Add a line to the table below, through a pull request: the date, the plugin version, the count and
the reasons, naming the tracks "with" and "without" instead of A and B.

A small count is an indication, not a proof: with 3 pairs, chance alone gives 3 to 0 for the plugin
one time in 8. A release where "without" wins needs the owner's explicit decision.

| Date | Plugin version | With | Without | No preference | Reasons |
|---|---|---|---|---|---|
