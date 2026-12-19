# Gellert

[Letöltés Windows-ra és Mac-re](https://github.com/benedeksebok/gellert/releases)


Felülnézetes, pattogós tankcsata egy elhagyott, éjszakai üvegházban, sötét parkettán és rönkfalak között. Python és pygame-ce, külső kép- és hangfájlok nélkül.

    pip install "pygame-ce>=2.5.2"
    python3 main.py

## Képernyőképek

**Főmenü**

![A Gellert főmenüje a két játékos irányításával és a rekorddal](screenshots/Gellert%20screenshot%20001.png)

**Játék közben: a célzóvonal két falról pattan vissza**

![A 6. pálya, Kúszónövény: a játékos tankja és három ellenfél a rönkfalak között](screenshots/Gellert%20screenshot%20002.png)

**Hálózati játék: új játszma indítása vagy csatlakozás**

![A hálózati játék menüje: név, új játszma, csatlakozás IP-cím alapján és a helyi hálózaton talált játszmák](screenshots/Gellert%20screenshot%20003.png)

**Hálózati játék: a házigazda váróterme**

![A váróterem négy játékoshellyel, a házigazda helyi IP-címével és a szabályokkal](screenshots/Gellert%20screenshot%20004.png)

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

## Hálózati játék
2–4 játékos, mindenki mindenki ellen, gépi ellenfelek nélkül, külön erre készült pályákon. Egyetlen találat kiiktat, a kört az utolsó talpon maradó nyeri. Az győz, aki előbb nyer 5 kört. 2 perc után a kör döntetlen.

1. Az egyik játékos a *Hálózati játék* menüben az *Új játszma* gombot választja.
2. Helyi hálózaton a többieknél a játszma magától megjelenik a listában. Ha nem, írják be a házigazda váróteremben látható IP-címét.
3. Ha legalább ketten vannak, a házigazda Enterrel indít.

- **Tűzfal:** az első indításkor engedélyezd a játéknak a bejövő kapcsolatokat (Windows), illetve a helyi hálózat elérését (macOS).
- **Internet:** a házigazda a routerén továbbítsa a 45454-es TCP-portot a saját gépére, és a nyilvános IP-címét adja meg. Ha a szolgáltató nem ad nyilvános címet, egy VPN (például Tailscale) segít. Más portot `cím:port` alakban lehet megadni.
- A kapcsolat nem titkosított. Csak addig fogad csatlakozást, amíg a játszma fut.
- Mindenkinél a játék azonos verziója kell. Hálózaton mindenki az 1. játékos irányítását vagy kontrollert használ.

## Irányítás
| | 1. játékos | 2. játékos |
|---|---|---|
| Mozgás | jobb gomb nyomva tartva (a kurzor felé), WASD | nyilak vagy bal kar |
| Célzás | egér | vessző és pont vagy jobb kar |
| Lövés | bal gomb, szóköz | Enter vagy RB / A |
| Magbomba | középső gomb, E | jobb Shift vagy LB / B |

T: célzóvonal, M: hangeffektek és motorhang, Z: zene, F: teljes képernyő, P vagy Esc: szünet.
Egy játékos módban a kontroller az 1. játékost irányítja.

## Fájlok
`main.py` ablak, játékmenet, bemenet · `ui.py` fejléc, menü, panelek · `world.py` szabályok és gépi ellenfelek · `levels.py` pályák ·
`net.py` hálózat · `online.py` hálózati képernyők · `art.py` grafika · `audio.py` hang és zene · `test_world.py`, `test_net.py` tesztek (`python3 -m unittest`) ·
`icon.png` ikon, amelyet a `make_icon.py` rajzol
