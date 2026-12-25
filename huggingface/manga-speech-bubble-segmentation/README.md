---
license: agpl-3.0
library_name: ultralytics
pipeline_tag: image-segmentation
tags:
  - manga
  - comics
  - speech-bubble
  - speech-bubble-detection
  - instance-segmentation
  - yolov8
  - onnx
language:
  - ja
model-index:
  - name: manga-speech-bubble-segmentation
    results:
      - task:
          type: image-segmentation
        dataset:
          type: hal-utokyo/Manga109-s
          name: Manga109-s, 13 volumes kept out of training
        metrics:
          - type: mAP50
            name: Mask mAP50
            value: 0.981
          - type: mAP50-95
            name: Mask mAP50-95
            value: 0.904
---

# Manga speech bubble segmentation

Finds the speech bubbles on a manga page and returns the exact shape of each one, not only a box. It is the bubble model of [**Bubblewright**](https://github.com/hackermen0/Bubblewright), a free, open source app for translating, cleaning and typesetting manga.

![A comic page next to the same page with the bubbles found by the model marked in orange](example.jpg)

<sub>Artwork: [*Pepper&Carrot*](https://www.peppercarrot.com), episode 34, by David Revoy. Japanese translation by guruguru. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Bubbles marked in orange by this model.</sub>

| File | Use |
|---|---|
| `manga-speech-bubble-segmentation.pt` | Ultralytics YOLO, for Python and further training |
| `manga-speech-bubble-segmentation.onnx` | ONNX Runtime; input 1 × 3 × height × width, both divisible by 32, with the longer side at 1024 |

## Use it

```bash
pip install ultralytics huggingface_hub
```

```python
from huggingface_hub import hf_hub_download
from ultralytics import YOLO

model = YOLO(hf_hub_download(
    "bubblewright/manga-speech-bubble-segmentation",
    "manga-speech-bubble-segmentation.pt",
))
result = model.predict("page.jpg", imgsz=1024, conf=0.25, retina_masks=True)[0]

if result.masks is not None:
    for outline, score in zip(result.masks.xy, result.boxes.conf):
        print(f"{float(score):.2f}", outline.shape)  # points of the outline, in page pixels
result.save("bubbles.jpg")
```

Keep `imgsz=1024`, the size it was trained at. Bubblewright uses `conf=0.2` to catch more jagged bubbles. A page takes about 1 second on a laptop processor (Ryzen 7 8840HS).

## Results

**Manga.** Measured on 1,221 pages with 14,741 bubbles, from 13 volumes that were not used for training:

| Metric | Box | Mask |
|---|:---:|:---:|
| Precision | 0.965 | 0.966 |
| Recall | 0.971 | 0.977 |
| mAP50 | 0.980 | 0.981 |
| mAP50-95 | 0.954 | 0.904 |

The same pages were used to choose the best training round, so expect slightly lower scores on new manga.

**Other comics.** It was only trained on manga, and does clearly worse elsewhere (IoU 0.5, `conf=0.25`):

| Pages | Bubbles | Compared by | Precision | Recall |
|---|:---:|---|:---:|:---:|
| *Pepper&Carrot* in Japanese, 29 colour pages | 180 | Mask | 0.89 | 0.69 |
| *Fantastic Comics* #17 (1941), 20 pages | 251 | Box | 0.91 | 0.69 |

Labels for these pages come from [Manga Layout](https://huggingface.co/datasets/mayocream/manga-layout).

## Limits

- Bubbles that touch are sometimes returned as one shape.
- Long, thin tails may be cut off.
- Text without a bubble and sound effects are not detected.
- Every training page had at least one bubble, so check the results on pages that have none.
- Trained on Japanese print manga, mostly black-and-white double pages. Webtoons were not tested.

## Training

YOLOv8m-seg, fine-tuned at 1024 px on 6,457 pages with 82,437 bubbles, from 72 volumes of **Manga109-s**. The volumes used for the scores were kept apart. Training ran in two stages, 20 epochs and then 27 more. The split is confirmed for the second; the first very likely used the same one, but its record was not kept.

- **Pages:** [Manga109-s](http://www.manga109.org/), University of Tokyo. No manga pages are included here, and its terms do not allow passing them on.
- **Bubble masks:** [MangaSegmentation](https://huggingface.co/datasets/MS92/MangaSegmentation) by Minshan Xie and co-authors. The segmentation annotations are Copyrighted by Minshan Xie.

## Licence

[AGPL-3.0](https://www.gnu.org/licenses/agpl-3.0.html), because the model was trained with [Ultralytics YOLO](https://github.com/ultralytics/ultralytics).

**Before commercial use, check the terms of the bubble masks.** The MangaSegmentation page allows academic and commercial use with credit, but its annotation files name CC BY-NC 4.0, which is non-commercial. Ask its authors if this matters to you.

## Citation

```bibtex
@inproceedings{xie2025advancing,
  title={Advancing Manga Analysis: Comprehensive Segmentation Annotations for the Manga109 Dataset},
  author={Minshan Xie and Jian Lin and Hanyuan Liu and Chengze Li and Tien-Tsin Wong},
  booktitle={Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition},
  year={2025}
}

@article{multimedia_aizawa_2020,
  title={Building a Manga Dataset ``Manga109'' with Annotations for Multimedia Applications},
  author={Kiyoharu Aizawa and Azuma Fujimoto and Atsushi Otsubo and Toru Ogawa and Yusuke Matsui and Koki Tsubota and Hikaru Ikuta},
  journal={IEEE MultiMedia},
  volume={27},
  number={2},
  pages={8--18},
  doi={10.1109/mmul.2020.2987895},
  year={2020}
}
```
