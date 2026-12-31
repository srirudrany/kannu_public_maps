# Reviewing a map

1. Open the pull request. If GitHub asks you to **approve the workflow run**, first look at **Files changed** and make sure there is nothing outside `maps/`.
2. Open the check named **check**, then **Summary**. It shows the names, the floor plan and the picture, and warns about locations and about changes to a public map.
3. Go through the checklist below the submission, then choose **Merge** or **Close**. When closing, say briefly what to change. The person can send the map again.

Kannu Map Maker can show the same: **Settings**, **Review shared maps**. It downloads the map and checks it itself, so it doesn't depend on what the pull request claims.

**A green check is not proof on its own.** GitHub takes the check's own instructions from the pull request, so someone could change them. That always shows in **Files changed** as a file outside `maps/`. Never merge such a pull request as a map.

After a merge, `index.json` is written again by itself. Don't accept changes to it from others.

## Settings that help

- **Settings, Actions, General**: require approval for all outside contributors, and keep the workflow permissions read-only. The one job that writes asks for it itself.
- **Settings, Rules**: if you protect `main`, let GitHub Actions through, or the list of maps can't be updated.

## Room for maps

GitHub blocks files above 100 MB and recommends repositories below 1 GB. One room is roughly 20 MB, so that is about 50 rooms, and older versions stay in the history and count too. Before it gets there, the large files should move elsewhere, for example to GitHub Releases.
