from pydantic import BaseModel, Field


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
