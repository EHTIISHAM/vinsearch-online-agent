# Playbook: JLR Parts Catalogue (Land Rover, Jaguar)

- The Land Rover tile opens "LandRover Jaguar Dealer", the official JLR PARTS CATALOGUE web app. Tile → language dialog → OK.
- If a modal says **"RESTART THE CATALOGUE — Your session has ended"**: call `request_relogin`. If the user logged out and back in, close the window, reopen the tile and try again once. If it still appears, report CATALOG_UNAVAILABLE for every part.
- A cookie banner may show: accept only the necessary cookies or close it; never sign in.
- This catalog has not been mapped yet beyond the start. Find the VIN entry field (usually top or left), enter the VIN, read it back, and explore the vehicle's groups carefully. Write down the path you used in `catalog_path`.
- Old Land Rover part numbers look like "ABC1234" (letters + digits): keep the letters.
