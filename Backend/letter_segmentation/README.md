# Letter segmentation

A small model that marks which pixels are lettering inside a region drawn around a bubble or sound effect. The app [downloads it from Hugging Face](https://huggingface.co/bubblewright/manga-letter-segmentation) to `Backend/models/letter_segmentation.onnx`; the rules in [`inpainting/text_mask.py`](../inpainting/text_mask.py) then only complete letters it marked partly. Without the file, the rules do all the work, but they miss thin handwriting and sometimes mark dark artwork.

Scores of the run of 25 December 2026, on 1,127 pieces of lettering checked by hand, from books it never saw:

| | Overlap, text | Overlap, sound effects |
|---|---|---|
| Model | 0.92 | 0.81 |
| Rules | 0.75 | 0.59 |

It takes about 0.15 seconds per region on a laptop processor.

## Data

| What | Where | Terms |
|---|---|---|
| Pages | [Manga109-s](https://huggingface.co/datasets/hal-utokyo/Manga109-s), the release of 21 May 2026. Older ones have other page sizes and are refused. | No passing on to third parties. Trained models may be published if the use of Manga109-s is stated clearly. |
| Masks | [Manga Layout](https://huggingface.co/datasets/mayocream/manga-layout) of 8 December 2026 | Each source keeps its terms. Only text and sound effect masks are used. Its Danbooru part is left out, because the artists have not agreed to such use. |
| More comics | Pepper&Carrot by David Revoy and Golden Age comics, both from Manga Layout | CC BY 4.0, and public domain |
| Fonts | Any Japanese fonts under the [SIL OFL](https://openfontlicense.org/) | For made-up sound effects. The notebook downloads 15 of them. |

Never commit pages, crops or labels here. If you train on Kaggle or Colab, keep the notebook private.

## Steps

[`train.ipynb`](train.ipynb) does everything on Kaggle or Colab. You only need access to Manga109-s on Hugging Face and a read token; the code comes from the main branch of this repository, so push changes before training with them. By hand, from `Backend`:

```bash
pip install pycocotools onnx onnxruntime
python -m letter_segmentation.prepare --labels manga109 --images images --extra western western/images --output index
python -m letter_segmentation.train --index index --images images --output trial --books 4 --epochs 3
python -m letter_segmentation.train --index index --images images --output full --fonts fonts
python -m letter_segmentation.export --index index --images images --run full
```

- **Resuming:** repeat the same `train` command after a session ends. It goes on from `last.pt`.
- **Judging:** `export` scores the model and the rules on masks checked by hand, from books kept out of training, and writes `report.json` beside `letter_segmentation.onnx`. Add `--earlier other.onnx` to score an older model on the same masks.
- **Adopting:** a new model has to beat the rules there and in `python -m inpainting.evaluate` (add `--rules` for the scores of the rules), and take under a second per crop on a CPU.
