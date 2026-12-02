# HADEC tutorial

**English** | [Português](TUTORIAL.md) | [Back to the README](../README.en.md)

The pictures use an invented video and invented names.

## What's new in version 0.2.0

- **Preview on the main screen:** the VOD shows in the window itself. You drag the kill feed area over the frame, test the reading and can use the suggested area. See [step 3](#3-mark-the-kill-feed-area).
- **Split by match:** HADEC reads the match clock and saves each match's clips in its own folder, with the whole match if you want. See [Split by match](#split-by-match-optional).
- **Championship:** finds the kills of several players in a single analysis, joins kills by the same player made up to 30 seconds apart and saves one folder per player. See [Championship](#championship-optional).

## 1. Have the VOD on your PC

HADEC works with an **MP4** file you already downloaded. Use your own videos or videos you have permission to use.

Better quality means better reading: prefer 1080p.

## 2. Choose the video and the player

![Main window](img/1-main-en.png)

1. Drag the MP4 to the window or click **Choose…**. The VOD shows in the preview, on the left.
2. In **Analyze from** and **to**, keep the whole video or pick a part. A short part is good for a first test.
3. In **Nickname**, type the name as shown in the kill feed.
4. In **Other names**, put other nicks of the same person, separated by commas (optional).

**Tolerance** is the minimum similarity between the text read and the nickname. The default, 80, usually works. If kills are missing, lower it a little; if you get someone else's kills, raise it.

## 3. Mark the kill feed area

The kill feed area is marked on the preview itself. Until you mark it, a dashed suggestion is shown; if it already covers the kill feed, click **Use suggestion**.

1. Use the bar below the frame, or the time field next to it, to go to a point where the kill feed is visible.
2. Drag a rectangle over it. Fit every line, without much extra room: a smaller area is read faster.
3. Click **Test** and check the list below the preview:
   - **player's kill**: will be cut;
   - **ignored objective**: a structure or event, not counted;
   - **player's death** and **other line**: not counted.

**Save profile…** keeps the nick, the area and the seconds for next time.

## 4. Set the cuts

- **Before the kill** and **After the kill**: seconds on each side.
- **Merge nearby kills**: two kills in a row become one clip.
- **Create**: separate clips, a single video or both.
- **Output folder**: where the clips are saved.

### Split by match (optional)

A VOD usually has several matches. Turn on **Split by match** to give each one its own folder.

![Clock on the preview](img/2-clock-en.png)

1. Below the preview, in **Adjust**, click **Clock**. The green rectangle is now the one you drag.
2. Keep **Clock (recommended)** selected and drag a rectangle over the match clock, at the top of the screen. Click **Test**: it should show the time, such as `Read: 15:46`.
3. Use **Match code** only if the clock is not shown. The code is usually small and may be covered by the stream overlay.
4. Click **Kill feed** to go back to adjusting the kill feed area.

When exporting, HADEC reads the clock at each kill and creates folders such as `Match 1 - 2026-12-02`, with the date of the day you cut. Each match's clips go in its folder.

Check **Whole match** to also save the match from start to end (`Match 1 - full.mp4`). The **Before the kill** and **After the kill** seconds become a margin at the start and end. A whole match takes a lot of space: about 2 GB for 35 minutes at 1080p.

Only matches where the player made at least one kill are found.

### Championship (optional)

To put together a championship's best moments, with the kills of several players at once.

![Championship turned on](img/7-championship-en.png)

1. In **Cuts**, turn on **Championship**. The **Nickname** and **Other names** fields make way for **Players**.
2. Write one player per line. If the kill feed tends to read a name another way, add the other spellings after a comma, on the same line: `ALECRIM, ALECR1M`. The first name is the one used for folders and files.
3. Click **Test** on the preview: each line says whose kill it is, such as `TROVAO → ALECRIM: kill by TROVAO`.
4. Analyze just once. At the end, the count is per player: `ALECRIM 3 kills, TROVAO 1, VENTANIA 1 (3 clips).`

Kills by the same player up to 30 seconds apart become a single clip, good for multikills. Kills by different players are never joined. That is why **Merge nearby kills** stays off while Championship is on.

Each player gets a folder with their clips:

```
Clips/
  ALECRIM/  ALECRIM_01_00h00m12s_3kills.mp4
  TROVAO/   TROVAO_01_00h00m22s_ALECRIM.mp4
```

With **Split by match**, the player folders go inside each match's folder. With **Create → Single video**, each player gets their own (`ALECRIM_todas.mp4`). In the review, the **Player** column shows whose kill each one is, and **Add kill here** asks which player it belongs to.

Use **Save profile…** to keep the list for another day of the championship. If you forget a player, add the name and analyze again.

## 5. Analyze

Click **Analyze** and follow the progress. You can cancel: the kills already found are kept.

At the end, HADEC tells you how many kills it found and asks:

![Question](img/3-question-en.png)

- **Cut all**: exports everything.
- **Confirmed only**: shown when there are doubtful kills, and leaves them out.
- **Choose which…**: opens the review.
- **Not now**: the analysis is saved. To return to it, use **File → Open previous analysis…**.

A kill is **doubtful** when the name was read with little certainty. Check it before cutting.

## 6. Choose and adjust the kills

![Review](img/4-review-en.png)

- Click a kill to see the moment in the video.
- Uncheck **Cut** on the ones you don't want.
- Change the seconds **Before** and **After** for each one.
- One is missing? Stop the video at that moment and click **Add kill here**.
- **Real start** shows where the cut begins. It is the previous keyframe, so no quality is lost.

Click **Export marked**.

## 7. Done

![Exported](img/5-exported-en.png)

Click **Open folder** to see the clips. The original video is not changed, and existing files are not replaced.

## Make it faster

![Settings](img/6-settings-en.png)

In **Settings → Settings… → Analysis**, change **Text reading (OCR)** to **Graphics card (GPU)**. If the card fails or is slower, HADEC uses the CPU and tells you.

## Common problems

| Problem | What to do |
|---|---|
| No kills found | Check the nickname and the area with **Test**. The result shows the most read names. |
| "No clock found; the clips were saved straight in the folder" | In **Adjust → Clock**, check the area with **Test**. If the stream overlay covers the clock, use **Match code**. |
| Championship: a player got no kills | Stop the preview at a moment when they get a kill and click **Test**. Add the name as it was read after a comma, on their line. |
| Championship: the kill went to the wrong player | Very similar names get mixed up. Raise **Tolerance** a little or add the other spellings of the right name. |
| Championship: I forgot a player | Add the name to the list and analyze again. The previous analysis stays saved. |
| A structure counted as a kill | Add the text, as shown in the kill feed, to **Ignored objectives**. |
| Your game is not in Portuguese | Add the objective names in your language to **Ignored objectives**. |
| The kill feed moves during the VOD | Analyze it in parts and mark the area in each one. |
| "ended early" | The file may be incomplete: download it again. |
| The program closed by itself with the GPU on | Open it again, go back to **CPU** and update the card's driver. |
| Windows warned when installing | The installer is not signed. Check the SHA-256, as the [README](../README.en.md) explains. |
