# Game design guide (Jarvis knowledge)

## Start with a design brief
Write these down before you build anything:
1. **Player fantasy**: what the player feels, such as "I'm a fast thief" or "I'm building a tiny city."
2. **Core loop**: the action repeated most often, such as move, collect, avoid, and reach the exit.
3. **Win and lose conditions**: how a session ends.
4. **Platform**: phone (touch), PC (keyboard), or both.
5. **Scope**: how many levels and features you can finish. Cut anything that isn't in the core loop.

## Core loop first
- Prototype the core loop as a rough, ugly version. If it isn't fun at that stage, polishing won't fix it.
- Add one mechanic at a time and test it after each one.

## Feedback
- **Every action needs a response**: a sound, a movement, or a visual change.
- **Reward the player** with coins, points, or progress that is visible on screen.

## Controls
- **Touch controls** need big buttons (about 60 pixels or more) and should sit where thumbs reach.
- **Keyboard controls** should use arrow keys and WASD.

## Difficulty and balance
- **Start easy**, then raise one variable at a time: speed, enemy count, or time limit.
- **Playtest with someone who hasn't seen the game.** Watch where they get stuck, not what they say.

## Scope for a first game
- A top-down collect-and-reach-exit game with 3 to 5 levels is a good first project.
- Build it for the browser first with make_web_game, since it runs on phones and PCs with no install.
- Build a PC version with the pygame template when you want a desktop program.

## Shipping
- **Phone**: open the game in the Jarvis app's Games list. On Android or iPhone, use the browser's Add to Home Screen.
- **PC**: export_build zips the project so you can copy it to your computer.
- **Share**: put the project on GitHub with github_push, so others can clone or download it.
