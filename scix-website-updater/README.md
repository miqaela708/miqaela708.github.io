# SciX → GitHub Pages publication updater

This package updates `data/publications.json` from your SciX library and commits changes to your GitHub Pages repository once per day.

## 1. Add these files to your website repository

Copy the following into the root of `miqaela708.github.io`:

- `.github/workflows/update-scix.yml`
- `scripts/update_scix.py`
- `data/` (the workflow creates `publications.json`)

## 2. Add your SciX API token as a GitHub secret

1. Create/copy your token from [SciX API token settings](https://scixplorer.org/user/settings/token).
2. Open your GitHub repository → **Settings** → **Secrets and variables** → **Actions**.
3. Choose **New repository secret**.
4. Name it exactly `SCIX_API_TOKEN`.
5. Paste the token as the value. Never put the token in HTML, JavaScript, or a public file.

## 3. Run it once

Open the repository's **Actions** tab → **Update SciX publications** → **Run workflow**.

The workflow will fetch the library and create `data/publications.json`. It will then update daily.

## 4. Display the data on your website

Add this HTML where you want the metrics panel to appear:

```html
<div class="metrics">
  <h2>Research Metrics</h2>
  <div class="metric-summary">
    <div class="metric-card"><span class="metric-number" id="h-index">—</span><span class="metric-label">h-index</span></div>
    <div class="metric-card"><span class="metric-number" id="citations">—</span><span class="metric-label">Citations</span></div>
    <div class="metric-card"><span class="metric-number" id="total-papers">—</span><span class="metric-label">Publications</span></div>
  </div>
  <div id="authorship-breakdown"></div>
  <p class="metrics-note" id="metrics-updated">Loading SciX data…</p>
  <a href="https://scixplorer.org/user/libraries/itgKW-LlQQaFw36p1N7ghA">View my SciX library</a>
</div>

<h2>Publications</h2>
<ul id="publication-list"></ul>

<script>
fetch("data/publications.json")
  .then(response => {
    if (!response.ok) throw new Error("Publication data is not available yet.");
    return response.json();
  })
  .then(data => {
    document.getElementById("h-index").textContent = data.h_index ?? "—";
    document.getElementById("citations").textContent =
      data.total_citations?.toLocaleString() ?? "—";
    document.getElementById("total-papers").textContent = data.total_publications;

    const categories = [
      ["First author", data.first_author, "#72b8e8"],
      ["Second author", data.second_author, "#a9a1e8"],
      ["Other co-author", data.other_coauthor, "#7bc9b0"]
    ];
    const maxCount = Math.max(1, ...categories.map(item => item[1]));
    document.getElementById("authorship-breakdown").innerHTML =
      categories.map(([label, count, color]) => `
        <div class="metric-row">
          <div class="metric-row-header"><span>${label}</span><strong>${count}</strong></div>
          <div class="metric-bar"><div class="metric-fill" style="width:${count / maxCount * 100}%;background:${color}"></div></div>
        </div>`).join("");

    const updated = new Date(data.updated_utc);
    document.getElementById("metrics-updated").textContent =
      "Last updated " + updated.toLocaleString();

    const list = document.getElementById("publication-list");
    list.replaceChildren();
    data.papers
      .slice()
      .sort((a, b) => String(b.year).localeCompare(String(a.year)))
      .forEach(paper => {
        const li = document.createElement("li");
        const link = document.createElement("a");
        link.href = paper.url;
        link.textContent = paper.title;
        link.target = "_blank";
        link.rel = "noopener";
        li.append(link);
        const details = [paper.authors?.join(", "), paper.journal, paper.year]
          .filter(Boolean).join(" · ");
        if (details) li.append(document.createTextNode(" (" + details + ")"));
        list.append(li);
      });
  })
  .catch(error => {
    document.getElementById("metrics-updated").textContent =
      "Publication data will appear after the first successful SciX update.";
    console.error(error);
  });
</script>
```

Keep your existing `.metrics`, `.metric-card`, `.metric-number`, `.metric-label`, `.metric-row`, `.metric-row-header`, `.metric-bar`, `.metric-fill`, and `.metrics-note` CSS from your current page.

## Important authorship note

The script recognizes `Weller, Miqaela`, `Weller, M.`, `Miqaela Weller`, and `M. Weller` in SciX author lists. It classifies the matching author as first, second, or another co-author based on their position in the author list. Review the first generated JSON and the GitHub Actions log: if any records show up as `author_not_matched`, add the exact SciX spelling/initial variant to `AUTHOR_ALIASES` in `scripts/update_scix.py`.

This classifies records by their position in the author list; it does not independently determine whether a record is peer-reviewed. All library records are included, as requested.

## If the first run fails

- **401/403:** check that the `SCIX_API_TOKEN` secret is correct and has API access.
- **404:** verify the library ID and that the token can read the library.
- **Author counts look wrong:** check the author strings in the generated data and update `AUTHOR_ALIASES`.
- **No JSON file:** open the failed workflow run in the Actions tab and read the error log.

The token is used only by the GitHub Actions runner. It is never sent to the public website.
