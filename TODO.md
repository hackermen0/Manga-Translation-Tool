# To do

Started 24 December 2026, from comparing a finished 7-page chapter with its original.
Tick items with `[x]` when they are done **and checked on a real page**.

Scores to beat (one reviewer's judgement of that chapter):

| Area | Score |
| --- | --- |
| Finding text | 7/10 |
| Speech and thoughts, meaning | 7/10 (about 37 of 43 right) |
| Sound effects, meaning | 3/10 (about 4 of 15 right) |
| Sound effects, look | 7/10 |
| Cleaning | 8/10 |
| Lettering | 5/10 |

## 1. Quick fixes

- [x] **Apostrophes:** Komika Hands (regular and bold) draws `'` as a double quote, giving `IT"S`. Use the curly `’` instead, in the editor and the export.
- [x] **Sliced text:** in the export, each line's border is painted over the line above it. Draw all borders first, then all letters.
- [x] **Hidden translation failures:** when Gemini fails, the server still reports success and leaves the text as it was. Show an error instead.
- [x] **Long words:** a word too long for its line wraps in the editor but runs off the side in the export ("SO HAPPY~~~..." on page 7)

## 2. Reading and translation

Most wrong meanings start as misread Japanese. The translator only gets the text, so it cannot notice.

- [x] **Replace the retired Gemini model.** The app asked for `gemini-2.5-flash`, which Google has redirected to the smaller `gemini-3.5-flash-lite` since 1 December 2026. Use `gemini-helium` (has a free tier and accepts images), with the least thinking: the default took 80 seconds for one page and cost far more
- [ ] **Let Gemini see the page along with the text**, so it can correct misread words. Tested on 25 December 2026 with Gemini Helium: of the 19 lines that were wrong, text only fixed 4 and text plus the page fixed all 19.
  - [x] Try it on the 7 pages
  - [x] Add it to the app, off until turned on in Settings
  - [ ] Keep names spelled the same on every page (the test gave both "Akkun" and "Ak-kun"). Part of section 8
- [x] **Check the cheaper requests on a whole chapter.** Compared on 25 December 2026, one run each, 57 lines judged by one reviewer against the art:

  | Version | Right | Weak | Wrong | Cost of 7 pages |
  | --- | --- | --- | --- | --- |
  | Old Flash model, text only | 36 | 7 | 14 | unknown |
  | Gemini Helium, text only | 36 | 9 | 12 | 0.36¢ |
  | Gemini Helium, text and page image | 54 | 3 | 0 | 0.92¢ |

  Decided: the page image stays off by default, because cost comes first. Users can turn it on in Settings.

- [ ] Check the sound effect wording: the translator should give short sound words, and full sentences for thoughts and captions
- [x] Send bubbles in reading order, so sentences split over several bubbles keep their meaning (page 5: き / きれーだから)
- [ ] Clean up reading noise before translating: stray quotes and brackets, and wavy lines read as `...!!...???`

## 3. Finding text

- [ ] Tell background signs from sound effects. 中央口 (page 4) and 東口 (page 5) were erased, which also damaged the ear next to the sign on page 4. Gemini recognised 中央口 as a sign when it saw the page
- [ ] Find faint, outlined and split sound effects (missed: にぱっ on page 3, the ズ of ズイ on page 6)
- [ ] Find small text outside bubbles (missed: し…… and the line at the bottom of page 7)
- [ ] Split joined bubbles automatically (currently a manual tool)

## 4. Cleaning

- [x] **Train the letter-finding model** on Kaggle or Colab ([instructions](Backend/letter_segmentation/README.md)), for lettering over busy artwork
  - [x] Rehearse the whole notebook on stand-in pages, and let it fetch the code, pages and fonts by itself
  - [x] Ask for access to [Manga109-s](https://huggingface.co/datasets/hal-utokyo/Manga109-s) on Hugging Face (the 2026 release; masks do not fit older ones)
  - [x] Full run, with checked masks and more comics from [Manga Layout](https://huggingface.co/datasets/mayocream/manga-layout) (`layout`)
  - [x] Bring back `letter_segmentation.onnx` and `report.json`
  - [x] Compare with the rules: overlap with the checked masks went from 0.75 to 0.92 for text and from 0.59 to 0.81 for sound effects. The app uses the model, and the rules complete letters it marked only partly
  - [x] Let the app and `download_models.py` fetch it
- [x] Keep drawn caption boxes when clearing their text (the box around ずっと裏にいた on page 7 was lost)
- [ ] White letters on black are still partly missed when thin or packed closely (距離 and …… in the black burst on page 20)

## 5. Lettering

- [x] Better automatic text sizing: one normal size for the page, smaller only where the text doesn't fit. On the 7 finished pages it is 1.6 px from the sizes set by hand on average, and was 4.2
- [x] Keep text inside the bubble's real shape, not its bounding box ("BECAUSE" touches both sides on page 4)
- [x] Break long words between syllables, and only when that makes the text much larger ("BECAU-SE" and "PRETT-Y" on page 5)
- [ ] Warn when text is too small to read (some was 6 px) and suggest larger scans
- [ ] Warn about text overflow and missing translations before exporting ([ideas](docs/qc-tab-ideas.md))

## 6. Panels, layers and Photoshop export

A good PSD file needs a page that is already split into parts, so these go in order. Today the Layers panel is a flat list that is not saved with the chapter, and the export ignores it.

- [ ] **Panels.** Find the panels of each page, and let the user draw, move, split and delete them
  - [ ] Handle slanted panels, art that runs to the page edge, and pages without clear borders
  - [ ] Find them automatically. Manga109-s marks the panels on its pages, so our own model is possible; try simpler rules on the borders first
- [ ] **Layers as a tree:** page, then panels, then the bubbles and sound effects in each

  ```
  Page
    Panel 1
      Bubble: "Let's go!"
      Sound effect: FLINCH
    Panel 2
    Not in a panel
    Redrawing
    Cleaned page
    Original page
  ```

  - [ ] Put each bubble in the panel that holds most of it. Those that cross borders can be moved by hand
  - [ ] Choosing a layer selects it on the page, and the other way round
  - [ ] Hide, lock, rename and reorder layers and whole panels, with undo
  - [ ] Save the layers with the chapter, and make the export follow them
- [ ] **PSD export**, with the same groups as the layers panel
  - [ ] Separate layers for the original, the cleaned page and the redrawing
  - [ ] Dialogue as real text that can still be edited, with its font, size and border. Sound effects as pictures, because their hand-drawn look is not a Photoshop text style
  - [ ] Look for a library that writes PSD files with editable text, and check its licence
  - [ ] Open the files in Photoshop and in a free program (Photopea, Krita or GIMP), and compare them with the PNG export
- [ ] Use the panels elsewhere too: a better reading order, captions that stop at a panel's edge, and working out who is speaking (section 8)

## 7. Later

- [x] **Dark mode.** System, Light and Dark in Settings now work on every screen, with each of the six themes
  - [x] Dark colours for each of the six themes
  - [x] Replace the colours written straight into the components (over 400 places) with the theme's own
  - [x] Keep the page itself unchanged, and check that text, bubble outlines and tools are easy to see on the dark background
- [ ] **Other translation providers** besides Gemini, such as OpenAI, Claude or DeepL, each with its own key and models in Settings
- [ ] **Translate with a local LLM**, on the user's own computer: free, private and offline, with no key
  - [ ] Connect to a program that runs the model, such as Ollama or LM Studio, so the app doesn't have to include one. Choose the address and model in Settings
  - [ ] Send it the same characters, terms and story as Gemini, shortened for models that can't take as much text
  - [ ] Compare a few models with Gemini on the same pages before recommending any: how good the English is, seconds a page, and the graphics memory each needs
- [ ] Encrypt saved API keys with the system's own key store (they are plain text in the user's settings folder today)
- [ ] Monthly spending limit in Settings, which stops requests when it is reached
- [ ] Translate a whole chapter with one press
- [ ] **Plan MCP support, for real automation.** An AI assistant such as Claude could then work in Bubblewright itself: open a chapter, detect, clean, translate, letter and export
  - [ ] Decide which actions it gets, starting from what the server can already do
  - [ ] Decide what needs the user's yes first: paid Gemini requests, deleting, and replacing edits made by hand
  - [ ] Decide how it sees the result, so that it can check and correct pages. Lettering and export are drawn in the browser today, so the server can't show a finished page by itself
  - [ ] Keep it optional and on this computer only, and never give it the API key
- [ ] Show Gemini's corrected Japanese when it disagrees with the text that was read
- [ ] Trial a free AI redraw of sound effects: a Kaggle or Colab notebook with FLUX.2 klein 4B on about 10 of them. Continue only if most look better and at least 7 of 10 are spelled right
- [ ] Paid image models for redrawing sound effects, as an option in Settings: off by default, showing the price and what is sent
- [ ] Train on webtoons and coloured manga

## 8. Series: everything the translator knows

A series holds what its chapters share, and the translator gets the parts it needs for each page: who is speaking, to whom, and what happened before. Before, each page was translated alone with an empty glossary, so names drifted ("Tsudzura", "Tsuzura") and speakers got swapped. Gemini Helium got all 19 wrong lines right when it saw the page and had room to think, so what it is given matters more than the model.

- [x] **1. Try Magi v2** on the 39 pages of a chapter. It runs without PyTorch with the same results as the original, takes about 1 second a page and is 259 MB
  - [x] It grouped both main characters across the whole chapter, even in flashbacks. Bystanders, hands and feet get mixed up
  - [x] Speakers: right for 90% of bubbles with a tail, but only 60% of thoughts and narration without one. So trust it only when there is a tail
- [x] **2. Series and chapters**
  - [x] Today's workspaces become chapters, each in a series. Nothing on their pages changes
  - [x] Start screen with series, a screen for one series with its chapters, and moving chapters between series
  - [x] New series get a name and the language of their raw pages first, then their chapters. Edit and delete them from the start screen, and chapters from their series
- [x] **3. Series manager**
  - [x] Characters as a graph: a face from the manga for each, and lines for how they are related and what they call each other
  - [x] A sheet for each character: names, pronouns, role, looks, way of speaking and notes
  - [x] Terms and running jokes, story notes, a summary for each chapter, and honorifics (kept by default)
  - [x] "What Gemini sees": the exact text for a page, with its cost
  - [x] Change a name on pages that are already translated
  - [x] Export and import a series
- [x] **4. Send it to Gemini**
  - [x] Only what a page needs, plus the last lines before it. Nothing extra for pages with only sound effects
  - [x] "Fill in from a chapter": suggest characters, relationships, terms, jokes and a summary in one request (1.1¢ at full price for 39 pages, half of that at half price). The user ticks what to keep; nothing they wrote is replaced, and what they skip or delete is not suggested again
  - [x] Compare 18 pages with and without it: every name is right with it, some speakers too, and the tone is steadier. Two short lines got worse. It adds about 430 tokens a page, or 0.03¢ at half price. More thinking made no real difference for 3 to 4 times the price
- [ ] **5. Recognise characters and speakers** with Magi v2
  - [ ] Group the same person across pages and chapters. Name, merge and split them, and learn from corrections
  - [ ] Link each bubble that has a tail to its speaker, and let the user change it. Leave the others empty: a wrong speaker is worse than none
  - [ ] Let "Fill in from a chapter" work out the speakers of thoughts and narration from their words
  - [ ] An optional download that shows its licence first. The app works without it

Keeping it cheap: characters and speakers are worked out on the user's computer, so they use no tokens. Only a few short lines are sent, never whole chapters or pictures of faces.

About Magi v2:

- [Its licence](https://huggingface.co/ragavsachdeva/magiv2) allows personal, research, non-commercial and not-for-profit use. That covers Bubblewright, but not someone who uses it for paid work
- [ ] Ask the author whether we may host the converted model. Do not publish it before there is an answer
- It has no code licence that fits AGPL-3.0, so none of its code is copied
- Its training pages include 1.5 million from MangaDex, with no sign that the artists agreed. Do not train on its output
- To replace it one day: train our own on Manga109-s, whose annotations mark faces and bodies with each character's name. [Manga109Dialog](https://github.com/manga109/public-annotations) has 132,692 pairs of speaker and text, under CC BY 4.0

## 9. Publish the models on Hugging Face

Under a Bubblewright organisation, so people who find the models find the app too.

- [x] Create the [`bubblewright`](https://huggingface.co/bubblewright) organisation
- [ ] Make a Bubblewright logo for it, and for the app, whose icon is still the default Svelte one
- [ ] **Speech bubble model.** Does not need to wait for the letter model. `python huggingface/build.py FOLDER` makes the files to upload
  - [x] Licence: AGPL-3.0, because it was trained with Ultralytics YOLO
  - [x] Test pages: 13 volumes, none of them among the 72 it was trained on (mask mAP50 0.981, mAP50-95 0.904)
  - [x] Take the Kaggle folder name out of the file's training record
  - [x] Model page, example picture and ONNX version
  - [ ] Ask the authors of [MangaSegmentation](https://huggingface.co/datasets/MS92/MangaSegmentation) which licence counts: their page allows commercial use with credit, but the files say non-commercial. Left for now, as their page looks inactive; our page warns about it
  - [x] [Published](https://huggingface.co/bubblewright/manga-speech-bubble-segmentation) on 25 December 2026
- [x] **Letter model.** [Published](https://huggingface.co/bubblewright/manga-letter-segmentation) on 26 December 2026, with its scores and the sources of its masks
  - [ ] Licence: AGPL-3.0 for now, like the app. It is our own network and code, so a freer one such as Apache-2.0 is possible once the MangaSegmentation question is settled
- [x] For both: state clearly that Manga109-s was used (its terms require it), never include its pages, and show examples on Pepper&Carrot pages (CC BY 4.0)
- [x] For both: an ONNX version, a short example to copy, known limits, and a link to the app
- [ ] A free online demo (Hugging Face Space) where people can try a page in the browser
- [x] Upload the converted [Japanese reader](https://huggingface.co/bubblewright/manga-ocr-onnx), crediting kha-white (Apache-2.0), and a bubble model that takes any page size. `download_models.py` fetches both from there, with checksums

## 10. Reach more people

From comparing Bubblewright with other tools on 25 December 2026. Feature lists only; nobody has judged finished pages side by side yet.

- [ ] **Translate into more languages.** Gemini already knows them, so the prompt is the small part
  - [ ] A language for each project, passed to the prompt, with sound effect examples that fit it
  - [ ] Keep saved translations separate for each language
  - [ ] Offer only fonts that have the letters. Of our 24 font files, 5 or 6 cover French, Spanish, Portuguese, German and Italian, all cover Indonesian, and none cover Polish, Turkish, Vietnamese or Russian
  - [ ] Replace "English" in the app's labels
- [ ] **Windows installer**, so nobody needs Python, Node or a terminal. On hold; a first draft exists, never run: `desktop/`, `Backend/Server/desktop.py` and `Backend/desktop_setup.py`. A small installer fetches Python, the packages and the models on first start (the packages are pinned in `desktop/requirements.lock`)
  - [x] Run without PyTorch: packages went from 1,672 to 282 MB, and all models from 786 to 626 MB
  - [ ] Show the editor with [pywebview](https://pywebview.flowrl.com) instead of Electron (246 MB). It uses Edge's WebView2, which comes with Windows 11; the installer has to add it where it is missing
  - [ ] Rework the draft for that: the first-time setup screen was going to run in Electron, so the installer itself has to fetch Python and the packages. The app already downloads the models by itself, with a progress screen
  - [ ] Then remove `main.js`, `desktop/*.js` and Electron from `package.json`
  - [ ] Still missing: an icon, the packaging settings, and a full test
- [ ] Compare finished pages with Koharu and one other tool: 5 *Pepper&Carrot* pages, no fixes by hand, judged without knowing which tool made which
- [ ] Translate with a model on the user's own computer, without an API key
- [ ] Read Korean and Chinese comics (MangaOCR only reads Japanese). Each series already stores the language of its raw pages; the reader and the prompt have to use it

## Done

- [x] Translation settings: own Gemini key kept on this computer, key test and delete, choice of model, page image on or off with a cost warning
- [x] Lower Gemini costs: half-price requests, nothing paid for twice, smaller requests and images, and a list of what each translation used in Settings
- [x] Other websites can no longer send requests to the local server
- [x] Working download links for the two detection models (the old ones pointed to a release that does not exist)
- [x] Start screen with saved workspaces
- [x] Setup screen that downloads missing models with progress, time left and a retry button, and percentages in the terminal
- [x] All models run without PyTorch, with the same results on 47 test pages
- [x] Cleaning that erases only the letters and keeps see-through bubbles and screentone
- [x] Auto Clear SFX finds sound effects by itself
- [x] Zooming keeps the page and its annotations together
- [x] English sound effects in the style of the original, with controls
- [x] Separate pens for bubbles and for sound effects or other text
- [x] Only free fonts in the project. Users add their own from the Typesetting panel, and those stay on their computer
- [x] Gemini key found when the server runs with `--reload`
- [x] Brush strokes look the same in every tab and in the export (not committed yet)
