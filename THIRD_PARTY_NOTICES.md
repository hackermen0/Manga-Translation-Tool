# Third-party notices

The [LICENSE](LICENSE) covers this project's own source code. The items below belong to others and keep their own terms.

## Software and models

| Item | Used for | Licence |
|---|---|---|
| [Ultralytics YOLO](https://github.com/ultralytics/ultralytics) | Training the detectors | AGPL-3.0, or a commercial licence from Ultralytics |
| `speech_bubble_detector.pt` and `.onnx` | Bubble segmentation; YOLOv8m-seg fine-tuned for this project | AGPL-3.0 by default under [Ultralytics' terms](https://www.ultralytics.com/license) |
| `text_detector.onnx` | Text detection; YOLO12m from [deepghs/AnimeText_yolo](https://huggingface.co/deepghs/AnimeText_yolo) | GPL-3.0 on its model page; the file's metadata says AGPL-3.0 |
| `letter_segmentation.onnx` | Finding letters; [trained for this project](https://huggingface.co/bubblewright/manga-letter-segmentation), starting from torchvision's MobileNetV3 | AGPL-3.0; see the training data below |
| `lama_manga_dynamic.onnx` | Inpainting; from [ogkalu/lama-manga-onnx-dynamic](https://huggingface.co/ogkalu/lama-manga-onnx-dynamic) | Apache-2.0 |
| [MangaOCR](https://github.com/kha-white/manga-ocr) | Reading Japanese text; its model, converted to ONNX, is the three `manga_ocr_*` files | Apache-2.0. Its text part started from [Tohoku NLP's Japanese BERT](https://huggingface.co/tohoku-nlp/bert-base-japanese-char-v2), CC BY-SA 4.0 |

If you offer a modified version of this app over a network, AGPL-3.0 requires you to make its source available to the users.

## Training data

The bubble detector and the letter model were trained using the Manga109-s dataset. The dataset may not be passed on to third parties, so no pages from it are included here. Request access from [manga109.org](http://www.manga109.org/).

The bubble masks come from [MangaSegmentation](https://huggingface.co/datasets/MS92/MangaSegmentation), Copyrighted by Minshan Xie. That page allows academic and commercial use with credit, but the annotation files name CC BY-NC 4.0, which is non-commercial. Check with its authors before commercial use.

The letter masks come from [Manga Layout](https://huggingface.co/datasets/mayocream/manga-layout), which partly builds on MangaSegmentation, so the same question applies to the letter model. Its other sources are [COO](https://github.com/ku21fan/COO-Comic-Onomatopoeia), the [manga text masks](https://doi.org/10.5281/zenodo.4511796) of Julián Del Gobbo and Rosana Matuk Herrera, and *Pepper&Carrot* by David Revoy (all CC BY 4.0), and public domain comics.

## Demo artwork

The images in `docs/images/` show pages from [*Pepper&Carrot*](https://www.peppercarrot.com) episodes 26, 34 and 35 by David Revoy, in the Japanese translation by guruguru. They are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The Japanese lettering was replaced with an English translation made in Bubblewright, and the images were cropped and resized.

## Fonts

The fonts in `Frontend/static/fonts/` keep their own licences, which allow passing them on:

| Font | Licence |
|---|---|
| Bangers | [SIL Open Font License 1.1](Frontend/static/fonts/Bangers-OFL.txt) |
| Comic Neue | [SIL Open Font License 1.1](Frontend/static/fonts/ComicNeue-OFL.txt) |
| Covered By Your Grace, by Kimberly Geswein | [SIL Open Font License 1.1](Frontend/static/fonts/CoveredByYourGrace-OFL.txt) |
| Patrick Hand, by Patrick Wagesreiter | [SIL Open Font License 1.1](Frontend/static/fonts/PatrickHand-OFL.txt) |
| Luckiest Guy and Permanent Marker | [Apache License 2.0](Frontend/static/fonts/PermanentMarker-LuckiestGuy-LICENSE.txt) |

Please don't add fonts here that may not be passed on. Users add those themselves, and they are kept outside the project.
