from sqlalchemy import Column, Integer, String, JSON, Text, Boolean
from backend.database import Base


class Candidate(Base):

    __tablename__ = "candidates"

    id = Column(Integer, primary_key=True)

    name = Column(String)
    email = Column(String)
    phone = Column(String)

    education = Column(JSON)
    graduation_year = Column(String)

    technical_skills = Column(JSON)
    soft_skills = Column(JSON)

    experience = Column(JSON)
    projects = Column(JSON)
    certifications = Column(JSON)

    recommended_job_roles = Column(JSON)
    profile_summary = Column(Text)


class JobPreference(Base):

    __tablename__ = "job_preferences"

    id = Column(Integer, primary_key=True)

    preferred_roles = Column(JSON)

    preferred_locations = Column(JSON)

    job_types = Column(JSON)

    work_modes = Column(JSON)

    max_experience = Column(Integer)

    graduation_year = Column(Integer)

    minimum_salary = Column(Integer)

    minimum_stipend = Column(Integer)

    minimum_match_score = Column(Integer)

    daily_application_limit = Column(Integer)

    excluded_companies = Column(JSON)

    auto_apply = Column(Boolean, default=False)

    resume_tailoring = Column(Boolean, default=True)