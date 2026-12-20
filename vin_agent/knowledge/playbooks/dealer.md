# Playbook: "Dealer" catalog UI (Toyota, Lexus, Nissan, Ford, Mazda)

## Open and enter the VIN
- Tile → language dialog → OK.
- The VIN box is in the left panel (once inside a group it is in the top bar). Clear it, type the VIN, read it back, press Enter.
- The left panel then shows the decoded vehicle: model, build/production date, frame, engine, grade. Note the BUILD DATE: you will need it.
- Nissan: the models page has a region dropdown (defaults to General Market). The VIN chooses the right one, so leave it.

## Navigate
- Main groups are tiles (e.g. ENGINE, CHASSIS, BODY, ELECTRICAL). Then subgroup tiles, then diagram tiles, then the parts table.
- The "Groups" search box only FILTERS group/subgroup names (e.g. type "bumper", "back door", "lamp"). It is not a part-name search, but it saves a lot of clicking.
- Lamps are usually under ELECTRICAL; bumpers, garnishes, mouldings, doors and glass under BODY.
- Nissan splits BODY in two: **J BODY (FRONT, ROOF & FLOOR)** (620 front bumper, 630 front fender, …) and **K BODY (SIDE & REAR)** (766 body side moulding, 767 body side fitting, rear parts). Plastic flares and cladding around the wheel arches ("MOULDING ASSY-FILLET") are in **K BODY > 767 BODY SIDE FITTING**, even for the front fender: 630 FRONT FENDER only has the fender panel, liners and cowl covers.

## Parts table
- Columns: Code (PNC) | Part Number | Name | Quantity | From | To.
- The "To" column can be hidden: drag the splitter between the diagram and the table to the left.
- The table is NOT filtered by VIN. YOU must check that the build date lies between From and To, and read conditions in the Name.
- Several rows with the same name and side that all fit the build date = DOUBT.

## Brand notes
- **Ford**: the VIN decode leaves Series/Engine/Transmission as "Choose…", so trims are not filtered. The table has TWO code columns: "Part Number" (7 digits) and "Eng. Num" (e.g. N1WB-17K824-HB7JNV). **Report the Eng. Num**, not the 7-digit number. Names are long and carry trim conditions (XLT, Wildtrak, FX4…); zoom in to read them. Rows that differ only by trim you cannot verify = DOUBT.
- **Mazda**: the tile opens a submenu: choose "All region, local". After the VIN you may get "Choose platform" with two platforms: pick the one whose years fit the build date, and mention the other in the reason. Groups are a text list; clicking a group shows a "Details" list beside it. The table has an **Application** column with option codes (W/ or W/O a feature). Years often show 0000-9999 and nothing ties an option to the VIN: two rows that differ only by an option = DOUBT.
- **Toyota / Lexus**: if you see "Request failed" / "Restart the catalog" toasts or an endless spinner, close the window, reopen the tile and enter the VIN again. Garnishes on the back door can come as NO.1 / NO.2; a part number ending in a colour suffix (e.g. "J0") is painted, not chrome.
