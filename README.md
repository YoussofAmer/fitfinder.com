# Fit Finder
Direct link to the website: https://youssofamer.github.io/fitfinder.com/

Enter any website and what it offers. Fit Finder suggests the best-fit customers, where to reach them, what to say, and how to turn a first visit into regular use. It then finds potential companies and exports them as a CSV.

## What is in this repo

| File | What it does |
|---|---|
| `index.html` | The web app. Open it in a browser. |
| `fit_finder_gui.py` | A desktop app (Python, no installs). Opens your CSV of client descriptions and finds nearby businesses on OpenStreetMap. |

## Web app (`index.html`)

Four engines, chosen in the **AI engine** menu:

- **Claude (online):** works only inside Claude's artifact preview.
- **Claude with your own API key:** paste an Anthropic API key. Claude researches the website, writes the plan and searches the web for companies. The key stays in the browser tab (session storage) and is sent only to `api.anthropic.com`. Never put a key in the code or commit one. This works on GitHub Pages. Web search must be enabled on your Anthropic account, and API use is billed to it.
- **Other AI agent (your API key):** paste an API key, address and model name for any OpenAI-compatible provider. The key stays in the browser tab and goes only to the address you enter. Businesses come from OpenStreetMap by category, because a web page can't scrape other sites itself.
- **Local model (Ollama, no tokens):** your own model writes the plan, and businesses come from OpenStreetMap by category.

To use the local engine:

1. Install [Ollama](https://ollama.com) and pull a model, for example `ollama pull llama3.1`.
2. Start Ollama with `OLLAMA_ORIGINS=*` so the page may connect.
3. Download or clone this repo and open `index.html` in your browser.
4. Choose the local engine, enter your model name and a town or city, then select **Build my plan**.

The API key option works when hosted on GitHub Pages. The local model option may be blocked there by some browsers, so open `index.html` from your computer for that one.

## Desktop app (`fit_finder_gui.py`)

```
python fit_finder_gui.py
```

Python 3.9+ with `tkinter` (on some Linux systems, install `python3-tk`). Open a CSV whose column name contains "type" or "description", set a short business keyword per row (such as `dentist` or `gym`), enter a town, then find and save businesses.

## Notes

- Business data comes from OpenStreetMap contributors (ODbL). Many listings lack email or phone.
- Results are leads to check, not verified customers. Confirm details before contacting anyone and follow local email and marketing rules.
- The desktop app respects robots.txt when reading business websites and keeps only shared business email addresses.
- Keep searches small. OpenStreetMap services are free and shared.
- Add a license before publishing if you want others to reuse the code.
