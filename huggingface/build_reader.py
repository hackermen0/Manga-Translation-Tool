"""Convert MangaOCR's model to ONNX, so the app can read Japanese without PyTorch.

    pip install torch transformers onnx
    python huggingface/build_reader.py OUTPUT_FOLDER

Writes the part that looks at the picture, the part that writes the text and the
vocabulary, and puts the model page beside them. The weights are stored as
16-bit numbers, which halves the size.
"""

import shutil
import sys
from pathlib import Path

import numpy as np
import onnx
import torch
from huggingface_hub import hf_hub_download
from onnx import TensorProto, helper, numpy_helper
from torch import nn
from transformers import VisionEncoderDecoderModel

SOURCE = "kha-white/manga-ocr-base"
PAGE = Path(__file__).with_name("manga-ocr-onnx")
REVISION = "aa6573bd10b0d446cbf622e29c3e084914df9741"
HEADS, HEAD_SIZE = 12, 64
OPSET = 17


def split_heads(x):
    return x.view(x.shape[0], -1, HEADS, HEAD_SIZE).transpose(1, 2)


def attend(query, key, value):
    weights = (query @ key.transpose(-1, -2) / HEAD_SIZE**0.5).softmax(-1)
    mixed = (weights @ value).transpose(1, 2)
    return mixed.reshape(mixed.shape[0], -1, HEADS * HEAD_SIZE)


class Looker(nn.Module):
    """The picture, as the keys and values that each layer of the writer looks at."""

    def __init__(self, model):
        super().__init__()
        self.encoder, self.layers = model.encoder, model.decoder.bert.encoder.layer

    def forward(self, pixels):
        seen = self.encoder(pixel_values=pixels).last_hidden_state
        parts = [layer.crossattention.self for layer in self.layers]
        return tuple(split_heads(f(seen)) for part in parts for f in (part.key, part.value))


class Writer(nn.Module):
    """One more letter for each text, remembering what was worked out for the earlier ones."""

    def __init__(self, model):
        super().__init__()
        self.decoder = model.decoder

    def forward(self, letters, position, *tensors):
        layers = self.decoder.bert.encoder.layer
        picture, past = tensors[: 2 * len(layers)], tensors[2 * len(layers) :]
        embed = self.decoder.bert.embeddings
        x = embed.LayerNorm(
            embed.word_embeddings(letters)
            + embed.position_embeddings(position)
            + embed.token_type_embeddings(torch.zeros_like(letters))
        )
        memory = []
        for i, layer in enumerate(layers):
            own = layer.attention.self
            key = torch.cat([past[2 * i], split_heads(own.key(x))], 2)
            value = torch.cat([past[2 * i + 1], split_heads(own.value(x))], 2)
            memory += [key, value]
            x = layer.attention.output(attend(split_heads(own.query(x)), key, value), x)
            query = split_heads(layer.crossattention.self.query(x))
            x = layer.crossattention.output(attend(query, *picture[2 * i : 2 * i + 2]), x)
            x = layer.output(layer.intermediate(x), x)
        return self.decoder.cls(x)[:, -1], *memory


def check(model, looker, writer, pixels) -> tuple:
    """Compare with the original, one letter at a time. Returns example inputs."""
    texts = torch.randint(5, 6000, (3, 7))
    seen = model.encoder(pixel_values=pixels).last_hidden_state.expand(3, -1, -1)
    expected = model.decoder(input_ids=texts, encoder_hidden_states=seen).logits
    picture, memory = looker(pixels), [torch.zeros(3, HEADS, 0, HEAD_SIZE)] * 4
    for i in range(texts.shape[1]):
        logits, *memory = writer(texts[:, i : i + 1], torch.tensor([[i]]), *picture, *memory)
        if (logits - expected[:, i]).abs().max() > 1e-3:
            raise SystemExit("The converted writer differs from the original model.")
    return texts[:, :1], torch.tensor([[7]]), *picture, *memory


def halve(path: Path) -> None:
    """Store the weights as 16-bit numbers, turned back into 32-bit ones on loading."""
    model = onnx.load(path)
    graph, casts = model.graph, []
    for tensor in list(graph.initializer):
        values = numpy_helper.to_array(tensor)
        if tensor.data_type != TensorProto.FLOAT or values.size < 256:
            continue
        small = values.astype(np.float16)
        if not np.isfinite(small).all():
            raise SystemExit(f"{tensor.name} does not fit into 16 bits.")
        name = f"{tensor.name}_half"
        graph.initializer.remove(tensor)
        graph.initializer.append(numpy_helper.from_array(small, name))
        casts.append(helper.make_node("Cast", [name], [tensor.name], to=TensorProto.FLOAT))
    for i, cast in enumerate(casts):
        graph.node.insert(i, cast)
    onnx.save(model, path)


@torch.no_grad()
def main() -> None:
    output = Path(sys.argv[1])
    shutil.copytree(PAGE, output, dirs_exist_ok=True)
    model = VisionEncoderDecoderModel.from_pretrained(
        SOURCE, revision=REVISION, attn_implementation="eager"
    ).eval()
    looker, writer = Looker(model).eval(), Writer(model).eval()
    pixels = torch.randn(1, 3, 224, 224)
    example = check(model, looker, writer, pixels)

    kinds = [f"{kind}{i}" for i in range(2) for kind in ("key", "value")]
    picture, past, memory = ([f"{p}_{k}" for k in kinds] for p in ("picture", "past", "new"))
    encoder, decoder = output / "manga_ocr_encoder.onnx", output / "manga_ocr_decoder.onnx"
    torch.onnx.export(
        looker, (pixels,), encoder, input_names=["pixels"], output_names=picture,
        opset_version=OPSET, dynamo=False,
    )
    torch.onnx.export(
        writer, example, decoder,
        input_names=["letters", "position", *picture, *past],
        output_names=["logits", *memory],
        dynamic_axes={
            "letters": {0: "texts"},
            "logits": {0: "texts"},
            **{name: {0: "texts", 2: "written"} for name in past},
            **{name: {0: "texts", 2: "now_written"} for name in memory},
        },
        opset_version=OPSET, dynamo=False,
    )
    halve(encoder)
    halve(decoder)
    vocabulary = hf_hub_download(SOURCE, "vocab.txt", revision=REVISION)
    shutil.copyfile(vocabulary, output / "manga_ocr_vocab.txt")
    for file in sorted(output.glob("manga_ocr_*")):
        print(f"{file.name}: {file.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
