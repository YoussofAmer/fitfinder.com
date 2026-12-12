"""Fit Finder business search: a desktop app.

Run: python fit_finder_gui.py  (Python 3.9+, no installs; some Linux systems need python3-tk)
1. Open your CSV of client descriptions (such as prospect-list.csv).
2. Enter a town or city. Select each row and set a short business keyword (dentist, cafe, gym).
3. Find businesses, then save the results.
Business data (c) OpenStreetMap contributors, ODbL.
"""
import csv, json, queue, re, threading, time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from html.parser import HTMLParser
from urllib.parse import urlencode, urljoin, urlparse
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

AGENT = "FitFinderBot/0.1"
ROLES = ("info", "hello", "contact", "sales", "team", "office", "support", "admin", "partnerships")


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title, self.links, self.text, self._in = "", [], [], None

    def handle_starttag(self, tag, attrs):
        self._in = tag
        href = dict(attrs).get("href")
        if tag == "a" and href:
            self.links.append(href)

    def handle_endtag(self, tag):
        self._in = None

    def handle_data(self, data):
        if self._in == "title":
            self.title += data
        elif self._in not in ("script", "style"):
            self.text.append(data)


def allowed(url):
    robots = RobotFileParser()
    try:
        with urlopen(Request(urljoin(url, "/robots.txt"), headers={"User-Agent": AGENT}), timeout=15) as r:
            robots.parse(r.read().decode("utf-8", "replace").splitlines())
    except Exception as e:
        return getattr(e, "code", None) == 404  # no robots.txt means allowed
    return robots.can_fetch(AGENT, url)


def fetch(url):
    if not allowed(url):
        raise PermissionError("blocked or unverifiable robots.txt")
    time.sleep(2)  # be polite
    with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=15) as r:
        page = Page()
        page.feed(r.read(2_000_000).decode("utf-8", "replace"))
        return page


def scrape(url):
    pages = [fetch(url)]
    contact = next((urljoin(url, h) for h in pages[0].links if "contact" in h.lower()
                    and urlparse(urljoin(url, h)).netloc == urlparse(url).netloc), None)
    if contact:
        try:
            pages.append(fetch(contact))
        except Exception:
            pass
    blob = " ".join(" ".join(p.text + p.links) for p in pages)
    # shared business inboxes only, not personal addresses
    emails = sorted({e.lower() for e in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", blob)
                     if e.split("@")[0].lower() in ROLES})
    phones = sorted({h[4:] for p in pages for h in p.links if h.startswith("tel:")})
    name = pages[0].title.strip() or urlparse(url).netloc
    return name, "; ".join(emails or phones), contact or url


def safe(v):
    v = str(v)
    return "'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v


KEYWORDS = ("dentist", "cafe", "restaurant", "bakery", "gym", "fitness", "school", "library", "clinic",
            "pharmacy", "lawyer", "accountant", "estate_agent", "hairdresser", "florist", "hotel",
            "marketing", "consulting", "charity", "coworking")


def get_json(url, data=None):
    body = urlencode(data).encode() if data else None
    with urlopen(Request(url, data=body, headers={"User-Agent": AGENT}), timeout=60) as r:
        return json.load(r)


def locate(place):
    hits = get_json("https://nominatim.openstreetmap.org/search?" + urlencode({"q": place, "format": "json", "limit": 1}))
    if not hits:
        raise ValueError(f"Could not find the place: {place}")
    return float(hits[0]["lat"]), float(hits[0]["lon"])


def search(keyword, lat, lon, km, limit=15):
    word = re.sub(r"[^\w -]", "", keyword).strip().replace(" ", "[ _]")
    if not word:
        return []
    near = f"(around:{int(km * 1000)},{lat},{lon})"
    keys = "^(amenity|shop|office|craft|healthcare|leisure|tourism)$"
    query = (f'[out:json][timeout:50];(nwr{near}[~"{keys}"~"{word}",i]["name"];'
             f'nwr{near}["name"~"{word}",i][~"{keys}"~"."];);out tags {limit};')
    return get_json("https://overpass-api.de/api/interpreter", {"data": query}).get("elements", [])


def business(el, row, keyword, check_sites):
    t = el.get("tags", {})
    pick = lambda k: t.get(k) or t.get("contact:" + k) or ""
    site, email, phone = pick("website"), pick("email"), pick("phone")
    if site and not site.startswith("http"):
        site = "https://" + site
    if check_sites and site and not email:
        try:
            found = scrape(site)[1]
            if "@" in found:
                email = found
            elif not phone:
                phone = found
        except Exception:
            pass  # keep the map listing even if the site cannot be read
    address = " ".join(t.get("addr:" + k, "") for k in ("housenumber", "street", "city", "postcode")).strip()
    return {"Business": t.get("name", ""), "Matched keyword": keyword, "Address": address,
            "Phone": phone, "Email": email, "Website": site,
            "Source": f"https://www.openstreetmap.org/{el['type']}/{el['id']}", **row}


def description(row):
    for name, value in row.items():
        if name and ("type" in name.lower() or "description" in name.lower()):
            return value or ""
    return next(iter(row.values()), "") or ""


class App:
    def __init__(self, root):
        self.root, self.rows, self.words, self.results = root, [], [], []
        self.messages = queue.Queue()
        root.title("Fit Finder: business search")
        root.geometry("1000x600")
        top = ttk.Frame(root, padding=8)
        top.pack(fill="x")
        ttk.Button(top, text="Open CSV", command=self.open_csv).pack(side="left")
        ttk.Label(top, text="  Town or city").pack(side="left")
        self.place = ttk.Entry(top, width=24)
        self.place.pack(side="left", padx=4)
        ttk.Label(top, text="Radius (km)").pack(side="left")
        self.km = ttk.Spinbox(top, from_=1, to=50, width=4)
        self.km.set(10)
        self.km.pack(side="left", padx=4)
        self.sites = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="Check websites for email", variable=self.sites).pack(side="left")

        self.inputs = self.table(("Description", "Business keyword"), 6)
        edit = ttk.Frame(root, padding=8)
        edit.pack(fill="x")
        ttk.Label(edit, text="Keyword for selected row").pack(side="left")
        self.word = ttk.Entry(edit, width=24)
        self.word.pack(side="left", padx=4)
        ttk.Button(edit, text="Set keyword", command=self.set_word).pack(side="left")
        self.find = ttk.Button(edit, text="Find businesses", command=self.start)
        self.find.pack(side="left", padx=12)
        ttk.Button(edit, text="Save results", command=self.save).pack(side="left")
        self.inputs.bind("<<TreeviewSelect>>", self.show_word)
        self.output = self.table(("Business", "Phone", "Email", "Website", "Address"), 12)
        self.status = ttk.Label(root, text="Open a CSV to begin.", padding=8)
        self.status.pack(fill="x")

    def table(self, columns, height):
        t = ttk.Treeview(self.root, columns=columns, show="headings", height=height)
        for c in columns:
            t.heading(c, text=c)
            t.column(c, width=150)
        t.pack(fill="both", expand=True, padx=8)
        return t

    def open_csv(self):
        path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        try:
            with open(path, newline="", encoding="utf-8-sig") as f:
                self.rows = list(csv.DictReader(f))
        except (OSError, UnicodeError, csv.Error) as e:
            messagebox.showerror("Could not open the file", str(e))
            return
        self.inputs.delete(*self.inputs.get_children())
        self.words = []
        for i, row in enumerate(self.rows):
            text = description(row)
            guess = next((k for k in KEYWORDS if k.replace("_", " ") in text.lower()), "")
            self.words.append(guess)
            self.inputs.insert("", "end", iid=str(i), values=(text, guess))
        self.status.config(text=f"Loaded {len(self.rows)} rows. Set a keyword for each row you want searched.")

    def show_word(self, _):
        if self.inputs.selection():
            self.word.delete(0, "end")
            self.word.insert(0, self.words[int(self.inputs.selection()[0])])

    def set_word(self):
        for iid in self.inputs.selection():
            self.words[int(iid)] = self.word.get().strip()
            self.inputs.set(iid, "Business keyword", self.words[int(iid)])

    def start(self):
        place = self.place.get().strip()
        jobs = [(dict(r), w) for r, w in zip(self.rows, self.words) if w]
        try:
            km = min(max(float(self.km.get()), 1), 50)
        except ValueError:
            km = 10
        if not place or not jobs:
            messagebox.showinfo("Almost ready", "Enter a town or city and set at least one keyword.")
            return
        self.find.config(state="disabled")
        self.results = []
        self.output.delete(*self.output.get_children())
        threading.Thread(target=self.work, args=(place, km, jobs, self.sites.get()), daemon=True).start()
        self.poll()

    def work(self, place, km, jobs, check_sites):
        say = self.messages.put
        try:
            lat, lon = locate(place)
            seen = set()
            for row, word in jobs:
                say(("status", f"Searching for {word}..."))
                time.sleep(2)
                for el in search(word, lat, lon, km):
                    key = (el["type"], el["id"])
                    if key not in seen:
                        seen.add(key)
                        say(("result", business(el, row, word, check_sites)))
            say(("done", f"Finished: {len(seen)} businesses found. Check details before contacting."))
        except Exception as e:
            say(("done", f"Search stopped: {e}"))

    def poll(self):
        while not self.messages.empty():
            kind, value = self.messages.get()
            if kind == "result":
                self.results.append(value)
                self.output.insert("", "end", values=[value[c] for c in self.output["columns"]])
            else:
                self.status.config(text=value)
                if kind == "done":
                    self.find.config(state="normal")
                    return
        self.root.after(200, self.poll)

    def save(self):
        if not self.results:
            messagebox.showinfo("Nothing to save", "Find businesses first.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="clients.csv")
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in self.results for k in r)),
                                   extrasaction="ignore")
                w.writeheader()
                w.writerows({k: safe(v) for k, v in r.items()} for r in self.results)
        except OSError as e:
            messagebox.showerror("Could not save", str(e))
            return
        self.status.config(text=f"Saved to {path}")


if __name__ == "__main__":
    window = tk.Tk()
    App(window)
    window.mainloop()
