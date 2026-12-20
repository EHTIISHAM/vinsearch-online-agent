# Playbook: ETKA (Audi, Volkswagen)

## Open and enter the VIN
- Tile → language dialog → OK → splash screen with a **"Direct access"** field. Type the VIN there, read it back, press Enter.
- **After Enter, wait for the answer.** The decode can take 5–10 seconds. Right after Enter, ETKA may show the EPC screen with an EMPTY FI SEARCH box and no popup yet: that is NOT an answer. Call `wait` for 5 seconds and look again. Only two things are an answer: the **Vehicle Identification** popup (VIN known: press OK) or an **"Error – Chassis number unknown"** popup.
- **Search the VIN ONCE.** If the "Chassis number unknown" popup appears and the VIN was typed correctly, the VIN is not in ETKA. Do not type it again in FI SEARCH or any other box (that only starts a 2-minute VINOPEN+ lookup that ends the same way). Press OK and go straight to the "Chassis number unknown" section below.
- A **Vehicle Identification** popup shows model, production date, model year, engine, gearbox, paint. Press **OK**. (A checkbox label may be in Russian: ignore it.)
- Market tabs (BRAZIL, MEXICO, ARGENTINA, LOCAL MARKET, …): the VIN selects the market. Leave it, but check it fits the card's note (e.g. "local market", "Brasil").
- The decoded model can differ from the card (a "Gol" can be a "Voyage"): trust the decode.
- A purple **"VINOPEN+"** splash after Enter means ETKA did not know the VIN and is asking an online service. It takes up to 2–3 minutes: call `wait` (30 s at a time) until it goes away. Do not close the window. It ends with the Vehicle Identification popup or with "Chassis number unknown".

## Once the VIN is decoded: keep the car
- The blue bar at the bottom shows **CHASSIS NO** with the VIN while ETKA filters for this car. Everything you open from now on is filtered: that is what greys out the rows that do not fit.
- **Never type the VIN again** in this case, and never switch to choosing the model by hand for a VIN that ETKA has decoded: the hand-picked route loses the filter and gives the wrong versions.
- **Do not click the EPC tab** or empty space around the lists during a lookup: that can send ETKA back to its start screen. To go back one screen (diagram → illustration list), use the **◄ back arrow** in the toolbar at the top right.
- If ETKA did fall back to its start screen anyway: type the VIN once in FI SEARCH, read it back, press Enter, OK on Vehicle Identification. If that gives an error, the usual cause is a typo: read it back, fix it, try once more.

## "Chassis number unknown" (VIN not in ETKA)
Some VINs are simply not in ETKA's data (seen with Audi Q3 2021, Q5 2017, Q5 2024). Once you have read the VIN back and it was typed correctly, do NOT search it again, do not try the other VIN box and do not reopen ETKA: the answer will not change. Choose the vehicle by hand instead:
1. Press OK on the error. After a failed search ETKA shows the VW logo at the top left even in the "ETKA Audi" window: click that logo, a brand column opens (VW, SEAT, ŠKODA, Audi, Porsche); click the card's brand.
2. Market tab: BRAZIL for a VIN starting with 9BW (VW made in Brazil: Gol, Voyage, Saveiro, Polo, T-Cross, Nivus…) or when the card says "Brasil"; otherwise LOCAL MARKET unless the card names another market.
3. In the MODEL list click the model (e.g. "AQ5 Audi Q5", "AQ3 Audi Q3", "A6 …"). Use the card's model and the VIN: characters 7-8 are the type code (F3 = Q3 2019+, 8R = Q5 2009-2017, FY = Q5 2017+, 4G = A6 2011-2018).
4. In MODEL YEAR click the year whose letter is the VIN's 10th character (C=2012, H=2017, M=2021, R=2024; the list shows the letters).
5. In RESTRICTIONS double-click the row that fits the VIN: rows look like ">> 8R-H-150 000" (type 8R, year H, up to chassis number 150 000) or "FY-H-000 001 >>". The chassis number is the VIN's last 6 digits. If several rows fit, take the most likely one and say so in the reason.
6. MAIN GROUP SELECTION appears (1 Engine … 6 Wheels, brakes, 8 Body, 9 Electrics, 0 Accessories). Go to the part as in "Navigate without a VIN" below.
7. Without a VIN, ETKA does not grey out rows for this car, so the same part appears in several positions and versions. **Scroll the parts list to its END before reporting** and collect every DIFFERENT part number for this part and side. Example (A6 2012, front lower grille left): position 5 "6G1 319 978 A" (for models with fog lamps) at the top, position 8 "6G1 319 978" (no A) much further down: both belong in the answer. Rows that repeat the same number for other engines count once. Check the MODEL column (PR codes), REMARK and dates to choose the best one; rows for special editions (e.g. "LAST EDITION", sport or limited models) or for other years go last unless the card names them. **Always report DOUBT** (never FOUND): best code in `code`, every other code that could fit in `alternatives`, and start `reason` with "VIN not in ETKA (Chassis number unknown); chosen by model <model>, year <year>, restriction <row>".

## Where parts are: the groups
VW/Audi part numbers tell you where the part is: in "7U7 457 382 BD" the middle group 945 means main group (MG) 9, subgroup (SG) 45, and its illustrations are numbered 945-000, 945-010… Illustration NAMES (in the lists) say what is inside: read them.

| Group | What is in it | AREA where it was seen (VIN decoded) |
|---|---|---|
| 121 | radiator, coolant hoses | not seen yet: use MG/SG |
| 601 | wheels, hub caps, wheel bolt covers | Wheels/tyres |
| 807 | bumpers front and rear, bumper covers, bumper grilles ("air guide grille"), brackets and guide profiles, reinforcements | Front body (front), Rear body (rear) |
| 821 | front wing (fender panel, sheet metal) and its small pieces; on many models also the front **wheel housing liner** (illustration named "wheel housing liner front") | Front body |
| 823 | bonnet, hinges, bonnet lock | Front body |
| 827 | tailgate / boot lid, its lock | Rear body (likely) |
| 831 / 833 | front door / rear door (shell) | Front door / Rear door (likely) |
| 837 / 839 | front door / rear door: lock, outer handle, window regulator | Front door / Rear door (likely) |
| 853 | emblems, lettering, mouldings, trim strips, sill trims; on some crossovers also the wheel-arch trims ("wheel cover") and the textured door trims ("cover for door") together in one illustration | Front body, Front door, Side body |
| 854 | wheel arch trims (plastic flares), sill trims, side protection strips (on the models that do not have them in 853) | Side body (likely) |
| 857 | exterior mirrors (glass, cap, housing) | Front door |
| 919 | parking sensors (park distance control) | not seen yet: use MG/SG |
| 941 | headlights, fog lights | Lighting |
| 945 | tail lights, tail lights for rear lid, rear reflectors, third brake light, number plate light | Lighting |
| 955 | wipers, washer system | not seen yet: use MG/SG |
| 959 | radiator fan, electric motors | not seen yet: use MG/SG |

If a part is not where the table says, open the AREA that matches where the part sits on the car and read the illustration names: they name the parts.

## Navigate (VIN decoded): use the AREA list
1. Left **AREA** list (Front body, Front door, Side body, Rear body, Lighting, Wheels/tyres, …): click the AREA → its illustrations appear on the right (ILL-NO + name). That list is often longer than the screen: if the illustration you want is not in view, scroll THAT list down (pointer over it) and read the rest of the names before trying another AREA or the dropdowns. Several illustrations of one group (e.g. 853-000, 853-010, 853-020) follow each other: when you see one, the next ones are just below.
2. **Double-click** the illustration → a small **"Detail Headlines"** popup lists one or more headlines.
3. **Double-click the headline's text** → diagram plus parts list. The list holds EVERY position of the illustration; the headline only decides where the list starts. If the popup has two headlines you need (e.g. a wheel-arch trim and a door trim), open the first one and scroll down the same list to the second: do not go back to open the other headline. The remote screen is slow: if nothing seems to happen, call `wait` for 2 seconds and look before clicking again. If it still shows the popup, double-click the headline text once more. Do not press Enter and do not close the popup to go looking in other views.
4. Done with this diagram: **◄ back arrow** (top right) → back to the illustration list of the same AREA.
- This route takes 2–3 clicks per part. Use it first.
- Only if the AREA lists do not show the group at all: pick the main group in the **MG** dropdown at the top, then the subgroup in the **SG** dropdown (MG 8, SG 54 → illustrations 854-xxx), then double-click the illustration. These dropdowns are fiddly: check after each pick that the box shows the number you wanted. Do not scroll the big MAIN GROUP SELECTION thumbnail grid or the subgroup list for long: if you are scrolling more than twice, go back to the AREA list.

## Navigate without a VIN (after the "Chassis number unknown" route)
- Pick the group from the table above, then: single-click the main group, single-click the subgroup (or use the MG and SG dropdowns at the top), then double-click the illustration. If a double-click brings an error popup, press OK and single-click instead.
- Do not drag scrollbars or scroll the diagram to find a group: use the lists or the dropdowns.

## ETKA's words
| ETKA description | What it is | Card word |
|---|---|---|
| wing | the fender panel (sheet metal) | guardafango |
| wheel housing liner (front/rear) | the plastic liner inside the wheel well | cobertor / tolva de guardafango |
| wheel arch trim, wheel housing trim, wheel cover (in 853/854) | the outer plastic flare around the wheel | fender (texturizado), buchera |
| cover for door, door trim strip, protective strip | plastic trim on the outside of the door | moldura de puerta |
| sill trim strip, sill panel trim | the strip on the door sill (under the doors, inside the door opening) | zócalo, moldura de estribo: NEVER moldura de puerta, even though the words "trim strip" match |
| closing element | a small filler / seal piece between panels | never a cover, liner or trim |
| bumper cover | the outer bumper | parachoque, funda de parachoque |
| air guide grille | grille in the bumper | rejilla de parachoque |
| guide profile | bumper side slide bracket | soporte guía de parachoque |
| tail light / tail light for rear lid | body-side rear lamp / lamp in the tailgate | stop / stop de compuerta |
| exterior mirror, mirror glass, cap | mirror / mirror glass / mirror cap | retrovisor / espejo, cristal / tapa |
| hub cap | wheel centre cap | tapacubos |
| lettering, emblem | badge | emblema, logo |

## Parts list
- Columns: POS | PART NUMBER | DESCRIPTION | REMARK | QTY | MODEL (PR codes).
- **ETKA filters by VIN itself**: rows that do not fit are GREY; the fitting row has black text and a **yellow bar** on the left. Report the active (non-grey) row.
- **Check the colour before you report.** Zoom in on the row you are about to report: its part number and description must be BLACK. A grey row is for other cars even when its description fits perfectly ("for models with fog lamps", "left", your engine…). If every row you have seen for this part and side is grey, the black one is further down (often a higher POS number, e.g. pos 8 after pos 5): scroll on until you find it. Never call a grey row "active". The coloured bar on the left marks ONLY the rows it runs beside: a bar beside POS 3–4 says nothing about POS 5 below it. In your `reason`, write the colour you saw for the row you report ("black text, bar beside it").
- **Read the DESCRIPTION.** It must name the card's part (see "ETKA's words"). A "closing element", seal, clip or screw on the right diagram is still the wrong part.
- **Before leaving a diagram**, check whether it also holds another part on the card (e.g. a door trim and a wheel-arch trim on one illustration). It is further down (or up) the SAME parts list: scroll to it and report it while you are there.
- Part numbers are spaced ("04A 457 492 A"): copy them, spaces are removed for you. Keep the trailing letter.
- **Colour versions:** painted, grained or primed parts show the base number on the main row and the orderable number on the line below with a colour code and name, e.g. "6G1 319 978 A 9B9 Satin black". Report that full number WITH the colour code (6G1319978A9B9), in `code` and in `alternatives`. The base number alone (6G1319978A) cannot be ordered. If one base number has several colour lines, **the card's finish word picks the line**: TEXTURIZADO = the textured / grained black, unpainted line (Audi often names it "soul"; others "grained", "black textured"); PARA PINTAR / IMPRIMADO = the primed line ("primed", "GRU"); CROMADO = chrome; a body colour name only if the card names it. If the card names no finish and several colour lines fit, report DOUBT with all of them.
- Left/right versions are usually consecutive numbers (… 105 / … 106, … 521 / … 522).
- The list can be long (50+ positions). Scroll with the pointer over the LIST itself, not over the diagram, and check after each scroll that the POS numbers changed; zoom_in to read DESCRIPTION.
- If a mouse-wheel scroll leaves the POS numbers unchanged, do not repeat it: click the grey scrollbar track at the right edge of the list, just below the thumb. Each click moves the list one page.
- If the headline you opened names the part, its row IS in this list: do not leave for another illustration. If you scrolled past it, scroll back up and read every row's DESCRIPTION (look for the concept, e.g. "reflector", "mirror glass"), then check which row is active (black, yellow bar).
