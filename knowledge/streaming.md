# Streaming guide (Jarvis knowledge)

Platform rules, fees, and limits change often. Check each platform's help page before you rely on a number.

## Platforms
- **Twitch**: the biggest home for live gaming and talk. Strong chat, emotes, and community tools.
- **YouTube Live**: good for long streams. Streams are saved to your channel afterwards and can be found in search.
- **Kick**: gaming-focused, with its own creator revenue terms. Verify the current split.
- **Facebook Live and Instagram Live**: reach people who already follow you. Good for mobile viewers.
- **TikTok LIVE**: short-video audience. Has eligibility rules (age and follower requirements), so check them.

## Software
- **OBS Studio**: free and open source. The standard choice. Scenes, sources, filters, and hotkeys.
- **Streamlabs Desktop**: free. Built-in alerts and widgets, which suit beginners.
- **Browser Sources**: OBS can show any web page, which is how overlays, alerts, and chat boxes are added.

## Multistreaming (one stream, many platforms)
- **Option 1, a multistream service**: Restream or StreamYard sends one feed to many platforms and can merge chats. Free tiers have limits, so check them.
- **Option 2, direct from your PC**: a free OBS plugin such as obs-multi-rtmp sends the stream to each platform yourself.
- **Upload is the limit.** Sent directly, each destination needs roughly the full bitrate. Three platforms at 6,000 kbps need about 18,000 kbps of upload. If your connection can't cope, use a service.
- **Use one shared setting.** Pick a bitrate and a keyframe interval that every destination accepts. A keyframe interval of 2 seconds is a common choice.
- **Check the terms.** Some platforms limit or restrict simulcasting, so read the rules first.

## Starting settings (verify against each platform)
- **1080p60**: about 6,000 kbps video. **720p60**: about 4,500 kbps. **720p30** on a weaker upload: about 3,000 kbps.
- **Encoder**: NVIDIA NVENC, AMD AMF, and Apple VideoToolbox use the GPU and save CPU. x264 uses the CPU and can look better on a strong PC.
- **Bandwidth test first.** Leave about 30% headroom on your upload speed.
- **Audio**: AAC at 160 kbps, 48 kHz.
- **Mic levels**: aim for peaks around -6 dB. Add a noise suppression filter, a noise gate, and a compressor.

## Production basics
- **Scenes**: Starting Soon, Main, Be Right Back, and Ending. Switch between them with hotkeys.
- **Overlays**: a LIVE badge, a timer, a lower-third for the title, a webcam frame, and a chat box. Keep them off the game's HUD.
- **Webcam**: use a chroma key or background-removal filter, and frame the camera with headroom.
- **Test first**: stream privately or unlisted. Record locally as a backup.
- **Pre-stream checklist**: test audio, check the scene, check the bitrate, check the title and category, and close notifications.

## Growing an audience
- Keep a consistent schedule that viewers can find.
- Cut short clips from long streams for TikTok, Shorts, and Reels.
- Talk to chat by name, and use alerts and rewards to make people feel seen.
- Use clear titles and strong thumbnails. See the design guide.
- Collaborate with other streamers in your niche.

## Platform setup from your phone or PC (check each site for current steps)
- **Twitch:** open the Twitch app or twitch.tv, sign in, tap your profile > Creator Dashboard > Stream Manager > Settings > Stream, then copy the Primary Stream Key. In the streaming app of your choice, pick Twitch as the destination, paste the key, and set the server to the nearest Twitch ingest server. Use Streamlabs or OBS on a PC for scenes and alerts; on a phone the Twitch app's built-in "Live" or Streamlabs Mobile works.
- **YouTube:** sign in, then YouTube Studio > Create > Go live. Live streaming needs a 24-hour wait after you enable it on a new account. Copy the stream key, pick RTMPS as the protocol, and paste the key into your app.
- **TikTok:** LIVE needs the account to meet TikTok's age and follower rules. Open the TikTok app, tap + > LIVE, then connect a streaming app under LIVE settings for desktop or console streaming. Copy the key it gives you and paste it into your streaming app.
- **One feed to many (free tiers):** make a free Restream or StreamYard account, add each destination by connecting the site account, then copy the single custom RTMP server and key into your phone or PC streaming app. Free tiers limit destinations, watermark, and stream length, so check them before you go live.
- **Streamlabs Mobile** (free): streams from your phone camera or screen to Twitch and YouTube. Good choice when you want to stream a mobile game.
- **Sound and look:** ring light or a window in front of you, a cheap lav or USB mic, 16:9 camera, and a clean background. Keep your stream title short and your tags specific.
