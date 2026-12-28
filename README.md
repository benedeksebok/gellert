# Gellert

[Download for Windows and Mac](https://github.com/benedeksebok/gellert/releases)


A top-down tank battle with bouncing shots, set in an abandoned greenhouse at night, on dark parquet between log walls. Made with Python and pygame-ce, without any external image or sound files.


## Screenshots

**Main menu**

![Gellert's main menu with the controls for both players and the high score](screenshots/Gellert%20screenshot%20001.png)

**In play: the aim line bounces off two walls**

![Level 6, Creeper: the player's tank and three enemies among the log walls](screenshots/Gellert%20screenshot%20002.png)

**Network game: start a new match or join one**

![The network game menu: name, new match, joining by IP address and matches found on the local network](screenshots/Gellert%20screenshot%20003.png)

**Network game: the host's lobby**

![The lobby with four player slots, the arena chooser with a small map, the host's local IP address and the rules](screenshots/Gellert%20screenshot%20004.png)

## Rules
- Destroy every machine. A single hit knocks you out.
- You start with 3 lives and get another after every 5th completed level. If you are destroyed, the enemies you have already beaten do not come back.
- **Ricochet** (*gellert* in Hungarian): a shot that bounces off a wall heats up. It pierces shields and scores double, but it can hit you too.
- You can drive through ponds, but every tank moves at a third of its speed there.
- Any shot or seed bomb breaks a planter crate; nothing breaks a log wall.
- Your shots bounce off two walls and fizzle out at the third.
- You can have 5 shots and 2 seed bombs on the level at once. Two shots cancel each other out.
- In two-player mode it is enough if one of you survives the level. You can hit each other too.
- There are 12 designed levels, followed by endless generated ones.

## Network game
2–4 players, free-for-all, without computer-controlled enemies, on levels made for this mode. A single hit knocks you out, and the last tank standing wins the round. The first to win 5 rounds wins the match. After 2 minutes the round is a draw.

1. One player chooses *New match* in the *Network game* menu.
2. On a local network the match appears in the other players' lists automatically. If it does not, they can enter the host's IP address shown in the lobby.
3. The host can choose an arena in the lobby with the left and right arrows, or by clicking them. Everyone in the lobby sees the choice, with a small map of the arena.
4. Once there are at least two players, the host starts the match with Enter. Nobody can join after that until the match is over and the host returns to the lobby.

**Arenas:** *Four Corners*, *Mirror Lake*, *Crate Depot*, *Inner Court*, *Between Ponds* and *The Cross*. The chosen arena is used in every round. *Random* brings a new one every round, and none comes back until all six have been played.

**During the match:**
- The bar at the top shows the time left in the round, and each player's ammunition and rounds won.
- P or Esc opens the *Leave?* panel, but does not pause the match: your tank stands still while the others play on.
- If a player leaves, the others carry on. If only one player remains, they return to the lobby. If the host leaves, the match ends for everyone.
- After the match the host can take everyone back to the lobby with Enter, to choose another arena or start again.

**Connection:**
- **Firewall:** on first launch, allow the game to accept incoming connections (Windows) or to access the local network (macOS).
- **Internet:** the host should forward TCP port 45454 on their router to their own computer and share their public IP address. If the internet provider does not give out a public address, a VPN (such as Tailscale) helps. A different port can be given as `address:port`.
- The connection is not encrypted. The host's computer only accepts connections while its lobby or match is open.
- Everyone needs the same version of the game. In a network game everyone uses Player 1's controls or a controller.

## Controls
| | Player 1 | Player 2 | Controller |
|---|---|---|---|
| Move | hold right button (towards the cursor), WASD | arrows | left stick |
| Aim | mouse | comma and period | right stick |
| Fire | left button, Space | Enter | right trigger (RT) |
| Seed bomb | middle button, E | right Shift | left trigger (LT) |
| Pause | P, Esc | P, Esc | Menu button |
| Aim line on/off | T | T | X |
| Sound effects on/off | M | M | LB |
| Music on/off | Z | Z | RB |
| Full screen | F | F | View button |

T: aim line, M: sound effects and engine sound, Z: music, F: full screen, P or Esc: pause.

Every player can use a controller:
- **One player, network game:** any connected controller drives your tank.
- **Two players:** with two controllers, the first one drives Player 1 and the second one Player 2. With only one, it drives Player 2, because Player 1 has the mouse. The keyboard and mouse keep working too.
- **Menus:** left stick or D-pad to select, A to confirm, B to go back. When paused, Y quits to the menu. In a network game, A on the name or address field opens an on-screen keyboard.
- The game pauses if a controller is disconnected (except in a network game).

## Saved progress
The high score, the unlocked levels and your name are kept in `save.json`, in your own user folder:
- Windows: `%APPDATA%\Gellert`
- macOS: `~/Library/Application Support/Gellert`

## Files
`main.py` window, gameplay, input · `ui.py` header, menu, panels · `world.py` rules and computer-controlled enemies · `levels.py` levels ·
`net.py` networking · `online.py` network screens · `pads.py` controllers · `art.py` graphics · `audio.py` sound and music · `test_world.py`, `test_net.py`, `test_pads.py`, `test_save.py` tests (`python3 -m unittest`) ·
`icon.png` icon, drawn by `make_icon.py`
