# Third-party notices

The [LICENSE](LICENSE) covers this project's own source code. The items below belong to others and keep their own terms.

## Software and models

| Item | Used for | Licence |
|---|---|---|
| [Ultralytics YOLO](https://github.com/ultralytics/ultralytics) | Running and training the detectors | AGPL-3.0, or a commercial licence from Ultralytics |
| `speech_bubble_detector.pt` | Bubble segmentation; YOLOv8m-seg fine-tuned for this project | AGPL-3.0 by default under [Ultralytics' terms](https://www.ultralytics.com/license) |
| `text_detector.onnx` | Text detection; YOLO12m from [deepghs/AnimeText_yolo](https://huggingface.co/deepghs/AnimeText_yolo) | GPL-3.0 on its model page; the file's metadata says AGPL-3.0 |
| `lama_manga_dynamic.onnx` | Inpainting; from [ogkalu/lama-manga-onnx-dynamic](https://huggingface.co/ogkalu/lama-manga-onnx-dynamic) | Apache-2.0 |
| [MangaOCR](https://github.com/kha-white/manga-ocr) | Reading Japanese text | Apache-2.0 |

If you offer a modified version of this app over a network, AGPL-3.0 requires you to make its source available to the users.

## Training data

The bubble detector was trained using the Manga109-s dataset. The dataset may not be passed on to third parties, so no pages from it are included here. Request access from [manga109.org](http://www.manga109.org/).

## Demo artwork

The images in `docs/images/` show *Give My Regards to Black Jack* by SHUHO SATO (ブラックジャックによろしく　佐藤秀峰), downloaded from [densho810.com](https://densho810.com/free/). Its terms allow copying and adaptation, including commercially, with the title and author credited.

## Fonts

The fonts in `Frontend/static/fonts/` are the property of their designers, including Blambot, Comicraft and Apostrophic Labs. They are **not** covered by this project's licence. Check each designer's terms before using or redistributing them.
