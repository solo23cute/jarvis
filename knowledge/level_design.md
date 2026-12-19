# Level design guide (Jarvis knowledge)

## Core rules
- **Teach, test, twist.** Introduce one mechanic in a safe space, test it in a slightly harder space, then combine it with another.
- **Make the goal visible.** Players should see where they're going within the first few seconds.
- **Pace the level.** Alternate tension (danger, tight corridors) with rest (open rooms, rewards).
- **Always check that the level can be finished.** Jarvis's design_level tool checks that the start can reach the exit.

## Top-down layouts
- **Rooms and corridors.** Use a few rooms joined by corridors. Keep corridors 1 to 2 tiles wide.
- **Loops beat dead ends.** A second route back gives players choices and makes the level feel bigger.
- **Use obstacles to shape choices.** Pillars and walls can make players pick a fast or safe route.
- **Put coins off the main path** so exploring is rewarded.

## Platformer layouts
- **Gaps must be jumpable.** Design for the jump height and distance the player actually has.
- **Rise gradually.** Step up in small increments, then give the player a break.
- **Mark hazards clearly** with colour or shape, and place them after the player has seen the mechanic.
- **Put a checkpoint** every 20 to 40 tiles on longer levels.

## Difficulty curve
- **Level 1**: one mechanic, no danger. Level 2: that mechanic plus a small challenge. Later levels combine mechanics.
- **Boss or big reward at the end** of each world.

## Checklist before shipping
- [ ] The level can be finished (design_level checks this).
- [ ] The start and exit are easy to find.
- [ ] Coins and rewards are placed where players will explore.
- [ ] A new player can finish level 1 without reading instructions.
