# Familjetavlan

Strax efter midnatt ritar GitHub dagens familjeöversikt (Times-typsnitt, veckan i sju
kolumner, dagens citat) och lägger bilden på en hemlig adress via GitHub Pages.
E-ink-skärmen (reTerminal E1004) hämtar den kl. 01.

## Uppsättning (en gång, ca 15 minuter)

1. **Konto:** skapa ett gratis konto på github.com om du inte har ett.
2. **Repo:** *New repository* → namn `familjetavla` → **Public** → *Create*.
   (Gratis GitHub Pages kräver publikt repo. Koden syns, men inte kalenderlänkarna eller bildens namn.)
3. **Filer:** *uploading an existing file* → dra in allt innehåll ur zip-filen, även mappen
   `.github` → *Commit changes*.
4. **Hemligheter:** *Settings → Secrets and variables → Actions → New repository secret*:

   | Namn | Värde |
   |---|---|
   | `IMAGE_NAME` | Bildens hemliga namn (Claude föreslog ett) |
   | `CAL_NISSE` | Google Kalender → Inställningar → din kalender → *Hemlig adress i iCal-format* |
   | `CAL_ALEXANDER` | Prenumerationslänken till Studybee-kalendern |
   | `CAL_LOVISA` | InfoMentor-länken för Lovisa |
   | `CAL_CORNELIA` | InfoMentor-länken för Cornelia |
   | `CAL_FAMILJ` | iPhone: Kalender → Kalendrar → ⓘ vid Familj → *Offentlig kalender* → Dela länk |

5. **Pages:** *Settings → Pages → Source:* **GitHub Actions**.
6. **Provkör:** *Actions → Familjetavla → Run workflow*. Efter ett par minuter finns bilden på
   `https://ANVÄNDARNAMN.github.io/familjetavla/IMAGE_NAME.png`.

Därefter körs den automatiskt varje natt strax efter midnatt.

## Skärmen

`esphome/planeringstavla.yaml` gör att skärmen vaknar kl. 01, hämtar bilden, visar den och
somnar till nästa natt. Fyll i `secrets.yaml` utifrån `secrets.example.yaml` – den filen ska
aldrig upp på GitHub. Skärmen flashas en gång via USB-kabel (Claude hjälper till).

## Bra att veta

- **Integritet:** bilden ligger öppet på internet under ett hemligt namn. Den som får adressen
  kan se den. Byt `IMAGE_NAME` (och `bild_url` på skärmen) om adressen läckt.
- **60 dagar utan ändringar** i ett publikt repo pausar GitHub den schemalagda körningen och
  mejlar dig. Klicka *Enable workflow* under *Actions* så är den igång igen.
- **Middagar:** skriv in veckans rätter i `middagar.json` (datum → kort namn). De syns under Idag och längst ned i veckokolumnerna.
- **Ändra personer, symboler, färger eller filter** i `config.json`. Plats för vädret anges under `weather`.
- **Provkör lokalt:** `pip install -r requirements.txt` och `python tavla.py --test`.
