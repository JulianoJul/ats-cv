"""Merge master CV facts with a profile selection into a ResolvedCV."""

from __future__ import annotations

from ats_cv.models import (
    MasterCV,
    ProfileConfig,
    ResolvedCV,
    ResolvedEducation,
    ResolvedExperience,
    ResolvedPersonal,
    ResolvedProject,
    ResolvedSkillGroup,
    WebLink,
    normalize_link,
)


def _to_weblink(raw: str | None) -> WebLink | None:
    normalized = normalize_link(raw)
    if normalized is None:
        return None
    display, url = normalized
    return WebLink(display=display, url=url)


def resolve_cv(master: MasterCV, profile: ProfileConfig) -> ResolvedCV:
    """Resolve a profile overlay against canonical master CV facts."""
    lang = profile.lang

    if profile.summary_key not in master.summaries:
        raise ValueError(
            f"Profile '{profile.id}' references unknown summary_key '{profile.summary_key}'"
        )

    name = (
        master.personal.name_full if profile.name_variant == "full" else master.personal.name_short
    )
    personal = ResolvedPersonal(
        name=name,
        title=profile.title,
        location=master.personal.location.for_lang(lang),
        phone=master.personal.phone,
        email=master.personal.email,
        linkedin=_to_weblink(master.personal.linkedin),
        github=_to_weblink(master.personal.github),
        portfolio=_to_weblink(master.personal.portfolio),
    )

    skills: list[ResolvedSkillGroup] = []
    for group_id in profile.skill_groups:
        if group_id not in master.skill_groups:
            raise ValueError(f"Profile '{profile.id}' references unknown skill_group '{group_id}'")
        group = master.skill_groups[group_id]
        skills.append(
            ResolvedSkillGroup(
                label=group.label.for_lang(lang),
                items=group.items.for_lang(lang),
            )
        )

    exp_by_id = {item.id: item for item in master.experience}
    experience: list[ResolvedExperience] = []
    for sel in profile.experience:
        if sel.id not in exp_by_id:
            raise ValueError(f"Profile '{profile.id}' references unknown experience '{sel.id}'")
        exp = exp_by_id[sel.id]
        if sel.bullet_set not in exp.bullet_sets:
            raise ValueError(
                f"Profile '{profile.id}' references unknown bullet_set '{sel.bullet_set}' "
                f"for experience '{sel.id}'"
            )
        bullets = list(exp.bullet_sets[sel.bullet_set])
        if sel.max_bullets is not None:
            bullets = bullets[: sel.max_bullets]
        experience.append(
            ResolvedExperience(
                company=exp.company,
                role=exp.role.for_lang(lang),
                location=exp.location.for_lang(lang),
                start=exp.start.for_lang(lang),
                end=exp.end.for_lang(lang),
                bullets=bullets,
            )
        )

    proj_by_id = {item.id: item for item in master.projects}
    projects: list[ResolvedProject] = []
    for proj_id in profile.project_ids:
        if proj_id not in proj_by_id:
            raise ValueError(f"Profile '{profile.id}' references unknown project '{proj_id}'")
        proj = proj_by_id[proj_id]
        projects.append(
            ResolvedProject(
                name=proj.name.for_lang(lang),
                technologies=proj.technologies.for_lang(lang),
                bullets=proj.bullets.for_lang(lang),
            )
        )

    edu_by_id = {item.id: item for item in master.education}
    education: list[ResolvedEducation] = []
    for edu_id in profile.education_ids:
        if edu_id not in edu_by_id:
            raise ValueError(f"Profile '{profile.id}' references unknown education '{edu_id}'")
        edu = edu_by_id[edu_id]
        education.append(
            ResolvedEducation(
                degree=edu.degree.for_lang(lang),
                institution=edu.institution.for_lang(lang),
                period=edu.period.for_lang(lang),
                details=edu.details.for_lang(lang),
            )
        )

    competencies = master.competencies.for_lang(lang) if profile.include_competencies else None

    return ResolvedCV(
        profile_id=profile.id,
        lang=lang,
        output_name=profile.output_name,
        personal=personal,
        summary=master.summaries[profile.summary_key].strip(),
        skills=skills,
        experience=experience,
        projects=projects,
        education=education,
        languages=master.languages.for_lang(lang),
        availability=master.availability.for_lang(lang),
        competencies=competencies,
        section_headings=profile.section_headings,
        additional_labels=profile.additional_labels,
    )
