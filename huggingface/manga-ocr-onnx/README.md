---
license: apache-2.0
language: ja
library_name: onnx
pipeline_tag: image-to-text
base_model: kha-white/manga-ocr-base
base_model_relation: quantized
datasets:
- manga109s
tags:
- manga
- ocr
- onnx
---

# MangaOCR for ONNX Runtime

[**MangaOCR**](https://huggingface.co/kha-white/manga-ocr-base) by [kha-white](https://github.com/kha-white/manga-ocr) reads Japanese text in manga: vertical or horizontal, with furigana, and in many fonts. This is the same model converted to ONNX, so it runs without PyTorch. All credit for the model goes to its author.

It was converted for [**Bubblewright**](https://github.com/hackermen0/Bubblewright), a free, open source app for translating, cleaning and typesetting manga.

| File | Use |
|---|---|
| `manga_ocr_encoder.onnx` | Looks at the picture: `pixels`, 1 × 3 × 224 × 224, from -1 to 1 |
| `manga_ocr_decoder.onnx` | Writes the text one letter at a time, for one or more texts at once |
| `manga_ocr_vocab.txt` | The letters, one on each line |

## Use it

```bash
pip install onnxruntime numpy pillow huggingface_hub
```

```python
import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from PIL import Image

def get(name):
    return hf_hub_download("bubblewright/manga-ocr-onnx", name)

encoder = ort.InferenceSession(get("manga_ocr_encoder.onnx"))
decoder = ort.InferenceSession(get("manga_ocr_decoder.onnx"))
letters = open(get("manga_ocr_vocab.txt"), encoding="utf-8").read().split("\n")

def read(image, beams=4, longest=300):
    grey = image.convert("L").resize((224, 224), Image.Resampling.BILINEAR)
    pixels = np.stack([np.asarray(grey, np.float32) / 127.5 - 1] * 3)[None]
    names = [output.name for output in encoder.get_outputs()]
    picture = dict(zip(names, encoder.run(None, {"pixels": pixels})))

    # Follow the four likeliest texts until four are finished. 2 starts a text, 3 ends it.
    past = ["past_key0", "past_value0", "past_key1", "past_value1"]
    memory = [np.zeros((beams, 12, 0, 64), np.float32)] * 4
    texts, scores, finished = [[2]] * beams, np.array([0.0] + [-1e9] * (beams - 1)), []
    for length in range(1, longest):
        logits, *memory = decoder.run(None, {
            "letters": np.array([[text[-1]] for text in texts], np.int64),
            "position": np.array([[length - 1]], np.int64),
            **picture, **dict(zip(past, memory)),
        })
        logits = logits - logits.max(1, keepdims=True)
        chances = logits - np.log(np.exp(logits).sum(1, keepdims=True))
        for row, text in zip(chances, texts):  # never the same three letters twice
            row[[text[i + 2] for i in range(length - 2) if text[i:i + 2] == text[-2:]]] = -np.inf

        totals = (chances + scores[:, None]).ravel()
        going = []
        for rank, choice in enumerate(np.argsort(-totals)[:2 * beams]):
            beam, letter = divmod(int(choice), chances.shape[1])
            if letter != 3 and length < longest - 1:
                going.append((beam, letter, totals[choice]))
            elif rank < beams:
                finished.append((totals[choice] / length**2, texts[beam]))
        finished = sorted(finished, key=lambda one: -one[0])[:beams]
        if len(finished) == beams or not going:
            break
        going = going[:beams]
        texts = [texts[beam] + [letter] for beam, letter, _ in going]
        scores = np.array([score for *_, score in going])
        memory = [part[[beam for beam, *_ in going]] for part in memory]
    return "".join(letters[i] for i in finished[0][1] if i > 4)  # the first five are marks

print(read(Image.open("bubble.png")))  # a picture of one speech bubble
```

This follows the original's way of choosing the text. Always taking the likeliest next letter is shorter, but gave clearly worse results in our tests. The original also cleans up the text afterwards: it writes "…" as "..." and makes letters and digits full-width.

## Changes from the original

- Converted from PyTorch to ONNX and split into two parts. The decoder remembers the letters it has already seen, so it does not work them out again.
- The weights are stored as 16-bit numbers, which halves the download to 230 MB. They are turned back into 32-bit numbers on loading.

Bubblewright uses it the same way, and gave exactly the same text as the original on all 397 pieces of text we compared, from 47 manga pages.

## Limits

- It reads one piece of text at a time and does not find the text on a page. Cut out each speech bubble first, for example with our [speech bubble model](https://huggingface.co/bubblewright/manga-speech-bubble-segmentation).
- It only reads Japanese.
- It always gives an answer, even for a picture without text.

## Licence and credits

[Apache-2.0](LICENSE), the licence of MangaOCR. The original was trained by its author on [Manga109-s](http://www.manga109.org/) and artificial examples. No manga pages are included here.

Its text part started from [bert-base-japanese-char-v2](https://huggingface.co/tohoku-nlp/bert-base-japanese-char-v2) by Tohoku NLP, which is shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), and its picture part from [DeiT](https://huggingface.co/facebook/deit-base-patch16-224) (Apache-2.0).
