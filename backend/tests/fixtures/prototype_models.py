from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class SkillEntry(BaseModel):
    name: str
    category: Literal["technical", "non_technical", "domain"] = "technical"
    track: Literal["backend", "frontend", "ai_ml", "product_design", "devops_security", "leadership_ops"] = "backend"
    self_rating: float = Field(ge=1.0, le=5.0, default=3.0)
    verified_level: float = Field(ge=0.0, le=5.0, default=0.0)
    confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    years_experience: float = Field(ge=0.0, default=1.0)
    evidence_count: int = 0
    evidence_ids: list[str] = Field(default_factory=list)


class EmploymentPreferences(BaseModel):
    looking_for: list[Literal["full_time", "internship", "remote", "international", "research", "freelance", "startup"]] = Field(
        default_factory=lambda: ["full_time", "remote"]
    )
    min_salary_usd: int = 60000
    preferred_locations: list[str] = Field(default_factory=lambda: ["Remote"])
    open_to_relocation: bool = True
    work_authorization: list[str] = Field(default_factory=lambda: ["Global Remote"])
    open_to_whole_team_hiring: bool = True


class Integrations(BaseModel):
    github_username: str = ""
    linkedin_url: str = ""
    portfolio_url: str = ""
    github_stats: dict[str, Any] = Field(default_factory=dict)


class VisibilitySettings(BaseModel):
    profile_visibility: Literal["public", "recruiters_only", "team_only", "private"] = "public"
    show_salary_expectations: bool = False
    show_location: bool = True
    show_peer_reviews: bool = True
    show_disputed_items: bool = False


class UserCreate(BaseModel):
    name: str
    headline: str
    bio: str = ""
    location: str = "Remote"
    country: str = "Global"
    timezone_offset: float = 0.0
    availability_hours: int = Field(ge=1, le=80, default=20)
    active_window: str = "18:00-23:00"
    communication_style: Literal["async_structured", "sync_collaborative", "balanced"] = "balanced"
    working_style: Literal["deep_focus", "rapid_iteration", "research_driven", "user_centric"] = "rapid_iteration"
    leadership_preference: Literal["lead", "co_lead", "specialist", "facilitator"] = "specialist"
    collaboration_preference: Literal["pair_programming", "autonomous_modules", "cross_functional_sprints"] = "cross_functional_sprints"
    experience_years: float = 2.0
    career_ambitions: str = ""
    domain_interests: list[str] = Field(default_factory=list)
    skills: list[SkillEntry] = Field(default_factory=list)
    employment_prefs: EmploymentPreferences = Field(default_factory=EmploymentPreferences)
    integrations: Integrations = Field(default_factory=Integrations)
    past_achievements: list[str] = Field(default_factory=list)
    visibility_settings: VisibilitySettings = Field(default_factory=VisibilitySettings)


class UserUpdate(BaseModel):
    headline: str | None = None
    bio: str | None = None
    location: str | None = None
    timezone_offset: float | None = None
    availability_hours: int | None = None
    active_window: str | None = None
    communication_style: Literal["async_structured", "sync_collaborative", "balanced"] | None = None
    working_style: Literal["deep_focus", "rapid_iteration", "research_driven", "user_centric"] | None = None
    leadership_preference: Literal["lead", "co_lead", "specialist", "facilitator"] | None = None
    collaboration_preference: Literal["pair_programming", "autonomous_modules", "cross_functional_sprints"] | None = None
    career_ambitions: str | None = None
    domain_interests: list[str] | None = None
    skills: list[SkillEntry] | None = None
    employment_prefs: EmploymentPreferences | None = None
    integrations: Integrations | None = None
    past_achievements: list[str] | None = None
    visibility_settings: VisibilitySettings | None = None


class TeamFormationRequest(BaseModel):
    target_hackathon_id: str | None = None
    required_tracks: list[str] = Field(default_factory=lambda: ["backend", "frontend", "ai_ml", "product_design"])
    desired_skills: list[str] = Field(default_factory=list)
    domain_focus: str = ""
    team_size: int = Field(ge=2, le=6, default=4)
    num_recommendations: int = Field(ge=1, le=5, default=3)
    anchor_user_id: str | None = None
    candidate_pool_ids: list[str] | None = None
    weight_complementarity: float = Field(ge=0.0, le=1.0, default=0.40)
    weight_compatibility: float = Field(ge=0.0, le=1.0, default=0.25)
    weight_timezone_availability: float = Field(ge=0.0, le=1.0, default=0.20)
    weight_verified_proficiency: float = Field(ge=0.0, le=1.0, default=0.15)


class TeamCreate(BaseModel):
    name: str
    tagline: str
    hackathon_id: str | None = None
    project_title: str
    project_summary: str
    project_type: Literal["platform_hackathon", "external_hackathon", "industry_challenge", "research_innovation", "custom_idea"] = "platform_hackathon"
    member_roles: dict[str, str]  # user_id -> role_in_team
    formation_rationale: dict[str, Any] = Field(default_factory=dict)
    github_repo: str | None = None


class TaskCreate(BaseModel):
    title: str
    description: str = ""
    assignee_id: str | None = None
    category: Literal["engineering", "ai_ml", "design_ux", "product_research", "documentation", "qa_reproducibility", "pitch"] = "engineering"
    complexity: int = Field(ge=1, le=5, default=3)
    due_date: str | None = None
    evidence_url: str | None = None


class TaskUpdate(BaseModel):
    status: Literal["todo", "in_progress", "review", "done"] | None = None
    assignee_id: str | None = None
    evidence_url: str | None = None


class MilestoneCreate(BaseModel):
    title: str
    description: str = ""
    target_date: str
    status: Literal["planned", "in_progress", "completed"] = "in_progress"
    progress_pct: int = Field(ge=0, le=100, default=0)


class MessageCreate(BaseModel):
    sender_id: str
    channel: Literal["general", "architecture", "design", "submissions"] = "general"
    content: str


class DocUpsert(BaseModel):
    title: str
    content: str
    author_id: str


class SubmissionCreate(BaseModel):
    hackathon_id: str | None = None
    title: str
    summary: str
    repo_url: str
    demo_url: str | None = None
    has_readme: bool = True
    has_tests: bool = True
    has_dockerfile_or_setup: bool = True


class PeerEvaluationCreate(BaseModel):
    evaluator_id: str
    evaluatee_id: str
    technical_rating: float = Field(ge=1.0, le=5.0)
    collaboration_rating: float = Field(ge=1.0, le=5.0)
    non_coding_rating: float = Field(ge=1.0, le=5.0)
    communication_rating: float = Field(ge=1.0, le=5.0)
    feedback: str


class HackathonCreate(BaseModel):
    title: str
    organizer: str
    sponsor: str | None = None
    kind: Literal["platform_problem", "industry_challenge", "external_hackathon", "research_track"] = "platform_problem"
    domain: str
    description: str
    problem_statement: str
    required_tracks: list[str] = Field(default_factory=lambda: ["backend", "frontend", "ai_ml", "product_design"])
    desired_skills: list[str] = Field(default_factory=list)
    prize_pool: str = "$10,000 + Fast-Track Interviews"
    deadline: str = "2026-12-31"
    team_size_min: int = 3
    team_size_max: int = 5
    is_external: bool = False
    external_url: str | None = None


class RepoVerificationRequest(BaseModel):
    user_id: str
    skill_name: str
    artifact_url: str
    title: str
    description: str = ""
    is_non_coding: bool = False
    commit_count: int = Field(ge=0, default=18)
    lines_changed: int = Field(ge=0, default=650)
    pr_reviews_given: int = Field(ge=0, default=3)
    test_coverage_pct: float = Field(ge=0.0, le=100.0, default=72.0)
    burst_commit_ratio: float = Field(ge=0.0, le=1.0, default=0.15)
    boilerplate_similarity: float = Field(ge=0.0, le=1.0, default=0.12)
    doc_quality_score: float = Field(ge=0.0, le=1.0, default=0.80)
    assessment_score: float | None = Field(default=None, ge=0.0, le=100.0)


class DisputeCreate(BaseModel):
    evidence_id: str
    user_id: str
    reason: str
    supporting_context: str


class DisputeResolve(BaseModel):
    resolution: Literal["upheld_verified", "adjusted_score", "confirmed_flag"]
    reviewer_notes: str
    new_quality_score: float | None = Field(default=None, ge=0.0, le=5.0)
    new_confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class OpportunityCreate(BaseModel):
    org_name: str
    title: str
    opportunity_type: Literal["full_time", "internship", "remote", "international", "research", "freelance", "startup", "team_contract"]
    target_mode: Literal["individual", "team", "both"] = "individual"
    location: str = "Remote"
    remote_policy: Literal["remote", "hybrid", "onsite"] = "remote"
    international_eligible: bool = True
    salary_min: int = 80000
    salary_max: int = 130000
    currency: str = "USD"
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    required_team_tracks: list[str] = Field(default_factory=list)
    min_experience_years: float = 1.0
    domain: str = "AI & Developer Tools"
    description: str


class TeamOfferCreate(BaseModel):
    opportunity_id: str | None = None
    org_name: str
    title: str
    engagement_type: Literal["startup_hiring", "project_contract", "group_internship", "research_collaboration", "product_development"]
    team_id: str
    compensation: str
    message: str


class ConsentUpdate(BaseModel):
    user_id: str
    decision: Literal["approved", "declined"]


class ApplicationCreate(BaseModel):
    opportunity_id: str
    applicant_type: Literal["individual", "team"]
    user_id: str | None = None
    team_id: str | None = None
    cover_note: str = ""
