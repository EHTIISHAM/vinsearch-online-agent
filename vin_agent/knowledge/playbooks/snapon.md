# Playbook: Snap-on EPC (Kia, Hyundai)

## Open and enter the VIN
- Tile opens the catalog directly (usually no language dialog). The start page shows a grid of model years.
- If a **login page** (username/password) appears: close the window and reopen the tile. It signs in by itself. Never type credentials.
- The top bar has a VIN box (left, with a magnifier) and a search box "Enter search criteria" + Search (right). Clear the VIN box, type the VIN, read it back, run it. Lowercase display is fine.
- The breadcrumb then shows brand > year > model > catalog code.
- The group tiles may show in Chinese. Ignore that: the English part-name search still works, and the breadcrumb is in English.

## Navigate
- **Part-name search works well here.** Type an English part name in "Enter search criteria" (e.g. "radiator", "rr bumper") and press Search. Results list PNC, Part Name and Part Location.
- Hyundai/Kia abbreviate: RR = rear, FR = front, UPR/LWR = upper/lower, REFL = reflector, ASSY = assembly.
- The search matches words in the catalog's part names, so use THEIR words, and if a word finds nothing try a shorter or more general one at once ("refl", "lamp", "mirror", "cover") instead of browsing groups:
  - Rear bumper reflectors are named "LAMP ASSY-REAR R/REFL,LH/RH" (search "lamp" or "refl"); they sit under TRIM or BODY > REAR BUMPER, not under the rear combination lamp.
  - Wheel-arch liners (cobertor / tolva de guardafango) are "GUARD ASSY-FRONT/REAR WHEEL" (search "guard"), under TRIM > WHEEL GUARD.
  - Fog lamps (halógeno, neblinero) are "LAMP ASSY-FOG" (search "fog"); their brackets are on the bumper diagram.
- One search that lists the part beats any number of group clicks: do not open group after group.
- Double-click a result to open its diagram and table.

## Parts table
- Columns: PNC | Part Name | Part Number | Qty | From | Spec Description.
- The **"Filters" checkbox** filters by VIN: keep it ON. With it on, usually one row is left.
- Codes are shown with dashes (46822-H5972): copy them, the dashes are removed for you.
- The PNC does not match the part-number prefix; never infer one from the other.
- **Assemblies have sub-parts.** A row with a round **⊕** at its left edge (e.g. "MIRROR ASSY-OUTSIDE RR VIEW,LH") can be expanded: click the ⊕ to list its components (glass/holder, cover/cap, housing, lamp, motor). If the card names a component (espejo/cristal = glass, tapa/cubierta = cover, direccional/luz = lamp), expand the assembly and report the component's own part number, not the assembly's.
