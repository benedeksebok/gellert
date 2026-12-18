# Gellert

[Letöltés Windows-ra és macOS-re](https://github.com/benedeksebok/gellert/releases)


Felülnézetes, pattogós tankcsata egy elhagyott, éjszakai üvegházban, sötét parkettán és rönkfalak között. Python és pygame-ce, külső kép- és hangfájlok nélkül.

    pip install pygame-ce
    python3 main.py

## Képernyőképek

**Főmenü**

![A Gellert főmenüje a két játékos irányításával és a rekorddal](screenshots/Gellert%20screenshot%20001.png)

**Játék közben: a célzóvonal két falról pattan vissza**

![A 6. pálya, Kúszónövény: a játékos tankja és három ellenfél a rönkfalak között](screenshots/Gellert%20screenshot%20002.png)

## Szabályok
- Lődd ki az összes gépet. Téged egyetlen találat is kiiktat.
- 3 élettel indulsz, és minden 5. teljesített pálya után kapsz még egyet. Ha kilőnek, a már legyőzött ellenfelek nem térnek vissza.
- **Gellert:** a falról visszapattant lövés felizzik. Áttöri a pajzsot, és dupla pontot ér, de téged is eltalálhat.
- A tavon át lehet hajtani, de ott minden tank harmad sebességgel halad.
- A növényládát bármelyik lövés vagy magbomba széttöri, a rönkfalat semmi.
- A lövésed két falon pattan meg, a harmadiknál elenyészik.
- Egyszerre 5 lövésed és 2 magbombád lehet a pályán. Két lövedék kioltja egymást.
- Két játékos módban elég, ha az egyikőtök túléli a pályát. Egymást is eltalálhatjátok.
- 12 tervezett pálya van, utána végtelen, generált pályák jönnek.

## Irányítás
| | 1. játékos | 2. játékos |
|---|---|---|
| Mozgás | jobb gomb nyomva tartva (a kurzor felé), WASD | nyilak vagy bal kar |
| Célzás | egér | vessző és pont vagy jobb kar |
| Lövés | bal gomb, szóköz | Enter vagy RB / A |
| Magbomba | középső gomb, E | jobb Shift vagy LB / B |

T: célzóvonal, M: hang, F: teljes képernyő, P vagy Esc: szünet.
Egy játékos módban a kontroller az 1. játékost irányítja.

## Fájlok
`main.py` ablak, játékmenet, bemenet · `ui.py` fejléc, menü, panelek · `world.py` szabályok és gépi ellenfelek · `levels.py` pályák ·
`art.py` grafika · `audio.py` hang és zene · `test_world.py` tesztek (`python3 -m unittest`) ·
`icon.png` ikon, amelyet a `make_icon.py` rajzol
