const BASE = '/api';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options?.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return res.json();
}

export const api = {
  getGovernanceOverview: () => request<any>('/governance/overview'),

  listUsers: (viewerMode = 'owner', blindMode = false) =>
    request<any[]>(`/users?viewer_mode=${viewerMode}&blind_mode=${blindMode}`),
  getUser: (id: string, viewerMode = 'owner', blindMode = false) =>
    request<any>(`/users/${id}?viewer_mode=${viewerMode}&blind_mode=${blindMode}`),
  createUser: (payload: any) =>
    request<any>('/users', { method: 'POST', body: JSON.stringify(payload) }),
  updateUser: (id: string, payload: any) =>
    request<any>(`/users/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  syncGithub: (id: string, username?: string) =>
    request<any>(`/users/${id}/sync-github${username ? `?github_username=${encodeURIComponent(username)}` : ''}`, {
      method: 'POST',
    }),

  formTeams: (payload: any) =>
    request<any>('/teams/form', { method: 'POST', body: JSON.stringify(payload) }),
  listTeams: () => request<any[]>('/teams'),
  createTeam: (payload: any) =>
    request<any>('/teams', { method: 'POST', body: JSON.stringify(payload) }),
  getWorkspace: (teamId: string) => request<any>(`/teams/${teamId}/workspace`),
  addTask: (teamId: string, payload: any) =>
    request<any>(`/teams/${teamId}/tasks`, { method: 'POST', body: JSON.stringify(payload) }),
  updateTask: (teamId: string, taskId: string, payload: any) =>
    request<any>(`/teams/${teamId}/tasks/${taskId}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  addMilestone: (teamId: string, payload: any) =>
    request<any>(`/teams/${teamId}/milestones`, { method: 'POST', body: JSON.stringify(payload) }),
  postMessage: (teamId: string, payload: any) =>
    request<any>(`/teams/${teamId}/messages`, { method: 'POST', body: JSON.stringify(payload) }),
  upsertDoc: (teamId: string, payload: any) =>
    request<any>(`/teams/${teamId}/docs`, { method: 'POST', body: JSON.stringify(payload) }),
  submitProject: (teamId: string, payload: any) =>
    request<any>(`/teams/${teamId}/submissions`, { method: 'POST', body: JSON.stringify(payload) }),
  submitPeerEval: (teamId: string, payload: any) =>
    request<any>(`/teams/${teamId}/peer-evaluations`, { method: 'POST', body: JSON.stringify(payload) }),

  listHackathons: (kind?: string) =>
    request<any[]>(`/hackathons${kind ? `?kind=${encodeURIComponent(kind)}` : ''}`),
  createHackathon: (payload: any) =>
    request<any>('/hackathons', { method: 'POST', body: JSON.stringify(payload) }),
  recommendHackathonsForTeam: (teamId: string) =>
    request<any[]>(`/hackathons/recommend/${teamId}`),

  listEvidence: (userId?: string, status?: string) => {
    const p = new URLSearchParams();
    if (userId) p.set('user_id', userId);
    if (status) p.set('status', status);
    const qs = p.toString();
    return request<any[]>(`/verification/evidence${qs ? `?${qs}` : ''}`);
  },
  analyzeVerification: (payload: any) =>
    request<any>('/verification/analyze', { method: 'POST', body: JSON.stringify(payload) }),
  listDisputes: () => request<any[]>('/verification/disputes'),
  createDispute: (payload: any) =>
    request<any>('/verification/disputes', { method: 'POST', body: JSON.stringify(payload) }),
  resolveDispute: (id: string, payload: any) =>
    request<any>(`/verification/disputes/${id}/resolve`, { method: 'POST', body: JSON.stringify(payload) }),

  listOpportunities: () => request<any[]>('/recruitment/opportunities'),
  createOpportunity: (payload: any) =>
    request<any>('/recruitment/opportunities', { method: 'POST', body: JSON.stringify(payload) }),
  getJobMatches: (userId: string) => request<any[]>(`/recruitment/jobs/match/${userId}`),
  discoverTeams: (params: { required_skills?: string; required_tracks?: string; domain?: string; blind_mode?: boolean }) => {
    const p = new URLSearchParams();
    if (params.required_skills) p.set('required_skills', params.required_skills);
    if (params.required_tracks) p.set('required_tracks', params.required_tracks);
    if (params.domain) p.set('domain', params.domain);
    if (params.blind_mode) p.set('blind_mode', 'true');
    return request<any[]>(`/recruitment/teams/discover?${p.toString()}`);
  },
  listTeamOffers: (teamId?: string) =>
    request<any[]>(`/recruitment/team-offers${teamId ? `?team_id=${teamId}` : ''}`),
  createTeamOffer: (payload: any) =>
    request<any>('/recruitment/team-offers', { method: 'POST', body: JSON.stringify(payload) }),
  respondTeamConsent: (offerId: string, payload: { user_id: string; decision: 'approved' | 'declined' }) =>
    request<any>(`/recruitment/team-offers/${offerId}/consent`, { method: 'POST', body: JSON.stringify(payload) }),
  applyToOpportunity: (payload: any) =>
    request<any>('/recruitment/applications', { method: 'POST', body: JSON.stringify(payload) }),
};
