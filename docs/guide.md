# Slide Studio user guide


[English](../README.md) · [简体中文](../README.zh-CN.md)

[Open the online editor](https://html-slide-editor-sepia.vercel.app/)

A visual editor for HTML slide decks, available as a local Mac app or a browser-only web edition. Edit text directly on a slide, move elements, adjust styles, and jump to the corresponding HTML source. Saved files remain ordinary HTML that you or an AI coding assistant can continue editing.

The editor UI supports **English, 日本語, and 中文**, available from the globe menu in the top-right corner, with your language preference remembered in the browser. Custom deck content is not translated; the built-in tutorial follows the UI language.

## Mac desktop app

A native macOS app is available as a local build: double-click **Slide Studio.app** to start with the tutorial. Use **Open file / folder** to open your own decks. No Python, Node.js, or terminal is required for the packaged app. See [macOS setup and build notes](../desktop/macos/README.md).

```sh
./desktop/macos/build.sh
```

Build output: `dist/Slide Studio.app` and `dist/Slide-Studio-macOS-arm64.zip` on Apple Silicon. Local builds are ad-hoc signed and are not notarized for public distribution.

## Online editor and tutorial

The first visit opens a five-slide tutorial adapted from [Start Bootstrap Landing Page](https://github.com/StartBootstrap/startbootstrap-landing-page). Practice editing text, moving/resizing, replacing images, grouping, reordering pages and exporting. The tutorial has embedded images, no CDN dependencies, and the upstream MIT license. Lesson text follows the Chinese, English or Japanese UI language. Switching languages preserves custom text and layout edits, and also updates stock tutorial text in saved practice copies. Use **Tutorial** to return to your saved practice copy, or **Reset tutorial** to restore the original.

The hosted edition requires no local server:

- **Import HTML / folder** reads files in your browser. A single HTML should be self-contained; choose the complete folder when CSS/images are separate. Folder import prefers the root `index.html`, otherwise the first HTML by name. Other HTML files can be imported separately with their resources.
- Local stylesheets, nested CSS imports, fonts and image resources are embedded in the imported copy for portable HTML export. Remote URLs still need connectivity and appropriate CORS for PDF/PPTX export. Original scripts are paused in the editor; imported dynamic websites are not supported.
- **Save in browser** reviews the diff and writes to IndexedDB on this device and site origin. The last saved draft reopens on refresh; one previous saved HTML version is retained internally. Browser storage may be cleared or evicted, so **Export HTML** for durable backups. This does not overwrite the file on your computer or sync across devices. Concurrent saves from another tab are rejected instead of silently overwriting them.
- **Present** displays the current visual content in this tab, without requiring popups. Use the arrow keys or Previous/Next buttons to navigate; press Escape or Exit presentation to return to editing. Original deck scripts are disabled in this hosted preview.
- Files are not uploaded to an editing backend. Vercel hosts only the editor and public tutorial. Imported files must total at most 50 MB; the resulting embedded HTML is capped at 30 MB. Normal `.slide` containers and the 1280 × 720 canvas are still required.

### Deploy on Vercel

Import this GitHub repository as a Vercel project with the **Other** preset and repository root `./`. `vercel.json` sets the build command to `npm run build` and output directory to `web-dist`. No database, environment variables, or server functions are needed. The build copies an explicit allowlist of editor assets, dependencies and the public tutorial; personal decks, backups and native binaries are excluded.

To preview the exact static build locally (Node.js is only needed for building):

```sh
npm run build
python3 -m http.server 8766 --directory web-dist
```

Open `http://localhost:8766`. Run `npm test` to verify the deploy allowlist and offline tutorial. To edit tutorial content, change `examples/landing-page/index.html` and run `node scripts/build-tutorial.mjs` before rebuilding.

## Local browser quick start

Requires **Python 3.9 or newer** and a modern desktop browser. No Python packages, Node.js installation, or build step is required to run the editor.

```sh
git clone https://github.com/donaldhxp0127/HTML-Slide-Editor.git
cd HTML-Slide-Editor
python3 slide-editor/server.py
```

Open **http://127.0.0.1:8765/** and keep the terminal running. Press `Ctrl+C` in the terminal to stop the server.

On macOS, you can also double-click `slide-editor/启动编辑器.command`.

### Add your slide decks

Place each deck in its own folder inside the repository, alongside `slide-editor/`. Keep its CSS, JavaScript, and image files together so relative resource paths continue to work.

```text
HTML-Slide-Editor/
├── README.md
├── slide-editor/
│   ├── server.py
│   ├── index.html
│   ├── editor.js
│   ├── i18n.js
│   └── editor.css
└── my-slides/
    ├── index.html
    ├── styles.css
    ├── script.js
    └── assets/
```

Slide pages must use the `.slide` class, for example `<section class="slide">...</section>`. This version uses a **1280 × 720 (16:9)** editing viewport. It is designed for static HTML slide decks; it is not a general-purpose webpage editor.

After adding files, refresh the editor, select a deck from the dropdown, and click **Open**. Personal slide decks are not bundled with this repository. Add your own deck folders to `.gitignore` if you want them to stay local.

## Editing

- **Slide previews:** use the chevron beside the sidebar heading to collapse or expand previews. The canvas uses the freed space, and the choice is remembered on this device.
- **Select:** click text, an image, or a container. On narrow windows, use **Properties** to show the inspector.
- **Edit text:** double-click text and type, including while Drag mode is enabled. Press `Esc` to finish. Edit within existing styled text to retain nested formatting.
- **Resize and align:** drag any of the eight selection handles. Hold `Shift` on a corner to retain the aspect ratio. In Drag mode, elements snap to slide edges, the center, and common content edges; pink guides show alignment. Hold `Alt` to bypass snapping.
- **Adjust styles:** change font size, text/background color, alignment, width, height, or image path in the inspector.
- **Move:** drag an element with **Drag mode** (enabled by default). Use **Select parent** to move a containing group. Movement is saved as standard CSS `translate`.
- **Manage slides:** real slide thumbnails appear in the sidebar. Drag a thumbnail or its grip to a blue insertion line between pages, or use the up/down buttons. Use **＋ New slide** at the end of the sidebar to create a page matching the deck’s normal slide template. Duplicate and delete pages with the toolbar; at least one page is retained. Hardcoded footer numbers must still be updated manually.
- **Work with multiple elements:** Shift/Cmd/Ctrl-click to select multiple elements, then move or style them together. Group elements from the same container using **Group** (`Cmd/Ctrl+G`), and ungroup with `Cmd/Ctrl+Shift+G`. Grouping fixes the affected container’s current geometry to prevent flow-layout siblings from shifting.
- **Manage layers:** select elements from the Layers list, bring them forward/backward, hide/show them, or lock/unlock them. Locked elements cannot be moved, resized, restyled, or deleted through visual controls. Grouping is blocked if the affected container has locked siblings. Lock state is saved in a standard `data-slide-locked` attribute.
- **Add images:** use **＋ Image** or drop an image onto the canvas. Replace a selected image, crop it with the inset slider, or reset cropping. New images are embedded as data URLs (maximum 8 MB per image), so exporting does not require copying new image files. Existing image paths remain intact.
- **Keyboard controls:** Delete/Backspace removes unlocked selected elements; arrow keys move them by 1 px, or 10 px with Shift. Undo and redo include resizing, grouping, image operations, and slide management.
- **Save:** click **Save file** or press `Cmd/Ctrl+S`. A side-by-side line diff shows the original and edited HTML before you confirm saving. Cancel returns to editing. Each confirmed save backs up the previous file under `.slide-editor-backups/`. If another editor or AI has changed the original file, saving is blocked to prevent overwriting those changes.
- **Export:** download the edited HTML. Relative paths are retained, so keep exported HTML with the matching CSS, JavaScript, and assets.
- **Export PDF / PPTX:** export the current page order, including unsaved visual edits, as a 16:9 PDF or PowerPoint `.pptx`. PDF uses a 2560 × 1440 image per page to preserve appearance; its text is rasterized. PPTX exports browser-measured native text boxes, independent pictures and basic shapes. Inline text styles are retained and wrapped paragraphs are split into editable line boxes to preserve positioning. Background gradients, shadows and decorative surfaces may be images with editable text on top; SVG, transformed groups, clipped containers and other complex effects may be rasterized as a whole. Fonts and text metrics can differ in PowerPoint. Exports include speaker notes in PPTX when available. Generation runs locally (native WebKit capture for macOS PDF; DOM-to-PowerPoint conversion and bundled canvas capture for PPTX), has progress/cancellation, and never overwrites your HTML. External images must allow CORS access.
- **Present:** open the saved deck in a new tab. Save edits before presenting.

## Choose an export format

| What you need | Format | What to expect |
| --- | --- | --- |
| Continue editing in Slide Studio or keep an editable source backup | HTML | Preserves the HTML structure and applied edits. Keep any resources that are still linked separately. |
| Send a fixed visual copy for viewing or printing | PDF | Each page is an image; text is not selectable and individual objects cannot be edited. |
| Let someone edit text, images and basic shapes in PowerPoint | PPTX | These elements remain editable where supported; complex effects may be images, and fonts or line breaks can differ. |

Keep an HTML copy even when delivering PDF or PPTX. Slide Studio imports HTML decks; it cannot reopen a PDF or PPTX as an editable slide deck.

Before sharing, apply or revert pending source edits, export the chosen format, and open the downloaded file in its intended viewer to check page order, fonts and images. Export includes current canvas edits but does not save them back to the original file or browser draft. For HTML that still references separate files, include those files with the same relative paths; remote URLs still require connectivity.

## Keyboard and modifier quick reference

Use `Cmd` on macOS and `Ctrl` on Windows/Linux for the shortcuts below. For element operations, click an element on the canvas first. Arrow keys, Delete/Backspace, and grouping shortcuts do not act on the selection while you are typing in text, the source panel, or a property field.

| Action | Shortcut |
| --- | --- |
| Review changes before saving | `Cmd/Ctrl+S` |
| Undo a visual edit | `Cmd/Ctrl+Z` |
| Redo a visual edit | `Cmd/Ctrl+Shift+Z` |
| Move selected unlocked elements by 1 px | Arrow keys |
| Move selected unlocked elements by 10 px | `Shift` + arrow keys |
| Delete selected unlocked elements | `Delete` or `Backspace` |
| Group / ungroup selected elements | `Cmd/Ctrl+G` / `Cmd/Ctrl+Shift+G` |
| Add or remove an element from the selection | `Shift`, `Cmd`, or `Ctrl` + click |
| Temporarily bypass snapping when dragging or resizing | Hold `Alt` (`Option` on Mac) |
| Keep the aspect ratio when resizing from a corner | Hold `Shift` |
| Finish inline text editing | `Esc` |

To undo a visual edit after working in the source panel or inline text, return focus to the canvas first, or use the toolbar's **Undo** / **Redo** buttons. Unapplied source changes are handled separately with **Apply source** or **Revert source**.

In the online editor and tutorial's in-page presentation, `Right` / `PageDown` goes forward, `Left` / `PageUp` goes back, and `Esc` exits. These keys navigate slides during presentation rather than moving elements. A saved local deck opened in its own tab uses that deck's own navigation controls.

## Source and visual editing together

Clicking an element automatically opens the source panel, scrolls to its HTML, highlights the corresponding code, and displays its line number. Mapping follows the selected DOM element, so identical text in multiple places is distinguished correctly.

The source panel includes HTML syntax coloring, and its selection highlight stays visible when the canvas has focus. You can edit the full HTML in the source panel and click **Apply source** to update the canvas. If source edits have not been applied, selecting another element preserves that draft. Apply it or click **Revert source** to resume automatic source navigation. Saving and exporting require you to resolve pending source edits first.

## Readable HTML for people and AI

- Existing tags, classes, external stylesheets, and relative asset paths are preserved.
- Element style overrides use regular inline CSS.
- There is no proprietary document format and no screenshot-based representation of slides.
- Source view adds line breaks before common block elements. Applying that source saves the formatted structure.
- Browser HTML serialization can normalize quotes, tag case, and other formatting. Byte-for-byte minimal diffs are not guaranteed.

## Troubleshooting

### Saving or exporting is blocked by unapplied source edits

Typing in the source panel creates a draft that has not yet updated the canvas. Before choosing an action, copy any source text you want to keep into a separate text file; **Export HTML** is also blocked while this draft is pending.

- **Apply source** replaces the canvas with the source draft and marks the document as unsaved. Check the result, then save and confirm the diff, or export HTML. Applying alone does not write to the original file or browser draft.
- **Revert source** discards the pending source text and fills the panel from the current canvas, including its unsaved visual edits. It does not reload the last saved file or undo those canvas edits.
- If applying reports that `.slide` elements are required, correct the draft to include a slide container, or copy the draft elsewhere before reverting. The rejected source remains in the panel so you can fix it.

After resolving the draft, retry the blocked action. Refreshing the page is not needed and may discard work.

### The local editor cannot connect, or startup reports “Address already in use”

These steps apply to the Python local browser edition:

1. From the repository root, run `python3 slide-editor/server.py` and keep that terminal open. Visit **http://127.0.0.1:8765/** on the same computer using HTTP. Opening `slide-editor/index.html` directly does not start the file service.
2. If you used the macOS `.command` launcher, it opens the browser before starting Python. Refresh once the server prints the editor URL after binding its port. If the page still cannot connect, check the terminal for errors and confirm that the server is still running.
3. If the terminal reports `Address already in use`, another process holds port 8765. If it is an editor you already started, reuse its browser page. To switch to a different checkout, preserve unsaved edits, stop the old server with `Ctrl+C` in its terminal, then start the intended checkout. Its file list comes from that checkout's repository.
4. If Python is missing or the script path cannot be found, check that Python 3.9 or newer is available and that the terminal is in the repository root. Restarting the server alone does not save unsaved browser edits.

The packaged macOS app selects its own free port. The hosted online editor does not require this Python server.

### A local deck is missing from the dropdown

For the Python local browser edition, check the following before refreshing:

1. Put the deck inside the repository that contains the running `slide-editor/server.py`, for example `my-slides/index.html` beside the `slide-editor/` folder. Files elsewhere on your computer are not discovered. Copy the complete deck folder with its resources to preserve relative paths.
2. Check the actual file extension: `.html` and `.htm` are supported regardless of case; a file ending in `.html.txt` is not.
3. Keep decks out of excluded directories: `slide-editor`, `.slide-editor-backups`, `dist`, `web-dist`, `node_modules`, `.git`, and directories ending in `.app`. Use a separate deck folder under the repository root.
4. If the file is a symbolic link, its resolved target must also be an HTML file inside the project and outside `slide-editor`. Broken links and links to external files are omitted.

Preserve any unsaved work before refreshing, then choose the deck and click **Open**. Appearing in the list does not guarantee slide compatibility: the HTML still needs `.slide` containers. In the hosted web edition, use **Import HTML / folder** instead; its dropdown does not scan your computer.

### An element cannot be edited, or disappeared after Hide

Select the affected slide first, then find the element in **Layers**. Click its row without holding a modifier key to work on that element alone; hidden elements can still be selected from this list.

- **Locked:** a lock icon can mean that the element itself or a containing group is locked. Select the locked element or container and click **Lock / Unlock**. If a child remains locked, use **Select parent ↑** or select its container in Layers and check the parent lock; toggling only the child does not unlock its ancestor.
- **Hidden:** select the hidden element (marked `◌`) and click **Hide / Show**. If its container was hidden, restore that container instead. Unlock the affected element and its locked ancestors before changing visibility.
- **Just made the change:** the toolbar's **Undo** button can reverse a hide or lock action while it remains in the current undo history.

Hiding does not delete the element. Its hidden state is retained when saving or exporting HTML, so show it again before exporting or presenting if you want it visible. If your own CSS hides the element, check that CSS or the source panel; **Hide / Show** does not remove rules from external stylesheets.

### Folder import opens the wrong page or reports missing `.slide` containers

The online editor imports one HTML document from the selected folder. It prefers `index.html` or `index.htm` at that folder's root (case-insensitive); otherwise it selects the first HTML file after sorting relative paths by name. It does not combine multiple HTML files into one presentation. If the chosen file has no `.slide` containers, import stops rather than trying the next file.

1. Check whether a general website homepage or an older export is being selected instead of your deck.
2. Prepare a separate copy containing the intended HTML and its required CSS, images and fonts. Keep their relative directory structure, including resources referenced by nested stylesheets. Move unrelated HTML files out of this import copy; keep the originals intact.
3. Import that folder again. For a self-contained deck with no separate local resources, select just its HTML file instead.

Renaming a normal webpage to `index.html` does not make it a slide deck: the chosen document still needs `.slide` containers. The Python local browser edition uses the file dropdown and **Open** to choose a specific deck instead.

### Images or styles are missing after import

For the online editor, use **Import HTML / folder** to select the complete deck folder when the HTML references separate stylesheets, images, or fonts. Keep the original directory structure. For the local browser edition, keep the deck and its resources together inside the repository. Moving only the HTML can break relative paths.

Remote resources still require a network connection. If an image appears on the canvas but is missing from a PDF or PPTX export, check whether its server allows CORS access, or replace it with a local image and import the complete folder again.

### Exported HTML does not turn pages like the editor's Present mode

**Export HTML** saves the deck markup and restores its original script tags. It does not add Slide Studio's presentation controls or navigation script. The online editor's **Present** preview supplies its own navigation while disabling the deck's scripts, so a working preview does not verify the original deck's interactive behavior.

Folder import embeds supported local styles and visual resources, but it does not bundle JavaScript files referenced by `<script src="…">` or files fetched by those scripts. For example, an exported deck containing `<script src="js/slides.js"></script>` still needs `slides.js` in a `js/` subfolder next to the exported HTML. Remote scripts and other remote resources still need connectivity.

Keep the original deck folder and place a copy of the exported HTML alongside the original HTML, with a different filename, to check its own navigation before sharing. Include any script files and their dependencies that it still references. If the original deck has no navigation, import the export into the online editor and use **Present**, or share PDF/PPTX for use in a separate viewer. Do not assume that importing a folder makes every deck a standalone offline HTML file.

### PDF or PPTX export stalls, fails, or takes time to cancel

Click **Cancel** in the export dialog, or press `Esc`, and wait for the dialog to close before retrying. Cancellation is checked between export stages; an image render, resource request or file-generation step already in progress may finish first. The progress bar counts completed pages, so it can pause while a complex page is being processed.

After the dialog closes, preserve your current edits with **Export HTML** before refreshing or switching decks. PDF/PPTX export does not save those edits to the original file or browser draft.

- **Resource-loading error:** check the image or font URL shown in the error, if any. Remote images must permit CORS access even if they display on the canvas. Use local resources in a complete folder import when appropriate, preserving relative paths.
- **“Unable to load …” naming an export library:** the editor could not load a bundled file from `/slide-editor/vendor/`. For a self-hosted web edition, rebuild and serve the complete `web-dist/` output rather than copying only `index.html`.
- **Rendering timeout or a repeatable failure on a complex deck:** try the built-in tutorial after preserving your work. If it exports successfully, test a copy of the affected deck with fewer pages, smaller images or simpler effects. Keep the original intact and include the format, error text and a minimal example when reporting the problem.

### Importing, adding an image, or saving reports a size limit

These limits apply at different stages:

| When it happens | What to do |
| --- | --- |
| Folder import exceeds the displayed 50 MB total limit | Every selected file counts, including unused images, exports and backups. Prepare a separate folder containing the deck and its referenced resources, keep their relative paths, and import that folder. Keep the originals intact. |
| Import reports that the resulting HTML is too large | Embedded resources can make the HTML larger than the source files. Resize or compress large images in a copy of the deck, then import again. Removing unrelated files alone will not shrink resources embedded in the HTML. |
| Adding or replacing an image exceeds the displayed 8 MB limit | Resize or compress that image before selecting it again. Renaming the file does not reduce its size. |
| Saving a file through the Python local server reports that the file is too large | The 20 MB limit applies to the whole save request, including its JSON encoding, so an HTML file just under 20 MB may still exceed it. Resolve pending source edits and export HTML to preserve the current work before reducing embedded images. |

Passing the import limit does not guarantee that the same document fits the local server's save limit. **Save in browser** uses browser storage instead of that Python endpoint; keep an exported HTML backup of important work.

### Saving reports that the original file was modified externally

In the local browser edition, this means another program changed the file after you opened it. The same warning can appear in the online editor when another tab saves a newer version of the browser draft.

1. Use **Export HTML** to preserve your current canvas edits first.
2. Reopen the file or browser draft to load the latest saved version.
3. Compare it with your exported copy, combine the changes you need, and save again.

Before each successful local file save, the server backs up the previous file under `.slide-editor-backups/`, grouped by timestamp and the original relative path. Check that folder when you need an older local version.

### Local saving reports a backup or file-permission error

The Python local browser edition must back up the original HTML before replacing it. If creating the backup fails, the original file is left unchanged and the save is not complete.

1. Keep the editor open. Resolve pending source edits and **Export HTML** to preserve your current work before refreshing or reopening the deck.
2. Check the path shown in the error. The repository's `.slide-editor-backups` must be a writable directory. If a regular file has that name, preserve it under another name or location so the server can create the directory; do not delete existing backups.
3. Check that the account running Python can write to the backup location and the deck's parent directory, and that the disk has free space. Saving creates a temporary file beside the deck before replacing the original, so access to the HTML file alone is not enough.
4. Once the problem is resolved, retry **Save file** and confirm the diff. There is no need to reopen the deck first if the original has not changed. If a conflict warning appears, follow the external-modification steps above.

A backup folder can remain after a failed save; its existence alone does not prove that the edited HTML was saved. These checks apply to the Python server, not the online editor's **Save in browser** storage.

### Restore an older local HTML file from a backup

For the Python local browser edition, each backup contains the HTML **before** that save. The timestamp names the save that created the backup, not the time the old content was originally written.

1. Preserve your current work first: resolve pending source edits and **Export HTML** if the canvas has unsaved changes. Also keep a copy of the current file on disk.
2. Open the repository's hidden `.slide-editor-backups/` folder in your file manager. Inside the desired timestamp folder, follow the original deck path; for example, `.slide-editor-backups/<timestamp>/my-slides/index.html`.
3. Copy that HTML into the original deck directory under a new name, such as `my-slides/recovered.html`. Keep the current file and backup intact while checking the recovered copy. Placing it beside the original preserves the starting location for relative resource paths.
4. Refresh the editor, choose `my-slides/recovered.html` from the dropdown, and click **Open**. Check the text, page order, images and styles before continuing to edit the recovered copy. Backup folders themselves are excluded from the deck dropdown.

These backups contain only the saved HTML file. They do not restore separate CSS, JavaScript or image files, or edits that were never saved. If external resources have changed, recover those separately from your own copies or version history. The online editor's browser drafts do not create this local backup folder.

### Save in browser did not update the file on my computer

**Save in browser** writes a draft to IndexedDB for this device and site origin. Use **Export HTML** to download the edited document. Browser drafts do not sync between devices and can be cleared or evicted, so export important changes as a durable backup.

### A saved browser draft is missing

Before clearing site data or importing another copy, check where the draft was saved:

1. Use the same device, browser, and browser profile. A private browsing session has separate storage; its drafts may disappear when the session ends.
2. Open the original editor address. Storage is separate for each scheme, hostname, and port: the production Vercel address, a preview deployment, `localhost:8766`, and `127.0.0.1:8766` do not share drafts.
3. Check the deck dropdown and click **Open** on the saved deck. Seeing the tutorial does not by itself mean your imported drafts are gone.
4. If another editor tab still contains the work, resolve any pending source edits and **Export HTML** from that tab before refreshing or closing it. Reimport that exported copy where you want to continue.

If the browser storage has actually been cleared or evicted, reimport your latest exported HTML backup. The hosted editor has no cloud copy of browser drafts to restore. Reset tutorial only resets the practice copy; it is not a recovery action for an imported deck.

### An imported webpage does not display as slides

Check that the HTML organizes pages in `.slide` containers and uses a 1280 × 720 canvas. Original scripts are paused during editing, so content or charts generated by JavaScript need a static version before import.

For the Chinese troubleshooting instructions, see the [中文常见问题](guide.zh-CN.md#常见问题).

## Current limitations

- PPTX supports native text, pictures and basic shapes, but does not turn SVG/chart artwork into native editable chart data. Complex effects can remain images, and wrapped text uses one box per displayed line. PDF text is not selectable. Free-form image crop boxes and arbitrary rotation controls are not available. Image cropping currently applies a symmetric percentage inset.
- Grouping converts the affected container to explicit positions; undo restores its previous layout. Complex transformed/rotated layouts may require source adjustments.
- The Python local server accepts save request bodies up to 20 MB, including JSON encoding overhead. Embedded images increase HTML size. Large documents use a simpler diff, and undo history is capped to limit memory usage.
- Original scripts are disabled in the editing canvas and restored on save/export. Script-generated content, dynamic charts, and custom interactions are not supported in the canvas. Static images and SVG can be displayed.
- External CSS files are loaded but cannot be edited through the inspector; element changes are stored in the HTML.
- Only HTML files under the project folder can be opened through the editor API.

## Local operation

The server binds to `127.0.0.1`; edit and save requests are handled locally. Decks can still load external resources referenced by their own HTML/CSS. Keep the server on your own computer and use trusted decks. This is a local editing tool, not a hosted multi-user service.

## Project files

| File | Purpose |
| --- | --- |
| `slide-editor/server.py` | Local HTTP server, deck discovery, backups, and save conflict detection |
| `slide-editor/index.html` | Editor interface |
| `slide-editor/editor.js` | Visual editing, source mapping, undo/redo, and serialization |
| `slide-editor/enhancements.js` | Resize/snap tools, thumbnails, images, layers, groups, source coloring, and save review |
| `desktop/macos/SlideStudio.swift` | Native Mac window, bundled local service, file picker, downloads, and app lifecycle |
| `slide-editor/exports.js` | Export orchestration, PDF capture and file generation |
| `slide-editor/vendor/` | Pinned export libraries and license notices |
| `slide-editor/desktop.js` | Optional integration with the Mac host |
| `slide-editor/i18n.js` | Chinese, English, and Japanese UI translations |
| `slide-editor/editor.css` | Editor layout and responsive styles |

For JavaScript syntax checks during development:

```sh
node --check slide-editor/editor.js
node --check slide-editor/i18n.js
node --check slide-editor/enhancements.js
node --check slide-editor/exports.js
```
