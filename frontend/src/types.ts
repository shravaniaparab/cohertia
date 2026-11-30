export interface SkillEntry {
  name: string;
  category: 'technical' | 'non_technical' | 'domain';
  track: 'backend' | 'frontend' | 'ai_ml' | 'product_design' | 'devops_security' | 'leadership_ops';
  self_rating: number;
  verified_level: number;
  confidence: number;
  years_experience: number;
  evidence_count: number;
  evidence_ids: string[];
}

export interface EmploymentPreferences {
  looking_for: string[];
  min_salary_usd: number | null;
  preferred_locations: string[];
  open_to_relocation: boolean;
  work_authorization: string[];
  open_to_whole_team_hiring: boolean;
}

export interface VisibilitySettings {
  profile_visibility: 'public' | 'recruiters_only' | 'team_only' | 'private';
  show_salary_expectations: boolean;
  show_location: boolean;
  show_peer_reviews: boolean;
  show_disputed_items: boolean;
}

export interface SkillHistoryPoint {
  timestamp: string;
  verified_skill_count: number;
  avg_verified_level: number;
  collaboration_score: number;
  reliability_score: number;
}

export interface UserProfile {
  id: string;
  name: string;
  headline: string;
  bio: string;
  location: string;
  country: string;
  timezone_offset: number;
  availability_hours: number;
  active_window: string;
  communication_style: string;
  working_style: string;
  leadership_preference: string;
  collaboration_preference: string;
  experience_years: number;
  career_ambitions: string;
  domain_interests: string[];
  skills: SkillEntry[];
  employment_prefs: EmploymentPreferences;
  integrations: {
    github_username?: string;
    linkedin_url?: string;
    portfolio_url?: string;
    github_stats?: any;
  };
  past_achievements: string[];
  visibility_settings: VisibilitySettings;
  collaboration_score: number;
  reliability_score: number;
  skill_history: SkillHistoryPoint[];
  blind_mode?: boolean;
  evidence?: SkillEvidence[];
  teams?: { id: string; name: string; project_title: string; status: string; collaboration_score: number; role_in_team: string }[];
  peer_evaluations?: any[];
}

export interface SkillEvidence {
  id: string;
  user_id: string;
  user_name?: string;
  skill_name: string;
  source_type: string;
  title: string;
  description: string;
  artifact_url: string | null;
  is_non_coding: boolean;
  metrics: Record<string, any>;
  quality_score: number;
  confidence: number;
  anomaly_flags: { code: string; severity: string; detail: string }[];
  status: string;
  created_at: string;
}

export interface TeamFormationRecommendation {
  overall_score: number;
  subscores: {
    complementarity: number;
    compatibility: number;
    timezone_availability: number;
    verified_proficiency: number;
  };
  members: {
    user_id: string;
    name: string;
    headline: string;
    suggested_role: string;
    leadership_preference: string;
    timezone_offset: number;
    availability_hours: number;
    collaboration_score: number;
    top_skills: { name: string; verified_level: number; self_rating: number; confidence: number }[];
  }[];
  track_coverage: Record<string, { coverage: number; primary_owner_id: string; primary_owner_name: string; primary_strength: number }>;
  matched_desired_skills: string[];
  missing_desired_skills: string[];
  utc_overlap_hours: number;
  overlap_window_utc: string;
  prior_collaborations: { users: string[]; score: number }[];
  rationale: string[];
}

export interface Team {
  id: string;
  name: string;
  tagline: string;
  hackathon_id: string | null;
  project_title: string;
  project_summary: string;
  project_type: string;
  status: string;
  formation_rationale: Record<string, any>;
  collective_skills: string[];
  collaboration_score: number;
  delivery_score: number;
  availability_status: string;
  github_repo: string | null;
  demo_url: string | null;
  created_at: string;
  members: {
    user_id: string;
    name: string;
    headline: string;
    role_in_team: string;
    timezone_offset: number;
    collaboration_score: number;
    top_skills: string[];
  }[];
}

export interface Hackathon {
  id: string;
  title: string;
  organizer: string;
  sponsor: string | null;
  kind: string;
  domain: string;
  description: string;
  problem_statement: string;
  required_tracks: string[];
  desired_skills: string[];
  prize_pool: string;
  deadline: string;
  is_external: boolean;
  external_url: string | null;
}

export interface Dispute {
  id: string;
  evidence_id: string;
  user_id: string;
  user_name: string;
  skill_name: string;
  evidence_title: string;
  quality_score: number;
  confidence: number;
  anomaly_flags: { code: string; severity: string; detail: string }[];
  evidence_status: string;
  reason: string;
  supporting_context: string;
  status: string;
  reviewer_notes: string | null;
  resolution: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface JobMatch {
  opportunity: {
    id: string;
    org_name: string;
    title: string;
    opportunity_type: string;
    location: string;
    remote_policy: string;
    international_eligible: boolean;
    salary_min: number;
    salary_max: number;
    currency: string;
    domain: string;
    required_skills: string[];
    preferred_skills: string[];
    min_experience_years: number;
    description: string;
  };
  match_score: number;
  breakdown: {
    verified_skill_fit: number;
    preference_fit: number;
    experience_fit: number;
  };
  matched_skills: { skill: string; verified_level: number; confidence: number; evidence_count: number; status: string }[];
  matched_preferred: string[];
  missing_qualifications: string[];
  why_it_matches: string[];
  upskilling_suggestions: { hackathon_id: string; title: string; bridges_skills: string[] }[];
}
