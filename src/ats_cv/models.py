"""Pydantic v2 schemas for master CV data, profile overlays, and resolved CVs."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

LanguageCode = Literal["en", "es"]


def normalize_link(raw: str | None) -> tuple[str, str] | None:
    """Return (visible_display, https_url) for a configured web link."""
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    if cleaned.startswith(("https://", "http://")):
        url = cleaned
        display = cleaned.split("://", 1)[1].rstrip("/")
    else:
        display = cleaned.rstrip("/")
        url = f"https://{display}"
    return display, url


class LocalizedText(BaseModel):
    en: str = Field(min_length=1)
    es: str = Field(min_length=1)

    def for_lang(self, lang: LanguageCode) -> str:
        return self.en if lang == "en" else self.es


class LocalizedList(BaseModel):
    en: list[str] = Field(min_length=1)
    es: list[str] = Field(min_length=1)

    def for_lang(self, lang: LanguageCode) -> list[str]:
        return list(self.en if lang == "en" else self.es)


class PersonalMaster(BaseModel):
    name_short: str = Field(min_length=1)
    name_full: str = Field(min_length=1)
    location: LocalizedText
    phone: str = Field(min_length=1)
    email: EmailStr
    linkedin: str = ""
    github: str = ""
    portfolio: str = ""


class SkillGroupMaster(BaseModel):
    label: LocalizedText
    items: LocalizedList


class ExperienceMaster(BaseModel):
    id: str = Field(min_length=1)
    company: str = Field(min_length=1)
    location: LocalizedText
    role: LocalizedText
    start: LocalizedText
    end: LocalizedText
    bullet_sets: dict[str, list[str]] = Field(min_length=1)


class ProjectMaster(BaseModel):
    id: str = Field(min_length=1)
    name: LocalizedText
    technologies: LocalizedList
    bullets: LocalizedList


class EducationMaster(BaseModel):
    id: str = Field(min_length=1)
    degree: LocalizedText
    institution: LocalizedText
    period: LocalizedText
    details: LocalizedText


class MasterCV(BaseModel):
    personal: PersonalMaster
    summaries: dict[str, str] = Field(min_length=1)
    skill_groups: dict[str, SkillGroupMaster] = Field(min_length=1)
    experience: list[ExperienceMaster] = Field(min_length=1)
    projects: list[ProjectMaster] = Field(default_factory=list)
    education: list[EducationMaster] = Field(min_length=1)
    languages: LocalizedList
    availability: LocalizedText
    competencies: LocalizedText


class ExperienceSelection(BaseModel):
    id: str = Field(min_length=1)
    bullet_set: str = Field(min_length=1)
    max_bullets: int | None = Field(default=None, ge=1)


class SectionHeadings(BaseModel):
    summary: str = Field(min_length=1)
    skills: str = Field(min_length=1)
    experience: str = Field(min_length=1)
    projects: str = Field(min_length=1)
    education: str = Field(min_length=1)
    additional: str = Field(min_length=1)

    def ordered_list(self, has_projects: bool = True) -> list[str]:
        headings = [self.summary, self.skills, self.experience]
        if has_projects:
            headings.append(self.projects)
        headings.extend([self.education, self.additional])
        return headings


class AdditionalLabels(BaseModel):
    languages: str = Field(min_length=1)
    availability: str = Field(min_length=1)
    competencies: str = Field(min_length=1)


class ProfileConfig(BaseModel):
    id: str = Field(min_length=1)
    lang: LanguageCode
    output_name: str = Field(min_length=1)
    name_variant: Literal["short", "full"] = "short"
    title: str = Field(min_length=1)
    summary_key: str = Field(min_length=1)
    skill_groups: list[str] = Field(min_length=1)
    experience: list[ExperienceSelection] = Field(min_length=1)
    project_ids: list[str] = Field(default_factory=list)
    education_ids: list[str] = Field(min_length=1)
    include_competencies: bool = False
    section_headings: SectionHeadings
    additional_labels: AdditionalLabels

    @field_validator("output_name")
    @classmethod
    def _validate_output_name(cls, value: str) -> str:
        if "/" in value or "\\" in value or value.endswith((".pdf", ".docx")):
            raise ValueError("output_name must be a bare filename stem without path or extension")
        return value


class WebLink(BaseModel):
    display: str = Field(min_length=1)
    url: str = Field(min_length=1)


class ResolvedPersonal(BaseModel):
    name: str = Field(min_length=1)
    title: str = Field(min_length=1)
    location: str = Field(min_length=1)
    phone: str = Field(min_length=1)
    email: EmailStr
    linkedin: WebLink | None = None
    github: WebLink | None = None
    portfolio: WebLink | None = None

    @property
    def links(self) -> list[WebLink]:
        return [link for link in (self.linkedin, self.github, self.portfolio) if link is not None]


class ResolvedSkillGroup(BaseModel):
    label: str = Field(min_length=1)
    items: list[str] = Field(min_length=1)


class ResolvedExperience(BaseModel):
    company: str = Field(min_length=1)
    role: str = Field(min_length=1)
    location: str = Field(min_length=1)
    start: str = Field(min_length=1)
    end: str = Field(min_length=1)
    bullets: list[str] = Field(min_length=1)


class ResolvedProject(BaseModel):
    name: str = Field(min_length=1)
    technologies: list[str] = Field(default_factory=list)
    bullets: list[str] = Field(min_length=1)


class ResolvedEducation(BaseModel):
    degree: str = Field(min_length=1)
    institution: str = Field(min_length=1)
    period: str = Field(min_length=1)
    details: str = Field(min_length=1)


class ResolvedCV(BaseModel):
    profile_id: str = Field(min_length=1)
    lang: LanguageCode
    output_name: str = Field(min_length=1)
    personal: ResolvedPersonal
    summary: str = Field(min_length=1)
    skills: list[ResolvedSkillGroup] = Field(min_length=1)
    experience: list[ResolvedExperience] = Field(min_length=1)
    projects: list[ResolvedProject] = Field(default_factory=list)
    education: list[ResolvedEducation] = Field(min_length=1)
    languages: list[str] = Field(min_length=1)
    availability: str = Field(min_length=1)
    competencies: str | None = None
    section_headings: SectionHeadings
    additional_labels: AdditionalLabels
