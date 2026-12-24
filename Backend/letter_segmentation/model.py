"""A small U-Net on a MobileNetV3 encoder, light enough to run on a CPU."""

import torch
from torch import nn
from torch.nn import functional as F
from torchvision.models import MobileNet_V3_Large_Weights, mobilenet_v3_large

# Encoder layers whose outputs are 1/2, 1/4, 1/8, 1/16 and 1/32 of the input size.
TAPS = (1, 3, 6, 12, 16)
CHANNELS = (16, 24, 40, 112, 960)
DECODER = (160, 80, 48, 32)


def block(inputs: int, outputs: int) -> nn.Sequential:
    layers = []
    for channels in (inputs, outputs):
        layers += [
            nn.Conv2d(channels, outputs, 3, padding=1, bias=False),
            nn.BatchNorm2d(outputs),
            nn.ReLU(inplace=True),
        ]
    return nn.Sequential(*layers)


class LetterNet(nn.Module):
    """Takes BGR and region planes in 0..1; returns one logit per pixel.

    Height and width have to be multiples of 32.
    """

    def __init__(self, pretrained: bool = True):
        super().__init__()
        weights = MobileNet_V3_Large_Weights.IMAGENET1K_V2 if pretrained else None
        self.encoder = mobilenet_v3_large(weights=weights).features
        first = self.encoder[0][0]
        widened = nn.Conv2d(4, first.out_channels, 3, stride=2, padding=1, bias=False)
        with torch.no_grad():
            # The region starts out ignored, so the pretrained features still hold.
            widened.weight[:] = 0
            widened.weight[:, :3] = first.weight.flip(1)
        self.encoder[0][0] = widened

        self.rise = nn.ModuleList()
        below = CHANNELS[-1]
        for skip, outputs in zip(reversed(CHANNELS[:-1]), DECODER):
            self.rise.append(block(below + skip, outputs))
            below = outputs
        # Fine strokes need the full resolution, which the encoder has halved.
        self.stem = block(4, 16)
        self.head = nn.Sequential(block(below + 16, 24), nn.Conv2d(24, 1, 1))
        self.register_buffer("mean", torch.tensor([0.406, 0.456, 0.485, 0.5]).view(1, 4, 1, 1))
        self.register_buffer("std", torch.tensor([0.225, 0.224, 0.229, 0.5]).view(1, 4, 1, 1))

    def forward(self, planes: torch.Tensor) -> torch.Tensor:
        planes = (planes - self.mean) / self.std
        features, taps = planes, []
        for number, layer in enumerate(self.encoder):
            features = layer(features)
            if number in TAPS:
                taps.append(features)
        for rise, skip in zip(self.rise, reversed(taps[:-1])):
            features = rise(torch.cat([double(features), skip], 1))
        return self.head(torch.cat([double(features), self.stem(planes)], 1))


def double(features: torch.Tensor) -> torch.Tensor:
    return F.interpolate(features, scale_factor=2.0, mode="nearest")
