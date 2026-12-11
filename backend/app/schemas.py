import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Source(Schema):
    title: str
    url: str
    excerpt: str
    observed_at: str
    published: str | None


class Research(Schema):
    sources: list[Source] = Field(min_length=1, max_length=20)
    patterns: list[str]
    saturation: str
    engagement_evidence: str
    public_signals: list[dict] = Field(default_factory=list, max_length=12)


class Creative(Schema):
    topic: str = Field(min_length=4)
    approaches: list[str] = Field(min_length=3, max_length=5)
    hooks: list[str] = Field(min_length=3, max_length=5)
    hook: str
    rationale: str
    storyboard: list[str] = Field(min_length=2, max_length=8)
    hypothesis: str
    visual_style: str
    layout: Literal["editorial", "minimal", "kinetic"]

    @model_validator(mode="after")
    def selected(self):
        if self.hook not in self.hooks or len(set(self.hooks)) < 3:
            raise ValueError("Select one of three distinct hooks")
        return self


class Scene(Schema):
    narration: str = Field(min_length=3, max_length=240)
    visual: str = Field(min_length=8, max_length=1500)
    transition: Literal["cut", "fade"]


class Claim(Schema):
    statement: str
    source_url: str
    quote: str = Field(min_length=12)


class Screenplay(Schema):
    scenes: list[Scene] = Field(min_length=2, max_length=8)
    claims: list[Claim]
    cta: str


class Review(Schema):
    status: Literal["PASS", "WARNING", "FAIL"]
    evidence: str = Field(min_length=12)
    timestamp_s: float = Field(ge=0)
    severity: Literal["info", "minor", "major", "critical"]
    correction: str


class Metadata(Schema):
    caption: str = Field(min_length=5, max_length=1800)
    hashtags: list[str] = Field(min_length=1, max_length=5)
    keywords: list[str] = Field(min_length=1, max_length=12)
    opening_text: str
    cta: str
    pinned_comment: str | None

    @model_validator(mode="after")
    def tags(self):
        if any(not re.fullmatch(r"#\w{1,40}", tag) for tag in self.hashtags) or len(
            set(map(str.lower, self.hashtags))
        ) != len(self.hashtags):
            raise ValueError("Invalid or duplicate hashtag")
        if "#" in self.caption or "@" in self.caption:
            raise ValueError("Keep tags separate and omit mentions")
        return self


class StyleReading(Schema):
    hook_duration_s: float | None
    typography: str
    subtitle_style: str
    subtitle_position: str
    colour_grade: str
    camera_motion: str
    audio: str
    story_structure: str
    editing_pace: str
    ending: str


class TimelineItem(Schema):
    scene: int = Field(ge=0)
    frames: int = Field(gt=0)
    narration: str
    transition: Literal["fade", "cut"]
    visual: dict
    voice: dict


class Timeline(Schema):
    width: int
    height: int
    fps: int
    layout: Literal["editorial", "minimal", "kinetic"]
    target_seconds: int
    scenes: list[TimelineItem] = Field(min_length=2)
    music: dict
    effects: dict | None = None


class ExperimentPlan(Schema):
    variable: Literal["hook", "subtitle style", "introduction", "duration", "story structure"]
    control: str = Field(min_length=2, max_length=160)
    variant: str = Field(min_length=2, max_length=160)
    metric: Literal["saved", "shares", "likes"]
