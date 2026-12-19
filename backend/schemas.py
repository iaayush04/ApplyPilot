from pydantic import BaseModel, Field, ConfigDict
from typing import Literal


class JobPreferenceSchema(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    preferred_roles: list[str] = Field(min_length=1)

    preferred_locations: list[str] = Field(min_length=1)

    job_types: list[
        Literal["Internship", "Full-time", "Part-time"]
    ] = Field(min_length=1)

    work_modes: list[
        Literal["Remote", "Hybrid", "On-site"]
    ] = Field(min_length=1)

    max_experience: int = Field(ge=0)

    graduation_year: int = Field(ge=2000, le=2100)

    minimum_salary: int = Field(ge=0)

    minimum_stipend: int = Field(ge=0)

    minimum_match_score: int = Field(ge=0, le=100)

    daily_application_limit: int = Field(ge=1)

    excluded_companies: list[str] = Field(
        default_factory=list
    )

    auto_apply: bool = False

    resume_tailoring: bool = True