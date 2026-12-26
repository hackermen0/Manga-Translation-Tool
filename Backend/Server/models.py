from __future__ import annotations
from typing import Annotated, List, Literal
# pyrefly: ignore [missing-import]
from pydantic import BaseModel, Field, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Short = Annotated[str, StringConstraints(max_length=300)]
Long = Annotated[str, StringConstraints(max_length=5000)]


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
    # Outline of one that was just deleted, so that detection doesn't bring it back
    deleted: List[PointModel] | None = None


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
    summary: Long | None = None


Id = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9-]{1,40}$")]


class Character(BaseModel):
    id: Id
    ja: Short = ""
    en: Short = ""
    pronouns: Short = ""
    role: Short = ""
    voice: Short = ""
    looks: Short = ""
    notes: Long = ""
    face: Annotated[str, StringConstraints(pattern=r"^face_[0-9a-f]{8}\.jpg$")] | None = None
    # Where it is on the map of characters
    x: float = Field(0, allow_inf_nan=False)
    y: float = Field(0, allow_inf_nan=False)


class Relationship(BaseModel):
    id: Id
    a: Id
    b: Id
    label: Short = ""
    a_calls_b: Short = ""
    b_calls_a: Short = ""


class Term(BaseModel):
    """Also a running joke. Either side can still be empty while the user is typing."""

    source: Short = ""
    target: Short = ""
    note: Short = ""


class Knowledge(BaseModel):
    """What a series knows about its story. All of it is for the translator."""

    honorifics: bool = True
    notes: Long = ""
    characters: List[Character] = Field([], max_length=500)
    relationships: List[Relationship] = Field([], max_length=2000)
    terms: List[Term] = Field([], max_length=2000)
    jokes: List[Term] = Field([], max_length=500)
    # Suggestions the user did not want, and what they deleted, so that neither comes back
    declined: List[Annotated[str, StringConstraints(max_length=700)]] = Field([], max_length=5000)

    @model_validator(mode="after")
    def drop_loose_ends(self):
        ids = {c.id for c in self.characters}
        self.relationships = [r for r in self.relationships if {r.a, r.b} <= ids and r.a != r.b]
        return self


class SeriesFile(Knowledge):
    """A series as it is exported, to use on another computer."""

    bubblewright_series: Literal[1]
    faces: dict[str, str] = {}


class FaceRequest(BaseModel):
    """A square on a page, in its pixels."""

    workspace_id: str
    page_id: str
    x: float = Field(allow_inf_nan=False)
    y: float = Field(allow_inf_nan=False)
    size: float = Field(gt=0, allow_inf_nan=False)


class TextChange(BaseModel):
    workspace_id: str
    page_id: str
    bubble_id: int
    before: str
    after: str


class TextChanges(BaseModel):
    changes: List[TextChange]


class TranslationPreferencesPayload(BaseModel):
    model: str
    send_image: bool
    half_price: bool = True


class ReadRequest(BaseModel):
    """By default only bubbles without any text are read."""

    again: bool = False
    bubble_id: int | None = None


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
