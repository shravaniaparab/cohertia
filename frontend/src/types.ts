export type Category = 'builder' | 'recruiter' | 'organiser';
export type WorkspaceMode = Category | 'reviewer';

export interface Account {
  id: string;
  name: string;
  email: string;
  verified: boolean;
  roles: string[];
  onboarding_step: number;
  onboarded: boolean;
  recruiter_status: 'none' | 'pending' | 'approved' | 'declined';
  organiser_status: Account['recruiter_status'];
  account_category: Category;
  active_workspace: WorkspaceMode | null;
  available_workspaces: WorkspaceMode[];
  builder_ready: boolean;
  reviewer: boolean;
  has_password: boolean;
  connected_providers: string[];
  recent_auth: boolean;
  expires_at: number;
  session_max_expires_at: number;
}

export interface Skill { name: string; track: string; proficiency: string; priority: string }
export interface Activity { kind: string; title: string; created_at: string }
export interface IntegrationInfo {
  username?: string;
  url?: string;
  fetched_at?: string;
  sync_error?: boolean;
  languages?: string[];
  public_repos?: number;
  repositories?: { name: string; url: string; language: string | null; updated_at: string }[];
  recent_public_events?: Record<string, number>;
  limitations?: string;
}
export interface Profile {
  id: string;
  name: string;
  headline: string;
  roles: string[];
  step: number;
  onboarded: boolean;
  details: Record<string, Record<string, any>>;
  privacy: { share_candidate: boolean; share_evidence: boolean; share_team: boolean };
  integrations: Record<string, IntegrationInfo>;
  activity: Activity[];
}
export interface Member { user_id: string; name: string; headline: string; role_in_team: string }
export interface Team {
  id: string; name: string; project_title: string; project_summary: string;
  github_repo: string | null; hackathon_id: string | null; members: Member[]; status: string;
}
export interface Proposal {
  id: string; status: string; decision: string; team_id?: string; rationale: string[];
  challenge_title?: string | null;
  members: { name: string; headline: string; role: string; decision: string }[];
}
export interface Matching { in_pool: boolean; team_size: number | null; team_id: string | null; proposals: Proposal[];
  challenge_interests: {hackathon_id:string; title:string; desired_team_size:number}[] }
export interface Task { id: string; title: string; description: string; assignee_id: string | null; status: string; due_date: string | null; evidence_url: string | null }
export interface Milestone { id: string; title: string; description: string; target_date: string; status: string }
export interface Workspace {
  team: Team; tasks: Task[]; milestones: Milestone[]; activity: Activity[];
  messages: { id: string; sender_name: string; content: string; created_at: string }[];
  docs: { id: string; title: string; content: string; updated_at: string }[];
  submissions: { id: string; title: string; summary: string; repo_url: string; demo_url: string | null; submitted_at: string }[];
  uploads: { id: string; filename: string; created_at: string }[];
  peer_reviews: { id: string; evaluator_id: string; evaluatee_id: string; evaluatee_name: string; technical_rating: number; collaboration_rating: number; non_coding_rating: number; communication_rating: number; feedback: string; created_at: string }[];
}
export interface Challenge {
  id: string; title: string; source: string; organizer: string; domain: string;
  problem_statement: string; external_url: string | null; deadline: string | null; desired_skills: string[];
}
export interface Opportunity {
  id: string; title: string; org_name: string; opportunity_type: string; target_mode: string;
  location: string; remote_policy: string; currency: string; domain: string; description: string;
  application_url: string; eligibility: string; source: string; salary_min: number | null; salary_max: number | null;
  created_at: string; international: boolean; skills: string[]; reasons: string[];
}
export interface Evidence {
  id: string; skill_name: string; title: string; source: string; reference: string | null; limitations: string;
  status: string; created_at: string; reviewed_at?: string; review_notes?: string; record_date?: string; record_summary?: string;
}
export interface Dispute {
  id: string; evidence_id: string; title?: string; reference?: string; review_notes?: string;
  reason: string; created_at: string; resolution?: string; record_date?: string; record_summary?: string;
}
export interface Offer {
  id: string; title: string; org_name: string; message: string; compensation: string; status: string; decision?: string;
}
