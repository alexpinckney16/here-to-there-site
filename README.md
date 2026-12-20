# Here to There

Plain-English guides to health insurance, from wherever you are to where you need to go.

This repository holds the live website. Each page is a plain HTML file, and `runtime.js` runs the interactive parts (the plan quiz, the menu, the tap-to-explain documents). `server.js` serves the pages; Hostinger starts it with `npm start`.

The pages are built from the Here to There design. Edit the design, not these files: changes made here by hand are replaced the next time the site is rebuilt.

## Rebuilding (for Claude)

`.build/` holds the build script and the source copies of `runtime.js`, `server.js` and `package.json`. To rebuild: read the design's `project/canvas.json` and every live page's `.dc.html` file (plus `SiteHeader.dc.html`) into one folder, then run `python3 .build/build.py <that folder> .` from the repository root. The script rebuilds every page on the design's "Current site" page and reports any link to a page that isn't on the live site. Commit and push to `main`; Hostinger deploys from it.
