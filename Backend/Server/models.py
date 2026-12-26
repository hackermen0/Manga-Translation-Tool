from __future__ import annotations
from typing import Annotated, List, Literal
# pyrefly: ignore [missing-import]
from pydantic import BaseModel, Field, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class PointModel(BaseModel):
    x: float
    y: float


class SfxSpinePointModel(PointModel):
    size: float


class SfxStyleModel(BaseModel):
    """How a sound effect is drawn; see SfxStyle in the editor's EditorTypes.ts."""

    fill: str = "solid"
    tone: float = 0
    dotPitch: float = 0
    outline: float = 0
    edge: float = 2
    stroke: float = 6
    roughness: float = 0
    tilt: float = 0
    vertical: bool = True
    spine: List[SfxSpinePointModel] = []
    arrange: str | None = "auto"
    scale: float | None = 1
    spacing: float | None = 0
    turn: float | None = 0
    curve: float | None = 0


class TypesetStyleModel(BaseModel):
    fontSize: float = 16
    fontFamily: str = "Bangers"
    fontWeight: str | int = "normal"
    fontColor: str = "#000000"
    offsetX: float = 0
    offsetY: float = 0
    lineHeight: float = 1.2
    textAlign: str = "center"
    letterSpacing: float = 0.5
    autoFit: bool = True
    fontStyle: str | None = "normal"
    writingMode: str | None = "horizontal"
    outline: bool | None = False
    outlineColor: str | None = "#ffffff"
    outlineWidth: float | None = 2.0
    spread: bool | None = None
    sfx: SfxStyleModel | None = None


class BubbleUpdateModel(BaseModel):
    id: int
    points: List[PointModel]
    ja_text: str = ""
    en_text: str = ""
    typeset: TypesetStyleModel | None = None
    is_sfx: bool = False


class BubblesPayload(BaseModel):
    bubbles: List[BubbleUpdateModel]


class GlossaryEntryModel(BaseModel):
    source: str = Field(min_length=1)
    target: str = Field(min_length=1)


# What the raw pages of a series are in. The app can only read Japanese so far.
Language = Literal["ja", "ko", "zh-Hans", "zh-Hant"]


class NewSeries(BaseModel):
    name: Name
    language: Language = "ja"


class SeriesUpdate(BaseModel):
    name: Name | None = None
    language: Language | None = None


class ChapterUpdate(BaseModel):
    name: Name | None = None
    series_id: str | None = None


class GlossaryPayload(BaseModel):
    glossary: List[GlossaryEntryModel]


class TranslationPreferencesPayload(BaseModel):
    model: str
    send_image: bool
    half_price: bool = True


class TranslateRequest(BaseModel):
    """By default only bubbles without a translation are sent to Gemini."""

    again: bool = False
    bubble_id: int | None = None


class ApiKeyPayload(BaseModel):
    api_key: str


class ReorderRequest(BaseModel):
    new_order: List[str]


class StrokeModel(BaseModel):
    points: List[PointModel]
    brushSize: float
    brushColor: str = "#ffffff"
    type: str = "eraser"
    hardness: float | None = None
    sourceMode: str | None = None
    sourceAnchor: PointModel | None = None
    deltaX: float | None = None
    deltaY: float | None = None


class StrokesPayload(BaseModel):
    strokes: List[StrokeModel]


class InpaintPayload(BaseModel):
    bubbles: List[BubbleUpdateModel]
    border_erosion: int = 2
