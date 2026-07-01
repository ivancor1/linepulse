# LinePulse

A passive "who's out right now" board for Stamford & Greenwich nightlife.
No check-ins, no logins, nobody has to tap anything. It reads **Google's
busyness signal** (live crowd level + the typical level for this hour) and shows
each venue as Dead / Quiet / Lively / Busy / Packed — so you can tell if a place
is even worth the trip, including on a dead Tuesday.

## How it works

```
resolve.py   names  -> Google place_ids + coords      (run once)
scrape.py    place_ids -> live busyness -> data.json   (run on a schedule)
serve.py     serves public/ (the web app reads data.json)
```

Data source is the SerpAPI Google Maps engine (`popular_times`). Free tier is
**250 searches/month, 50/hour** — so resolve once and poll a small set of
venues only during the hours you care about.

## Setup

```bash
cd linepulse
python3 -m venv .venv && . .venv/bin/activate   # already created
cp .env.example .env                            # then paste your key into .env
```

Get a free key at https://serpapi.com/manage-api-key

## Run

```bash
. .venv/bin/activate

python resolve.py          # one time (≈1 search per venue)
python scrape.py           # poll all venues -> public/data.json
python serve.py            # open http://localhost:8000
```

Open the `same wifi` URL it prints on your phone to view it out at the bars.

### Polling cheaply

```bash
python scrape.py --only "Tigin,Dolce,Ginger"   # poll just these
python scrape.py --max 5                        # cap at 5 venues
```

### Keep it fresh automatically (optional)

Add a cron entry that only fires on weekend nights, e.g. every 30 min Fri/Sat
9pm–2am (adjust path):

```cron
*/30 21-23,0-1 * * 5,6  cd /Users/ivancornejo/linepulse && .venv/bin/python scrape.py >> scrape.log 2>&1
```

## Editing the venue list

Edit `venues.json` (add `{ "name": "...", "query": "Name, address, city" }`),
then run `python resolve.py` again to fill in the new place_ids.

## Notes / limits

- Google gives **busyness** (how full / active), not literal line length. It's
  the best passive proxy and answers "is anyone there" well.
- `live` data only appears while a place is open and Google has a real-time
  read; otherwise the card shows the **usual** level for this hour.
- SerpAPI eats the scraping maintenance, which is why this stays working where
  the old free `livepopulartimes` library is now dead.

## Going from prototype to a real shared link

Right now data lives in a local file and the app is served off your laptop.
To make it a URL anyone can open without your machine running: host `data.json`
+ the `public/` files on any static host (Netlify/Vercel/GitHub Pages, free) and
run `scrape.py` on a small always-on box or a scheduled GitHub Action that
commits `data.json`. Same code, no rewrite.
