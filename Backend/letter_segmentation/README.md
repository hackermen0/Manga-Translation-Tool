# Letter segmentation

A small model that marks which pixels are lettering inside a region drawn around a bubble or sound effect. It is meant to replace the rules in [`inpainting/text_mask.py`](../inpainting/text_mask.py), which miss thin handwriting and sometimes mark dark artwork. The app doesn't use it yet: it has to beat the rules first.

## Data

| What | Where | Terms |
|---|---|---|
| Pages | [Manga109-s](https://huggingface.co/datasets/hal-utokyo/Manga109-s), the release of 21 May 2026. Older ones have other page sizes and are refused. | No passing on to third parties. Trained models may be published if the use of Manga109-s is stated clearly. |
| Masks | [manga109-segmentation](https://huggingface.co/datasets/mayocream/manga109-segmentation) v3.0.0 | Each source keeps its terms. Only text and sound effect masks are used. |
| Fonts | Any Japanese fonts under the [SIL OFL](https://openfontlicense.org/) | For made-up sound effects. The notebook downloads 15 of them. |

Never commit pages, crops or labels here. If you train on Kaggle or Colab, keep the notebook private.

## Steps

[`train.ipynb`](train.ipynb) does everything on Kaggle or Colab. You only need access to Manga109-s on Hugging Face and a read token; the code comes from the main branch of this repository, so push changes before training with them. By hand, from `Backend`:

```bash
pip install pycocotools onnx onnxruntime
python -m letter_segmentation.prepare --labels annotations --images images --output index
python -m letter_segmentation.train --index index --images images --output trial --books 4 --epochs 3
python -m letter_segmentation.train --index index --images images --output full --fonts fonts
python -m letter_segmentation.export --index index --images images --run full
```

- **Resuming:** repeat the same `train` command after a session ends. It goes on from `last.pt`.
- **Judging:** `export` scores the model and the rules on hand-painted masks from books kept out of training, and writes `report.json` beside `letter_segmentation.onnx`.
- **Adopting:** the model has to beat the rules there and in `python -m inpainting.evaluate`, and take under a second per crop on a CPU.
