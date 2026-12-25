---
license: agpl-3.0
library_name: onnx
pipeline_tag: image-segmentation
tags:
  - manga
  - comics
  - text-segmentation
  - text-removal
  - sound-effects
  - onomatopoeia
  - onnx
language:
  - ja
datasets:
  - hal-utokyo/Manga109-s
  - mayocream/manga-layout
---

# Manga letter segmentation

Marks the exact pixels of the lettering inside a region of a manga page, such as a speech bubble or the area around a sound effect. With that, letters can be erased without erasing the artwork around them. It is the letter model of [**Bubblewright**](https://github.com/hackermen0/Bubblewright), a free, open source app for translating, cleaning and typesetting manga.

![A comic panel next to the same panel with the letters found by the model marked in orange](example.jpg)

<sub>Artwork: [*Pepper&Carrot*](https://www.peppercarrot.com), episode 34, by David Revoy. Japanese translation by guruguru. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Cropped and marked: the regions given to the model in blue, the letters it found in orange. This episode was not trained on, but was among the pages used to choose the best training round.</sub>

`manga-letter-segmentation.onnx` is 20 MB and runs with ONNX Runtime, without a graphics card. A region takes about 0.15 seconds on a laptop processor.

| | Name | Shape | Content |
|---|---|---|---|
| Input | `planes` | 1 × 4 × height × width | Blue, green, red and the region, each from 0 to 1. Height and width divisible by 32 |
| Output | `logits` | 1 × 1 × height × width | Above 0 on letters |

## Use it

```bash
pip install onnxruntime opencv-python numpy huggingface_hub
```

```python
import cv2
import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download

session = ort.InferenceSession(hf_hub_download(
    "bubblewright/manga-letter-segmentation", "manga-letter-segmentation.onnx"))

def find_letters(page, region):
    """True on the letters. `region` is a mask as large as the page, 255 inside."""
    # Trained on pages 1170 px high, in crops of 512 px.
    scale = 1170 / page.shape[0]
    smooth = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
    small = cv2.resize(page, None, fx=scale, fy=scale, interpolation=smooth)
    inside = cv2.resize(region, small.shape[1::-1], interpolation=cv2.INTER_NEAREST)
    x, y, w, h = cv2.boundingRect(inside)
    width, height = (max(512, (side + 95) // 32 * 32) for side in (w, h))
    left, top = max(0, x + (w - width) // 2), max(0, y + (h - height) // 2)
    crop = np.s_[top : top + height, left : left + width]

    planes = np.dstack([small, inside])[crop]
    right, below = width - planes.shape[1], height - planes.shape[0]
    planes = cv2.copyMakeBorder(planes, 0, below, 0, right, cv2.BORDER_CONSTANT, value=(255, 255, 255, 0))
    planes = planes.transpose(2, 0, 1)[None].astype(np.float32) / 255
    logits = session.run(None, {"planes": planes})[0][0, 0]

    found = np.full(inside.shape, -10, np.float32)
    found[crop] = logits[: height - below, : width - right]
    return cv2.resize(found, page.shape[1::-1]) > 0

page = cv2.imread("page.jpg")
region = np.zeros(page.shape[:2], np.uint8)
cv2.rectangle(region, (100, 100), (400, 500), 255, cv2.FILLED)  # or fillPoly with an outline

letters = find_letters(page, region)
page[letters] = (0, 0, 255)
cv2.imwrite("letters.png", page)
```

To get the regions, use a detector such as our [speech bubble model](https://huggingface.co/bubblewright/manga-speech-bubble-segmentation), or let the user draw them.

**Before erasing**, grow the mask by about 3 px for the soft edges of the letters. A white outline around letters is not part of the mask.

## Results

Measured on 1,127 pieces of lettering whose masks were painted or checked by a person. They come from books that were used neither for training nor for choosing the best training round.

| | Overlap (IoU) | Letter pixels missed | Marked pixels that are no letter |
|---|:---:|:---:|:---:|
| **Text** | 0.918 | 1.4% | 7.0% |
| **Sound effects** | 0.806 | 8.4% | 13.0% |
| *Text, by hand-written rules* | 0.748 | 11.2% | 17.4% |
| *Sound effects, by hand-written rules* | 0.587 | 20.7% | 30.7% |

The rules are the ones Bubblewright used before. Masks were grown by 3 px, as for erasing, and pixels within 4 px of a letter do not count as wrong. Scores measured without that margin are lower, so do not compare them with these.

## Limits

- It needs a region. It is not meant for finding the text on a whole page.
- It may also mark letters just outside the region, such as those of the next bubble. Bubblewright leaves out shapes that lie mostly outside.
- Large, brushed or very decorated sound effects are sometimes marked only in part, and so are white letters set closely on black.
- It learned mostly from black-and-white Japanese manga. Colour comics and other scripts were a small part of its training, and have no scores of their own. Webtoons were not tested.

## Training

A small U-Net on a MobileNetV3-Large encoder that started from [torchvision's ImageNet weights](https://pytorch.org/vision/stable/models/mobilenetv3.html). It was trained for 30 rounds on 512 px crops; the code is in [Bubblewright's repository](https://github.com/hackermen0/Bubblewright/tree/main/Backend/letter_segmentation).

**This model was trained using Manga109-s.** No manga pages are included here, and the terms of Manga109-s do not allow passing them on.

- **Manga pages:** [Manga109-s](http://www.manga109.org/), University of Tokyo, release of 21 May 2026.
- **Masks:** [Manga Layout](https://huggingface.co/datasets/mayocream/manga-layout) by mayocream. For manga it builds on [MangaSegmentation](https://huggingface.co/datasets/MS92/MangaSegmentation) by Minshan Xie and co-authors, [COO](https://github.com/ku21fan/COO-Comic-Onomatopoeia) by Jeonghun Baek, Yusuke Matsui and Kiyoharu Aizawa (CC BY 4.0), and the [hand-painted masks](https://doi.org/10.5281/zenodo.4511796) of Julián Del Gobbo and Rosana Matuk Herrera (CC BY 4.0). Many of the masks used for training were drawn by another model. The Danbooru part of Manga Layout was not used.
- **Other comics:** [*Pepper&Carrot*](https://www.peppercarrot.com) and artworks by David Revoy (CC BY 4.0), and public domain comics from the 1940s.
- **Made-up sound effects:** drawn with 15 fonts from Google Fonts under the SIL Open Font License.

## Licence

[AGPL-3.0](https://www.gnu.org/licenses/agpl-3.0.html), like Bubblewright.

**Before commercial use, check the terms of the masks.** Part of them derives from MangaSegmentation. Its page allows academic and commercial use with credit, but its annotation files name CC BY-NC 4.0, which is non-commercial. Ask its authors if this matters to you.

## Citation

```bibtex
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

@inproceedings{xie2025advancing,
  title={Advancing Manga Analysis: Comprehensive Segmentation Annotations for the Manga109 Dataset},
  author={Minshan Xie and Jian Lin and Hanyuan Liu and Chengze Li and Tien-Tsin Wong},
  booktitle={Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition},
  year={2025}
}
```
