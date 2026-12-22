# STEMEd+ People to Meet (STEMEd+ Commons)

Find people to work with across STEM+ teaching and STEM+ education research, by the interests and skills on their
**STEMEd+ Commons profiles**. Part of [STEMEd+ Commons](https://stemedplus.org/).

There is no separate sign-up. People are listed by filling in their own Commons profile, and the page
updates itself every day.

## How it works

1. **Who's a member.** Every day, GitHub reads the STEMEd+ Commons
   [Profiles API members list](https://stemedplus.profile.hcommons.org/api/v1/members/), which gives every
   member's public name, institution, ORCID iD, and **academic interests**. Nothing is scraped from web pages.
2. **Photos.** The list has no photos, so it also reads each member's one-member API record
   (`/api/v1/members/<username>/`) for the photo.
3. **Who gets a card.** Every STEMEd+ member. The most STEMEd+ people come first: one point each for work in
   the STEMEd+ Library (same family and first name as an author in the Profile Helper's daily `library.json`), a
   STEMEd+ group (the ids in the Groups board's `groups.json`), an interest in a STEM+ field or STEM+ education
   (the shared disciplines list in `config/stemedplus_disciplines.json`, plus AI and data terms such as machine
   learning), and an Offer:/Need:
   interest (see `stemed_collaborators/stemed.py`). If either list can't be read, people keep the points they had.
   Among these STEMEd+ people, those with an Offer: or Need: come first, then those with interests, then the
   rest (more points first). Then come other cards with a photo or academic interests, then empty profiles;
   within each, the newest members come first. The Profiles API has no join date, but its members list
   runs oldest to newest, so each card keeps its place in that list (`joined`). Each card also keeps `first_seen`,
   the date a daily refresh first found the member; people found in the last 30 days get a "New this month"
   badge. People already listed when dates began to be kept have no date, so no one is wrongly marked new. A
   card without interests shows "Is this you? Add your interests", linking to **Edit profile**.
   Religious studies, biblical studies, theology and similar interests go to the very end (`LAST_FIELDS` in
   `stemed_collaborators/directory.py`).
4. **Browse rows.** Above the cards: the four STEMEd+ topics (`config/stemedplus_topics.json`, copied from
   stemedplus/stemed-atlas) as large buttons, then the shared disciplines (`config/stemedplus_disciplines.json`,
   from stemedplus/stemedplus-theme) with how many cards match each, then "Also popular": other common STEMEd+
   interests that no discipline or topic counts, such as AI. Cards are matched with the same words every STEMEd+
   board uses, so "geology", "earth science" and "geoscience" all count as Earth Science
   (`stemed_collaborators/fields.py`). One topic and one discipline can be chosen together; links remember them
   (`#t=formal_education&d=earth_science`). When either master list changes, copy it here.
5. **What people offer and need.** Members can add academic interests that start with `Offer:` or `Need:`
   (for example "Offer: qualitative coding", "Need: K-12 partner schools"). The card shows them under
   "I can offer" and "I'm looking for", without the prefix, and the Offering and Looking for buttons show
   only those people. A few spellings count ("Offering:", "Can offer:", "Seeking:", "Looking for:", any
   capitals, or a spaced dash in place of the colon); ordinary interests such as "Needs assessment" are left
   alone. The page's "Help people find you" box asks people to add them.
   Links on cards (profile, ORCID, contact, website) open in a new tab, so the list and any search stay put.
5. **Search.** The page searches interests, skills, names, and institutions. Clicking an interest shows
   everyone else with it, and the most common interests are listed as one-click searches.
6. **Adding interests.** The page invites people to sign in, open **Edit profile**, and add academic
   interests, including their skills and methods. They appear on their card at the next daily update.
7. **Contact.** Each card links to the person's profile, where they list the ways to reach them. (Knowledge
   Commons no longer has direct messages.)
8. **STEMEd+ Topic Map.** The STEMEd+ Topic Map view draws the interests people list as circles (bigger = more people), joined when at least two people list both topics or when their words overlap (`stemed_collaborators/network.py`). Spellings of one topic are grouped ("Math education", "Mathematics Education"), including one-letter typos in longer words ("Artifical"). The map shows STEM education topics only: a topic needs a word from the list in `network.py` (education, teaching, science, data, geology, ...) and no word that marks another field (literature, philosophy, political, business, ...) unless it is about teaching, so topics such as "Literary theory" or "Political science" stay on cards but off the map. Offer: and Need: topics are always on the map, and a STEM-education topic shows even when only one person lists it. Add words with `map_topic_words`, keep a topic whatever its words with `map_keep` (Environmental humanities is kept already), or drop a topic with `map_leave_out`, in `config/site.json`. Clicking a topic lists who has it and the topics next to it. Above the map, "Possible matches" pairs each Need: with Offer: interests that use similar words. The map is laid out in the browser with d3-force (`site/d3-force.min.js`, ISC license).

   **Email.** Knowledge Commons profiles have no email field, and members can no longer message each other there.
   So the daily refresh also reads each profile's public About text (`/htmx/profile-info/<username>/`) and, if it
   holds an email address, the card shows an "Email" button. The Profile Helper adds an "Email: ..." line to About
   for this. The address is stored as [name, domain] and joined on the page, and it is left out of
   `collaborators.json`. "View profile" opens the profile in a new tab.

Only public profile fields are used. Nothing is collected from people directly.

## Organizations (config/organizations.json)

Organizations open to collaboration get their own cards, shown first and marked "Organization": the lead's name, a summary,
what they are looking for, searchable interest tags, a "Contact to collaborate" link, and their website.
Organizations ask to be added through the [STEMEd+ contact page](https://stemedplus.org/contact-us/), which the
page links to; choosing **Organizations** on the page shows an "Add your organization" button with the list of what to send. A maintainer then adds an entry. Required: `name`, `summary`, `contact` (https); `lead` is shown when given. A `logo` is a
file in `site/` or an https address. Interests that start with `Offer:` or `Need:` show under "We can offer" and "We're looking for" and put the organization in the Offering and Looking for views; an organization with `looking_for` is in Looking for too. The page has an Everyone / People / Organizations switch.

## Who is listed (config/site.json)

Everyone in the STEMEd+ members list gets a card, with or without academic interests. Cards show
only public profile fields; people get in touch through the contact links on each profile. To come off the page, a
member asks and a maintainer adds their username to `listing.exclude`.

`listing.opt_in_required` (default `false`) can list only members whose interests include
`listing.opt_in_interest` ("open to collaboration"); the page then asks people to add it.

## Publishing

`.github/workflows/update.yml` runs daily, on every push to `main`, and from the Actions tab. It refreshes the
cards in `data/collaborators.json`, builds the page, and publishes it to GitHub Pages while
`publish` in `config/site.json` is `true`. The workflow only reads the repository (`contents: read`); it never
commits. Turn on once: **Settings → Pages → Source: GitHub Actions**. On a free GitHub
account, Pages needs the repository to be public.

## Where the cards are kept

The cards hold copies of people's public profile details, so they are **not kept in the repository**:
`data/collaborators.json` is in `.gitignore`, and someone who leaves or edits their profile drops out of the
next build without staying in the Git history. The last good copy lives in the **GitHub Actions cache**
instead. Each run restores the newest entry whose key starts with `collaborators-data-`, refreshes it from
Commons, and saves the result as `collaborators-data-<run id>`. Older entries go unused and GitHub removes
them after 7 days. They can be seen and deleted under **Actions → Caches**.

If the cache is empty (the first run, or after the entries are deleted), the run starts from nothing and
builds the cards from the API; the page still builds if Commons is down, just without people cards.

## Data for other sites and tools

Every build also publishes:

* [`collaborators.json`](https://stemedplus.github.io/stemed-collaborators/collaborators.json): the same public card
  data the page shows (people's name, username, institution, ORCID iD, photo, profile link, interests, offers and
  needs; and every organization card).
* [`feeds/organizations.xml`](https://stemedplus.github.io/stemed-collaborators/feeds/organizations.xml): an RSS feed
  of organization cards, newest first by their `added` date in `config/organizations.json`.

There is no feed of new people: the list shows members, it doesn't announce them.

## When Commons doesn't answer

Knowledge Commons is still changing its profile system. The members list pages 20 at a time with a "next"
link and no total; the build follows it to the end (switching the link from `http://` to `https://`, as the
API writes it with `http://`). If any page of the list can't be read, or the number of cards falls by more
than half, the last good copy is kept and the run log says why. If a member's own record doesn't answer,
their card keeps the photo from the last good copy. If a big drop is real, run
`python -m stemed_collaborators --refresh --force` once.

## Files

- `stemed_collaborators/commons.py`: reads the Profiles API (the members list, and one member for a photo).
- `stemed_collaborators/directory.py`: decides who gets a card and keeps the last good copy.
- `stemed_collaborators/build.py`: builds `index.html` with the cards built in.
- `site/index.html`: the page (search, cards, invitation). The green band and footer come from
  [stemedplus-theme](https://github.com/stemedplus/stemedplus-theme); don't edit them here.
- `data/collaborators.json`: the saved cards, made by `--refresh`. Not committed; the workflow keeps it in
  the Actions cache.
- `tests/`: `python -m unittest discover -s tests -t .`
