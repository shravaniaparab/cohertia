from __future__ import annotations

from datetime import datetime, timezone
from backend.app.database import db_session, jdumps
from .prototype_profile_evolution import recompute_user_profile


def _sk(
    name: str,
    track: str,
    category: str = "technical",
    self_rating: float = 4.2,
    years: float = 2.0,
) -> dict:
    return {
        "name": name,
        "category": category,
        "track": track,
        "self_rating": self_rating,
        "verified_level": 0.0,
        "confidence": 0.0,
        "years_experience": years,
        "evidence_count": 0,
        "evidence_ids": [],
    }


def seed_database_if_empty(db_path=None) -> None:
    with db_session(db_path) as conn:
        existing = conn.execute("SELECT COUNT(*) as c FROM users").fetchone()["c"]
        if existing > 0:
            return

        now = datetime.now(timezone.utc).isoformat()

        users = [
            {
                "id": "usr_aarav",
                "name": "Aarav Mehta",
                "headline": "Distributed Systems & Backend Engineer",
                "bio": "Builds low-latency Python/Go APIs, event pipelines, and reproducible evaluation harnesses.",
                "location": "Bengaluru, India",
                "country": "India",
                "timezone_offset": 5.5,
                "availability_hours": 24,
                "active_window": "15:00-22:00",
                "communication_style": "async_structured",
                "working_style": "deep_focus",
                "leadership_preference": "co_lead",
                "collaboration_preference": "autonomous_modules",
                "experience_years": 3.5,
                "career_ambitions": "Founding backend/platform engineer at an AI infrastructure startup.",
                "domain_interests": ["Developer Tools", "FinTech", "Climate Tech", "AI Infrastructure"],
                "skills": [
                    _sk("Python", "backend", "technical", 4.7, 3.5),
                    _sk("FastAPI", "backend", "technical", 4.6, 2.5),
                    _sk("PostgreSQL", "backend", "technical", 4.2, 3.0),
                    _sk("Docker", "devops_security", "technical", 4.0, 2.0),
                ],
                "employment_prefs": {
                    "looking_for": ["full_time", "remote", "startup", "international"],
                    "min_salary_usd": 85000,
                    "preferred_locations": ["Remote", "Bengaluru", "London"],
                    "open_to_relocation": True,
                    "work_authorization": ["India", "Global Remote"],
                    "open_to_whole_team_hiring": True,
                },
                "integrations": {"github_username": "aarav-systems", "linkedin_url": "https://linkedin.com/in/aarav-mehta", "portfolio_url": "https://aarav.dev"},
                "past_achievements": ["Winner — Global Open-Source Infra Hack 2025", "Maintainer of async-queue-lite (1.2k stars)"],
                "collab": 0.92,
                "rel": 0.94,
            },
            {
                "id": "usr_elena",
                "name": "Elena Rostova",
                "headline": "Applied AI / ML & Retrieval Systems Engineer",
                "bio": "Specializes in multi-objective optimization, RAG pipelines, and rigorous offline/online ML evaluation.",
                "location": "Berlin, Germany",
                "country": "Germany",
                "timezone_offset": 1.0,
                "availability_hours": 22,
                "active_window": "11:00-18:00",
                "communication_style": "balanced",
                "working_style": "research_driven",
                "leadership_preference": "specialist",
                "collaboration_preference": "cross_functional_sprints",
                "experience_years": 4.0,
                "career_ambitions": "Lead ML Scientist building verifiable, human-aligned decision systems.",
                "domain_interests": ["AI Infrastructure", "HealthTech", "Climate Tech", "EdTech"],
                "skills": [
                    _sk("PyTorch", "ai_ml", "technical", 4.8, 4.0),
                    _sk("LLM Evaluation", "ai_ml", "technical", 4.6, 2.5),
                    _sk("Python", "ai_ml", "technical", 4.6, 4.0),
                    _sk("Vector Search", "ai_ml", "technical", 4.3, 2.0),
                ],
                "employment_prefs": {
                    "looking_for": ["full_time", "research", "remote", "international"],
                    "min_salary_usd": 105000,
                    "preferred_locations": ["Berlin", "Remote", "Zurich"],
                    "open_to_relocation": False,
                    "work_authorization": ["EU", "Global Remote"],
                    "open_to_whole_team_hiring": True,
                },
                "integrations": {"github_username": "elena-ml", "linkedin_url": "https://linkedin.com/in/elena-rostova", "portfolio_url": "https://rostova.ai"},
                "past_achievements": ["NeurIPS Workshop Co-Author 2025", "1st Place — Climate Grid AI Challenge"],
                "collab": 0.91,
                "rel": 0.93,
            },
            {
                "id": "usr_maya",
                "name": "Maya Chen",
                "headline": "Frontend Architect & Design Systems Engineer",
                "bio": "Crafts accessible React/TypeScript interfaces, interactive data visualizations, and crisp design systems.",
                "location": "London, UK",
                "country": "UK",
                "timezone_offset": 0.0,
                "availability_hours": 20,
                "active_window": "10:00-17:00",
                "communication_style": "sync_collaborative",
                "working_style": "rapid_iteration",
                "leadership_preference": "facilitator",
                "collaboration_preference": "pair_programming",
                "experience_years": 3.0,
                "career_ambitions": "Staff Product Engineer bridging design systems and complex AI UX.",
                "domain_interests": ["Developer Tools", "EdTech", "Civic Tech", "AI Infrastructure"],
                "skills": [
                    _sk("React", "frontend", "technical", 4.8, 3.5),
                    _sk("TypeScript", "frontend", "technical", 4.7, 3.0),
                    _sk("Design Systems", "frontend", "technical", 4.5, 2.5),
                    _sk("Data Visualization", "frontend", "technical", 4.3, 2.0),
                ],
                "employment_prefs": {
                    "looking_for": ["full_time", "remote", "startup", "freelance"],
                    "min_salary_usd": 90000,
                    "preferred_locations": ["London", "Remote"],
                    "open_to_relocation": False,
                    "work_authorization": ["UK", "Global Remote"],
                    "open_to_whole_team_hiring": True,
                },
                "integrations": {"github_username": "mayachen-ui", "linkedin_url": "https://linkedin.com/in/maya-chen-ui", "portfolio_url": "https://mayachen.design"},
                "past_achievements": ["Best UX Award — FinTech London Hack 2025", "Created open-source a11y-charts"],
                "collab": 0.95,
                "rel": 0.91,
            },
            {
                "id": "usr_tunde",
                "name": "Tunde Adeyemi",
                "headline": "Product Strategist, UX Researcher & Pitch Lead",
                "bio": "Turns messy technical prototypes into validated user workflows, sharp product specs, and winning demos.",
                "location": "Lagos, Nigeria",
                "country": "Nigeria",
                "timezone_offset": 1.0,
                "availability_hours": 22,
                "active_window": "11:00-18:00",
                "communication_style": "balanced",
                "working_style": "user_centric",
                "leadership_preference": "lead",
                "collaboration_preference": "cross_functional_sprints",
                "experience_years": 3.5,
                "career_ambitions": "Product Lead for global fintech or developer productivity startups.",
                "domain_interests": ["FinTech", "Developer Tools", "Civic Tech", "EdTech"],
                "skills": [
                    _sk("Product Strategy", "product_design", "non_technical", 4.8, 3.5),
                    _sk("UX Research", "product_design", "non_technical", 4.6, 3.0),
                    _sk("Figma", "product_design", "non_technical", 4.5, 3.0),
                    _sk("Technical Storytelling", "leadership_ops", "non_technical", 4.7, 3.5),
                ],
                "employment_prefs": {
                    "looking_for": ["full_time", "remote", "international", "startup"],
                    "min_salary_usd": 75000,
                    "preferred_locations": ["Remote", "London", "Toronto"],
                    "open_to_relocation": True,
                    "work_authorization": ["Nigeria", "Global Remote"],
                    "open_to_whole_team_hiring": True,
                },
                "integrations": {"github_username": "tunde-pm", "linkedin_url": "https://linkedin.com/in/tunde-adeyemi", "portfolio_url": "https://tundeadeyemi.co"},
                "past_achievements": ["Winner — Africa FinTech Innovation Sprint", "Led 4 cross-continental hackathon teams to podium"],
                "collab": 0.96,
                "rel": 0.92,
            },
            {
                "id": "usr_lucas",
                "name": "Lucas Silva",
                "headline": "Cloud Security & DevOps Platform Engineer",
                "bio": "Automates CI/CD, container hardening, Kubernetes deployments, and reproducible sandbox environments.",
                "location": "Sao Paulo, Brazil",
                "country": "Brazil",
                "timezone_offset": -3.0,
                "availability_hours": 18,
                "active_window": "09:00-15:00",
                "communication_style": "async_structured",
                "working_style": "deep_focus",
                "leadership_preference": "specialist",
                "collaboration_preference": "autonomous_modules",
                "experience_years": 4.5,
                "career_ambitions": "Principal Platform & Security Engineer.",
                "domain_interests": ["Cybersecurity", "AI Infrastructure", "FinTech"],
                "skills": [
                    _sk("Kubernetes", "devops_security", "technical", 4.6, 4.0),
                    _sk("Terraform", "devops_security", "technical", 4.5, 3.5),
                    _sk("AppSec Auditing", "devops_security", "technical", 4.4, 3.0),
                    _sk("Go", "backend", "technical", 4.1, 2.5),
                ],
                "employment_prefs": {
                    "looking_for": ["full_time", "remote", "freelance", "international"],
                    "min_salary_usd": 95000,
                    "preferred_locations": ["Remote", "US Remote"],
                    "open_to_relocation": False,
                    "work_authorization": ["Brazil", "Global Remote"],
                    "open_to_whole_team_hiring": True,
                },
                "integrations": {"github_username": "lucassilva-sec", "linkedin_url": "https://linkedin.com/in/lucas-silva-sec", "portfolio_url": ""},
                "past_achievements": ["DEFCON Cloud Village Speaker", "Zero-downtime deploy template (800 stars)"],
                "collab": 0.88,
                "rel": 0.94,
            },
            {
                "id": "usr_sofia",
                "name": "Sofia Lindqvist",
                "headline": "Climate Data Scientist & Graph ML Engineer",
                "bio": "Applies graph neural networks and spatio-temporal forecasting to energy grids and supply chains.",
                "location": "Stockholm, Sweden",
                "country": "Sweden",
                "timezone_offset": 1.0,
                "availability_hours": 20,
                "active_window": "12:00-18:00",
                "communication_style": "balanced",
                "working_style": "research_driven",
                "leadership_preference": "co_lead",
                "collaboration_preference": "cross_functional_sprints",
                "experience_years": 3.0,
                "career_ambitions": "Research Engineer in Climate AI & Energy Optimization.",
                "domain_interests": ["Climate Tech", "HealthTech", "AI Infrastructure"],
                "skills": [
                    _sk("Graph Algorithms", "ai_ml", "technical", 4.7, 3.0),
                    _sk("Python", "ai_ml", "technical", 4.6, 3.5),
                    _sk("SciPy Optimization", "ai_ml", "technical", 4.5, 3.0),
                    _sk("Technical Writing", "product_design", "non_technical", 4.2, 2.5),
                ],
                "employment_prefs": {
                    "looking_for": ["research", "full_time", "remote", "international"],
                    "min_salary_usd": 88000,
                    "preferred_locations": ["Stockholm", "Remote", "Berlin"],
                    "open_to_relocation": True,
                    "work_authorization": ["EU", "Global Remote"],
                    "open_to_whole_team_hiring": True,
                },
                "integrations": {"github_username": "sofia-graphml", "linkedin_url": "https://linkedin.com/in/sofia-lindqvist", "portfolio_url": "https://sofialindqvist.se"},
                "past_achievements": ["EU Green Grid Hack Finalist 2025", "Published open climate benchmark"],
                "collab": 0.90,
                "rel": 0.91,
            },
            {
                "id": "usr_kenji",
                "name": "Kenji Takahashi",
                "headline": "Full-Stack TypeScript & WebGL Engineer",
                "bio": "Builds snappy interactive frontends, real-time multiplayer canvases, and Node/Edge backends.",
                "location": "Tokyo, Japan",
                "country": "Japan",
                "timezone_offset": 9.0,
                "availability_hours": 16,
                "active_window": "19:00-23:00",
                "communication_style": "async_structured",
                "working_style": "rapid_iteration",
                "leadership_preference": "specialist",
                "collaboration_preference": "autonomous_modules",
                "experience_years": 2.5,
                "career_ambitions": "Senior Creative Technologist / Full-Stack Engineer.",
                "domain_interests": ["EdTech", "Developer Tools", "HealthTech"],
                "skills": [
                    _sk("TypeScript", "frontend", "technical", 4.6, 2.5),
                    _sk("React", "frontend", "technical", 4.5, 2.5),
                    _sk("Node.js", "backend", "technical", 4.2, 2.0),
                    _sk("WebSockets", "backend", "technical", 4.1, 2.0),
                ],
                "employment_prefs": {
                    "looking_for": ["full_time", "remote", "freelance", "startup"],
                    "min_salary_usd": 78000,
                    "preferred_locations": ["Tokyo", "Remote"],
                    "open_to_relocation": False,
                    "work_authorization": ["Japan", "Global Remote"],
                    "open_to_whole_team_hiring": True,
                },
                "integrations": {"github_username": "kenji-canvas", "linkedin_url": "https://linkedin.com/in/kenji-t", "portfolio_url": ""},
                "past_achievements": ["Tokyo EdTech Jam Best Prototype 2025"],
                "collab": 0.87,
                "rel": 0.89,
            },
            {
                "id": "usr_amara",
                "name": "Amara Okafor",
                "headline": "Biomedical Data & Healthcare Product Designer",
                "bio": "Bridges clinical workflow research, HIPAA-aware product design, and data visualization.",
                "location": "Toronto, Canada",
                "country": "Canada",
                "timezone_offset": -5.0,
                "availability_hours": 18,
                "active_window": "09:00-14:00",
                "communication_style": "sync_collaborative",
                "working_style": "user_centric",
                "leadership_preference": "facilitator",
                "collaboration_preference": "cross_functional_sprints",
                "experience_years": 2.0,
                "career_ambitions": "Product Designer / PM at a clinical AI startup.",
                "domain_interests": ["HealthTech", "Civic Tech", "EdTech"],
                "skills": [
                    _sk("UX Research", "product_design", "non_technical", 4.6, 2.0),
                    _sk("Figma", "product_design", "non_technical", 4.7, 2.5),
                    _sk("Healthcare Compliance", "product_design", "domain", 4.2, 2.0),
                    _sk("SQL", "backend", "technical", 3.5, 1.5),
                ],
                "employment_prefs": {
                    "looking_for": ["internship", "full_time", "remote", "startup"],
                    "min_salary_usd": 65000,
                    "preferred_locations": ["Toronto", "Remote", "New York"],
                    "open_to_relocation": True,
                    "work_authorization": ["Canada", "Global Remote"],
                    "open_to_whole_team_hiring": True,
                },
                "integrations": {"github_username": "amara-healthux", "linkedin_url": "https://linkedin.com/in/amara-okafor", "portfolio_url": "https://amara.ux"},
                "past_achievements": ["MedHacks Toronto Winner — Patient Triage Flow"],
                "collab": 0.93,
                "rel": 0.90,
            },
            {
                "id": "usr_mateo",
                "name": "Mateo Alvarez",
                "headline": "Rust & High-Performance Backend Engineer",
                "bio": "Systems programmer focused on Rust microservices, Postgres internals, and deterministic testing.",
                "location": "Madrid, Spain",
                "country": "Spain",
                "timezone_offset": 1.0,
                "availability_hours": 21,
                "active_window": "11:00-17:00",
                "communication_style": "async_structured",
                "working_style": "deep_focus",
                "leadership_preference": "specialist",
                "collaboration_preference": "autonomous_modules",
                "experience_years": 3.0,
                "career_ambitions": "Systems Engineer on high-throughput fintech or developer tooling.",
                "domain_interests": ["FinTech", "Cybersecurity", "Developer Tools"],
                "skills": [
                    _sk("Rust", "backend", "technical", 4.6, 2.5),
                    _sk("PostgreSQL", "backend", "technical", 4.4, 3.0),
                    _sk("FastAPI", "backend", "technical", 4.1, 2.0),
                    _sk("Automated Testing", "devops_security", "technical", 4.3, 3.0),
                ],
                "employment_prefs": {
                    "looking_for": ["full_time", "remote", "international"],
                    "min_salary_usd": 85000,
                    "preferred_locations": ["Madrid", "Remote"],
                    "open_to_relocation": False,
                    "work_authorization": ["EU", "Global Remote"],
                    "open_to_whole_team_hiring": True,
                },
                "integrations": {"github_username": "mateo-rs", "linkedin_url": "https://linkedin.com/in/mateo-alvarez", "portfolio_url": ""},
                "past_achievements": ["OSS contributor to sqlx-bench"],
                "collab": 0.86,
                "rel": 0.92,
            },
            {
                "id": "usr_priya",
                "name": "Priya Nair",
                "headline": "CS Undergrad & Applied NLP Builder",
                "bio": "Final-year CS student building evaluation benchmarks, dataset pipelines, and React prototypes.",
                "location": "Singapore",
                "country": "Singapore",
                "timezone_offset": 8.0,
                "availability_hours": 25,
                "active_window": "17:00-23:00",
                "communication_style": "balanced",
                "working_style": "rapid_iteration",
                "leadership_preference": "co_lead",
                "collaboration_preference": "cross_functional_sprints",
                "experience_years": 1.0,
                "career_ambitions": "ML Engineering Internship or New Grad role in Responsible AI.",
                "domain_interests": ["AI Infrastructure", "EdTech", "Civic Tech"],
                "skills": [
                    _sk("Python", "ai_ml", "technical", 4.3, 2.0),
                    _sk("PyTorch", "ai_ml", "technical", 4.0, 1.5),
                    _sk("React", "frontend", "technical", 3.8, 1.5),
                    _sk("Prompt & Eval Design", "ai_ml", "technical", 4.2, 1.0),
                ],
                "employment_prefs": {
                    "looking_for": ["internship", "research", "remote", "international"],
                    "min_salary_usd": 45000,
                    "preferred_locations": ["Singapore", "Remote", "San Francisco"],
                    "open_to_relocation": True,
                    "work_authorization": ["Singapore", "Global Remote"],
                    "open_to_whole_team_hiring": True,
                },
                "integrations": {"github_username": "priya-nlp", "linkedin_url": "https://linkedin.com/in/priya-nair-ai", "portfolio_url": ""},
                "past_achievements": ["2nd Place — ASEAN University AI Hack"],
                "collab": 0.89,
                "rel": 0.90,
            },
            {
                "id": "usr_devon",
                "name": "Devon Brooks",
                "headline": "Full-Stack Engineer (Self-Assessed Expert Demo Profile)",
                "bio": "Rapid prototyper exploring automated skill verification and dispute workflows.",
                "location": "Austin, USA",
                "country": "USA",
                "timezone_offset": -6.0,
                "availability_hours": 15,
                "active_window": "08:00-13:00",
                "communication_style": "sync_collaborative",
                "working_style": "rapid_iteration",
                "leadership_preference": "lead",
                "collaboration_preference": "pair_programming",
                "experience_years": 1.5,
                "career_ambitions": "Full-stack product engineer at an early-stage startup.",
                "domain_interests": ["Developer Tools", "FinTech"],
                "skills": [
                    _sk("React", "frontend", "technical", 4.9, 1.5),
                    _sk("Node.js", "backend", "technical", 4.8, 1.5),
                    _sk("System Architecture", "backend", "technical", 4.7, 1.0),
                ],
                "employment_prefs": {
                    "looking_for": ["full_time", "startup", "remote"],
                    "min_salary_usd": 80000,
                    "preferred_locations": ["Austin", "Remote"],
                    "open_to_relocation": False,
                    "work_authorization": ["USA"],
                    "open_to_whole_team_hiring": False,
                },
                "integrations": {"github_username": "devon-fast", "linkedin_url": "", "portfolio_url": ""},
                "past_achievements": ["Built 3 weekend hackathon MVPs"],
                "collab": 0.78,
                "rel": 0.76,
            },
            {
                "id": "usr_hana",
                "name": "Hana Novak",
                "headline": "QA Automation, Reproducibility & Technical PM",
                "bio": "Ensures hackathon and production projects actually reproduce, pass E2E tests, and ship cleanly.",
                "location": "Warsaw, Poland",
                "country": "Poland",
                "timezone_offset": 1.0,
                "availability_hours": 20,
                "active_window": "11:00-18:00",
                "communication_style": "async_structured",
                "working_style": "deep_focus",
                "leadership_preference": "facilitator",
                "collaboration_preference": "cross_functional_sprints",
                "experience_years": 3.0,
                "career_ambitions": "Technical Program Manager / Release Quality Lead.",
                "domain_interests": ["AI Infrastructure", "Cybersecurity", "Developer Tools"],
                "skills": [
                    _sk("QA & Reproducibility", "devops_security", "non_technical", 4.7, 3.0),
                    _sk("Automated Testing", "devops_security", "technical", 4.5, 3.0),
                    _sk("Technical Documentation", "product_design", "non_technical", 4.6, 3.0),
                    _sk("Release Management", "leadership_ops", "non_technical", 4.4, 2.5),
                ],
                "employment_prefs": {
                    "looking_for": ["full_time", "remote", "international", "freelance"],
                    "min_salary_usd": 76000,
                    "preferred_locations": ["Warsaw", "Remote", "Berlin"],
                    "open_to_relocation": True,
                    "work_authorization": ["EU", "Global Remote"],
                    "open_to_whole_team_hiring": True,
                },
                "integrations": {"github_username": "hana-qa", "linkedin_url": "https://linkedin.com/in/hana-novak", "portfolio_url": ""},
                "past_achievements": ["QA Lead for 2 winning EU Open Data projects"],
                "collab": 0.94,
                "rel": 0.96,
            },
        ]

        for u in users:
            conn.execute(
                """
                INSERT INTO users (
                    id, name, headline, bio, location, country, timezone_offset, availability_hours,
                    active_window, communication_style, working_style, leadership_preference,
                    collaboration_preference, experience_years, career_ambitions, domain_interests_json,
                    skills_json, employment_prefs_json, integrations_json, past_achievements_json,
                    visibility_settings_json, collaboration_score, reliability_score, skill_history_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    u["id"],
                    u["name"],
                    u["headline"],
                    u["bio"],
                    u["location"],
                    u["country"],
                    u["timezone_offset"],
                    u["availability_hours"],
                    u["active_window"],
                    u["communication_style"],
                    u["working_style"],
                    u["leadership_preference"],
                    u["collaboration_preference"],
                    u["experience_years"],
                    u["career_ambitions"],
                    jdumps(u["domain_interests"]),
                    jdumps(u["skills"]),
                    jdumps(u["employment_prefs"]),
                    jdumps(u["integrations"]),
                    jdumps(u["past_achievements"]),
                    jdumps(
                        {
                            "profile_visibility": "public",
                            "show_salary_expectations": False,
                            "show_location": True,
                            "show_peer_reviews": True,
                            "show_disputed_items": False,
                        }
                    ),
                    u["collab"],
                    u["rel"],
                    jdumps(
                        [
                            {
                                "timestamp": "2026-06-01",
                                "verified_skill_count": 1,
                                "avg_verified_level": 3.8,
                                "collaboration_score": round(u["collab"] - 0.04, 2),
                                "reliability_score": round(u["rel"] - 0.03, 2),
                            },
                            {
                                "timestamp": "2026-09-15",
                                "verified_skill_count": 2,
                                "avg_verified_level": 4.2,
                                "collaboration_score": round(u["collab"] - 0.02, 2),
                                "reliability_score": round(u["rel"] - 0.01, 2),
                            },
                        ]
                    ),
                    now,
                    now,
                ),
            )

        # Collaboration Graph Edges (proven teammates)
        edges = [
            ("usr_aarav", "usr_elena", 2, 0.94, "Shipped Climate Grid Optimizer in 48h"),
            ("usr_maya", "usr_tunde", 3, 0.96, "3 cross-functional sprints with top UX scores"),
            ("usr_elena", "usr_sofia", 2, 0.91, "Co-authored climate forecasting benchmark"),
            ("usr_aarav", "usr_maya", 1, 0.90, "Clean API contract + UI integration"),
            ("usr_hana", "usr_mateo", 2, 0.93, "Zero-regression Rust CI pipeline"),
        ]
        for ua, ub, cnt, sc, notes in edges:
            a, b = sorted((ua, ub))
            conn.execute(
                "INSERT INTO collaboration_edges (user_a, user_b, projects_together, success_score, notes) VALUES (?, ?, ?, ?, ?)",
                (a, b, cnt, sc, notes),
            )

        # Hackathons & Challenges
        hackathons = [
            {
                "id": "hck_grid",
                "title": "Autonomous Microgrid Load Balancing Challenge",
                "organizer": "Cohertia Climate Lab",
                "sponsor": "NordicGrid Energy",
                "kind": "industry_challenge",
                "domain": "Climate Tech",
                "description": "Design a real-time forecasting and dispatch dashboard that coordinates solar, battery storage, and EV chargers across neighborhood microgrids.",
                "problem_statement": "Build an interpretable optimization engine + operator UI capable of shaving peak transformer load by 22% with reproducible backtests.",
                "required_tracks": ["backend", "frontend", "ai_ml", "product_design"],
                "desired_skills": ["Python", "PyTorch", "React", "SciPy Optimization", "UX Research"],
                "prize_pool": "$25,000 + Whole-Team Pilot Contract",
                "deadline": "2026-12-20",
                "is_external": 0,
                "external_url": None,
            },
            {
                "id": "hck_audit",
                "title": "Verifiable AI Agent Audit & Guardrail Suite",
                "organizer": "Cohertia Core",
                "sponsor": "VeriStack AI",
                "kind": "platform_problem",
                "domain": "AI Infrastructure",
                "description": "Create an open-source telemetry and evaluation platform that verifies tool-use agents against safety, latency, and hallucination rubrics.",
                "problem_statement": "Provide deterministic trace replay, automated anomaly flagging, and human-in-the-loop review queues for enterprise agent deployments.",
                "required_tracks": ["backend", "frontend", "ai_ml", "devops_security"],
                "desired_skills": ["FastAPI", "LLM Evaluation", "TypeScript", "Docker", "Automated Testing"],
                "prize_pool": "$18,000 + Fast-Track Engineering Interviews",
                "deadline": "2026-12-15",
                "is_external": 0,
                "external_url": None,
            },
            {
                "id": "hck_triage",
                "title": "Multilingual Rural Clinic Triage & Handoff Copilot",
                "organizer": "Global Health Open Innovation",
                "sponsor": "MedBridge Foundation",
                "kind": "research_track",
                "domain": "HealthTech",
                "description": "Develop an offline-resilient clinical intake & triage assistant prioritizing explainability, zero-bias scoring, and clinician override.",
                "problem_statement": "Demonstrate reproducible triage routing with human-centered mobile UX and formal uncertainty calibration.",
                "required_tracks": ["ai_ml", "frontend", "product_design", "backend"],
                "desired_skills": ["Python", "UX Research", "Figma", "Healthcare Compliance", "React"],
                "prize_pool": "$15,000 Research Grant + Clinical Pilot",
                "deadline": "2027-01-12",
                "is_external": 0,
                "external_url": None,
            },
            {
                "id": "hck_fintech",
                "title": "Cross-Border SME Treasury & Fraud Shield",
                "organizer": "Cohertia FinTech Track",
                "sponsor": "PayPulse Global",
                "kind": "industry_challenge",
                "domain": "FinTech",
                "description": "Build a real-time invoice reconciliation and anomaly-detection engine for emerging-market exporters.",
                "problem_statement": "Combine high-throughput ledger APIs with explainable fraud alerts and clean SME cashflow visualizations.",
                "required_tracks": ["backend", "frontend", "devops_security", "product_design"],
                "desired_skills": ["Rust", "PostgreSQL", "React", "AppSec Auditing", "Product Strategy"],
                "prize_pool": "$20,000 + Team Residency Offer",
                "deadline": "2026-12-28",
                "is_external": 0,
                "external_url": None,
            },
            {
                "id": "hck_ext_eth",
                "title": "Open Civic Data & Public Procurement Transparency (External)",
                "organizer": "CivicTech Europe",
                "sponsor": "EU Digital Commons",
                "kind": "external_hackathon",
                "domain": "Civic Tech",
                "description": "External international hackathon hosted by CivicTech Europe; track milestones and verified commits directly inside Cohertia.",
                "problem_statement": "Uncover public-tender anomalies using graph clustering and publish an accessible citizen portal.",
                "required_tracks": ["ai_ml", "frontend", "product_design", "devops_security"],
                "desired_skills": ["Graph Algorithms", "Data Visualization", "QA & Reproducibility", "Technical Storytelling"],
                "prize_pool": "EUR 12,000 + Civic Fellowship",
                "deadline": "2027-01-25",
                "is_external": 1,
                "external_url": "https://civictech-europe.example.org/hack-2026",
            },
        ]

        for h in hackathons:
            conn.execute(
                """
                INSERT INTO hackathons (
                    id, title, organizer, sponsor, kind, domain, description, problem_statement,
                    required_tracks_json, desired_skills_json, prize_pool, deadline,
                    team_size_min, team_size_max, is_external, external_url, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 3, 5, ?, ?, 'open', ?)
                """,
                (
                    h["id"],
                    h["title"],
                    h["organizer"],
                    h["sponsor"],
                    h["kind"],
                    h["domain"],
                    h["description"],
                    h["problem_statement"],
                    jdumps(h["required_tracks"]),
                    jdumps(h["desired_skills"]),
                    h["prize_pool"],
                    h["deadline"],
                    h["is_external"],
                    h["external_url"],
                    now,
                ),
            )

        # Established Teams
        teams = [
            {
                "id": "tm_verigrid",
                "name": "GridPulse Collective",
                "tagline": "Cross-continental Climate AI & Systems Squad",
                "hackathon_id": "hck_grid",
                "project_title": "GridPulse: Interpretable Microgrid Dispatch Engine",
                "project_summary": "Real-time solar/storage dispatch optimizer combining PyTorch load forecasting, FastAPI streaming, and an accessible operator console.",
                "project_type": "industry_challenge",
                "collective_skills": ["Python", "FastAPI", "PyTorch", "React", "TypeScript", "Product Strategy", "UX Research"],
                "collab": 0.95,
                "delivery": 0.93,
                "github_repo": "https://github.com/cohertia-teams/gridpulse-engine",
                "demo_url": "https://gridpulse-demo.cohertia.app",
                "members": [
                    ("usr_aarav", "backend"),
                    ("usr_elena", "ai_ml"),
                    ("usr_maya", "frontend"),
                    ("usr_tunde", "product_design"),
                ],
            },
            {
                "id": "tm_aegis",
                "name": "Aegis Repro Lab",
                "tagline": "High-Assurance Systems, Security & Reproducibility Unit",
                "hackathon_id": "hck_audit",
                "project_title": "AegisTrace: Deterministic Agent Guardrail & Ledger",
                "project_summary": "Rust/Go telemetry collector paired with graph anomaly scoring and automated CI reproducibility verification.",
                "project_type": "platform_hackathon",
                "collective_skills": ["Rust", "PostgreSQL", "Kubernetes", "AppSec Auditing", "Graph Algorithms", "QA & Reproducibility"],
                "collab": 0.91,
                "delivery": 0.94,
                "github_repo": "https://github.com/cohertia-teams/aegistrace",
                "demo_url": "https://aegistrace.cohertia.app",
                "members": [
                    ("usr_mateo", "backend"),
                    ("usr_lucas", "devops_security"),
                    ("usr_sofia", "ai_ml"),
                    ("usr_hana", "leadership_ops"),
                ],
            },
            {
                "id": "tm_carebridge",
                "name": "CareBridge Studio",
                "tagline": "Human-Centered Clinical AI & EdTech Builders",
                "hackathon_id": "hck_triage",
                "project_title": "CareBridge Offline Triage Copilot",
                "project_summary": "Multilingual clinic intake flow with calibrated confidence indicators, offline sync, and clinician-first UX.",
                "project_type": "research_innovation",
                "collective_skills": ["Python", "PyTorch", "React", "TypeScript", "UX Research", "Figma", "Healthcare Compliance"],
                "collab": 0.90,
                "delivery": 0.88,
                "github_repo": "https://github.com/cohertia-teams/carebridge-copilot",
                "demo_url": "https://carebridge.cohertia.app",
                "members": [
                    ("usr_priya", "ai_ml"),
                    ("usr_kenji", "frontend"),
                    ("usr_amara", "product_design"),
                ],
            },
        ]

        for t in teams:
            conn.execute(
                """
                INSERT INTO teams (
                    id, name, tagline, hackathon_id, project_title, project_summary,
                    project_type, status, formation_rationale_json, collective_skills_json,
                    collaboration_score, delivery_score, availability_status, github_repo, demo_url, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, ?, ?, 'open_to_opportunities', ?, ?, ?)
                """,
                (
                    t["id"],
                    t["name"],
                    t["tagline"],
                    t["hackathon_id"],
                    t["project_title"],
                    t["project_summary"],
                    t["project_type"],
                    jdumps(
                        {
                            "complementarity_score": 93.4,
                            "compatibility_score": 91.8,
                            "shared_sync_window": "11:00-17:00 UTC",
                            "note": "Formed for complete end-to-end delivery with distinct track ownership.",
                        }
                    ),
                    jdumps(t["collective_skills"]),
                    t["collab"],
                    t["delivery"],
                    t["github_repo"],
                    t["demo_url"],
                    now,
                ),
            )
            for uid, role in t["members"]:
                conn.execute(
                    "INSERT INTO team_members (team_id, user_id, role_in_team, joined_at) VALUES (?, ?, ?, ?)",
                    (t["id"], uid, role, now),
                )

        # Workspace Tasks, Milestones, Messages, Docs, Submissions, Peer Evals for GridPulse Collective & Aegis
        tasks = [
            ("tsk_1", "tm_verigrid", "Implement FastAPI telemetry ingestion & backtest runner", "Streaming endpoint with Pydantic validation and 85% pytest coverage.", "usr_aarav", "engineering", 4, "done", "2026-11-20", "https://github.com/cohertia-teams/gridpulse-engine/pull/14"),
            ("tsk_2", "tm_verigrid", "Train quantile load forecasting model & calibration checks", "Evaluate pinball loss across 12 substations.", "usr_elena", "ai_ml", 5, "done", "2026-11-22", "https://github.com/cohertia-teams/gridpulse-engine/pull/19"),
            ("tsk_3", "tm_verigrid", "Build operator dispatch console & SVG load curve charts", "WCAG AA keyboard-accessible interactive controls.", "usr_maya", "design_ux", 4, "done", "2026-11-24", "https://github.com/cohertia-teams/gridpulse-engine/pull/22"),
            ("tsk_4", "tm_verigrid", "Conduct 6 grid-operator interviews & write GTM pitch deck", "Validated override workflow and peak-shaving ROI model.", "usr_tunde", "product_research", 4, "done", "2026-11-25", "https://cohertia.app/artifacts/gridpulse-research"),
            ("tsk_5", "tm_verigrid", "Add Docker Compose reproducible demo harness", "One-command startup for sponsor judges.", "usr_aarav", "qa_reproducibility", 3, "in_progress", "2026-12-02", None),
            ("tsk_6", "tm_aegis", "Implement zero-copy Rust trace ring buffer", "Benchmarked at 120k events/sec.", "usr_mateo", "engineering", 5, "done", "2026-11-21", "https://github.com/cohertia-teams/aegistrace/pull/9"),
            ("tsk_7", "tm_aegis", "Create reproducible E2E verification matrix", "Automated container smoke suite.", "usr_hana", "qa_reproducibility", 4, "done", "2026-11-25", "https://github.com/cohertia-teams/aegistrace/pull/12"),
        ]
        for row in tasks:
            conn.execute(
                "INSERT INTO team_tasks (id, team_id, title, description, assignee_id, category, complexity, status, due_date, evidence_url, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (*row, now),
            )

        milestones = [
            ("ms_1", "tm_verigrid", "Forecasting & API Baseline", "Core FastAPI service + PyTorch model validated on historical NordicGrid data.", "2026-11-24", "completed", 100),
            ("ms_2", "tm_verigrid", "Reproducible Pilot Package", "Dockerized submission, operator UX signoff, and technical documentation.", "2026-12-10", "in_progress", 78),
            ("ms_3", "tm_aegis", "Deterministic Replay v1", "Trace ingestion, anomaly rules, and Kubernetes Helm chart.", "2026-12-08", "in_progress", 85),
        ]
        for m in milestones:
            conn.execute("INSERT INTO team_milestones VALUES (?, ?, ?, ?, ?, ?, ?)", m)

        messages = [
            ("msg_1", "tm_verigrid", "usr_tunde", "Tunde Adeyemi", "general", "Operators emphasized they need confidence bands before trusting auto-dispatch. Added that to the spec!", now),
            ("msg_2", "tm_verigrid", "usr_elena", "Elena Rostova", "architecture", "Exposed p10/p50/p90 quantile intervals in /forecast endpoint — PR #19 ready for review.", now),
            ("msg_3", "tm_verigrid", "usr_maya", "Maya Chen", "design", "Wired the shaded uncertainty band onto the dispatch timeline chart. Keyboard nav verified!", now),
            ("msg_4", "tm_verigrid", "usr_aarav", "Aarav Mehta", "general", "Test suite passing at 86% coverage; working on one-command Docker reproducibility next.", now),
        ]
        for msg in messages:
            conn.execute("INSERT INTO team_messages VALUES (?, ?, ?, ?, ?, ?, ?)", msg)

        docs = [
            ("doc_1", "tm_verigrid", "GridPulse System Architecture & Evaluation Protocol", "## Architecture\n- **Ingestion & Dispatch API**: FastAPI + async worker queue (`usr_aarav`)\n- **Forecasting**: Quantile PyTorch forecaster (`usr_elena`)\n- **Operator Console**: React + TypeScript accessible SVG charts (`usr_maya`)\n- **Operator Discovery & GTM**: 6 field interviews + override UX (`usr_tunde`)\n\n## Reproducibility\nAll backtest metrics run deterministically via `docker compose up --build`.", "usr_tunde", now),
            ("doc_2", "tm_aegis", "AegisTrace Threat Model & Benchmark Notes", "## Reproducibility & Security\nVerified deterministic replay across Linux/Windows containers with signed SBOM artifacts.", "usr_hana", now),
        ]
        for d in docs:
            conn.execute("INSERT INTO team_docs VALUES (?, ?, ?, ?, ?, ?)", d)

        submissions = [
            ("sub_1", "tm_verigrid", "hck_grid", "GridPulse v1.2 — Quantile Microgrid Optimizer", "Achieved 24.1% simulated peak-load reduction with full reproducibility and operator override.", "https://github.com/cohertia-teams/gridpulse-engine", "https://gridpulse-demo.cohertia.app", 0.95, 0.92, now),
            ("sub_2", "tm_aegis", "hck_audit", "AegisTrace Deterministic Agent Guardrail", "Zero-copy trace collector with reproducible container verification.", "https://github.com/cohertia-teams/aegistrace", "https://aegistrace.cohertia.app", 0.96, 0.90, now),
        ]
        for s in submissions:
            conn.execute("INSERT INTO project_submissions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", s)

        peer_evals = [
            ("pe_1", "tm_verigrid", "usr_tunde", "usr_aarav", 4.9, 4.8, 4.5, 4.7, "Aarav delivered clean API contracts ahead of schedule and reviewed every PR thoroughly.", now),
            ("pe_2", "tm_verigrid", "usr_aarav", "usr_tunde", 4.4, 5.0, 4.9, 5.0, "Tunde's operator interviews prevented two major product dead-ends and anchored our demo story.", now),
            ("pe_3", "tm_verigrid", "usr_elena", "usr_maya", 4.8, 4.9, 4.8, 4.9, "Maya turned raw quantile arrays into an intuitive uncertainty band UI in under 24 hours.", now),
            ("pe_4", "tm_verigrid", "usr_maya", "usr_elena", 4.9, 4.8, 4.6, 4.8, "Elena documented every model assumption and calibration metric clearly.", now),
        ]
        for pe in peer_evals:
            conn.execute("INSERT INTO peer_evaluations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", pe)

        # Skill Evidence Records (Verified coding, Verified non-coding, + 2 Flagged anomalies)
        evidence_seed = [
            ("ev_01", "usr_aarav", "Python", "github_analysis", "GridPulse Async Dispatch API", "Substantive modular FastAPI backend with 86% test coverage and 5 thorough PR reviews.", "https://github.com/cohertia-teams/gridpulse-engine/pull/14", 0, {"commit_count": 22, "lines_changed": 940, "pr_reviews_given": 5, "test_coverage_pct": 86.0, "burst_commit_ratio": 0.12, "boilerplate_similarity": 0.08, "doc_quality_score": 0.90}, 4.75, 0.92, [], "verified"),
            ("ev_02", "usr_aarav", "FastAPI", "github_analysis", "OpenAPI Telemetry & Queue Worker", "Clean dependency injection, async worker pool, and reproducible Docker setup.", "https://github.com/cohertia-teams/gridpulse-engine/pull/18", 0, {"commit_count": 16, "lines_changed": 680, "pr_reviews_given": 4, "test_coverage_pct": 82.0, "burst_commit_ratio": 0.15, "boilerplate_similarity": 0.10, "doc_quality_score": 0.88}, 4.60, 0.90, [], "verified"),
            ("ev_03", "usr_elena", "PyTorch", "github_analysis", "Quantile Load Forecaster & Calibration", "Custom PyTorch quantile loss module with deterministic seed benchmarks.", "https://github.com/cohertia-teams/gridpulse-engine/pull/19", 0, {"commit_count": 19, "lines_changed": 810, "pr_reviews_given": 4, "test_coverage_pct": 84.0, "burst_commit_ratio": 0.10, "boilerplate_similarity": 0.09, "doc_quality_score": 0.92}, 4.80, 0.93, [], "verified"),
            ("ev_04", "usr_elena", "LLM Evaluation", "technical_assessment", "Agent Eval Harness Benchmark", "Completed adversarial RAG & tool-call scoring suite (94/100).", "https://cohertia.app/assessments/eval-94", 0, {"commit_count": 12, "lines_changed": 520, "pr_reviews_given": 3, "test_coverage_pct": 88.0, "burst_commit_ratio": 0.10, "boilerplate_similarity": 0.07, "doc_quality_score": 0.90, "assessment_score": 94.0}, 4.70, 0.91, [], "verified"),
            ("ev_05", "usr_maya", "React", "github_analysis", "Accessible Dispatch Console & Charts", "Custom SVG charts with WCAG AA keyboard focus management and Vitest suite.", "https://github.com/cohertia-teams/gridpulse-engine/pull/22", 0, {"commit_count": 24, "lines_changed": 1120, "pr_reviews_given": 6, "test_coverage_pct": 80.0, "burst_commit_ratio": 0.14, "boilerplate_similarity": 0.11, "doc_quality_score": 0.89}, 4.78, 0.92, [], "verified"),
            ("ev_06", "usr_maya", "TypeScript", "github_analysis", "Design System Tokens & Typed State", "Zero-any strict TypeScript component primitives.", "https://github.com/mayachen-ui/a11y-charts", 0, {"commit_count": 18, "lines_changed": 740, "pr_reviews_given": 4, "test_coverage_pct": 79.0, "burst_commit_ratio": 0.12, "boilerplate_similarity": 0.09, "doc_quality_score": 0.86}, 4.65, 0.89, [], "verified"),
            ("ev_07", "usr_tunde", "Product Strategy", "non_coding_artifact", "GridPulse Operator Discovery & Spec", "Synthesized 6 operator interviews into prioritized acceptance criteria & ROI model.", "https://cohertia.app/artifacts/gridpulse-research", 1, {"pr_reviews_given": 4, "doc_quality_score": 0.94, "assessment_score": 91.0}, 4.72, 0.90, [], "verified"),
            ("ev_08", "usr_tunde", "UX Research", "non_coding_artifact", "Clinical & Grid Handoff Usability Study", "Structured usability test plan, task-completion timings, and interactive Figma flows.", "https://cohertia.app/artifacts/tunde-ux-study", 1, {"pr_reviews_given": 3, "doc_quality_score": 0.91}, 4.55, 0.88, [], "verified"),
            ("ev_09", "usr_lucas", "Kubernetes", "github_analysis", "Hardened Multi-Tenant K8s Manifests", "NetworkPolicies, rootless containers, and automated Terraform checks.", "https://github.com/cohertia-teams/aegistrace/tree/main/deploy", 0, {"commit_count": 15, "lines_changed": 620, "pr_reviews_given": 3, "test_coverage_pct": 76.0, "burst_commit_ratio": 0.14, "boilerplate_similarity": 0.12, "doc_quality_score": 0.87}, 4.52, 0.87, [], "verified"),
            ("ev_10", "usr_sofia", "Graph Algorithms", "github_analysis", "Bipartite Team-Grid Matching Solver", "Vectorized SciPy + graph centrality solver with benchmark notebooks.", "https://github.com/sofia-graphml/grid-matcher", 0, {"commit_count": 17, "lines_changed": 790, "pr_reviews_given": 3, "test_coverage_pct": 81.0, "burst_commit_ratio": 0.11, "boilerplate_similarity": 0.08, "doc_quality_score": 0.91}, 4.68, 0.89, [], "verified"),
            ("ev_11", "usr_mateo", "Rust", "github_analysis", "AegisTrace Lock-Free Ring Buffer", "Criterion benchmarks + property-based proptest suite.", "https://github.com/cohertia-teams/aegistrace/pull/9", 0, {"commit_count": 21, "lines_changed": 880, "pr_reviews_given": 4, "test_coverage_pct": 89.0, "burst_commit_ratio": 0.13, "boilerplate_similarity": 0.06, "doc_quality_score": 0.85}, 4.74, 0.92, [], "verified"),
            ("ev_12", "usr_hana", "QA & Reproducibility", "non_coding_artifact", "AegisTrace Reproducibility Matrix & Release Runbook", "Verified clean-room container builds, chaos test checklist, and release signoff.", "https://github.com/cohertia-teams/aegistrace/pull/12", 1, {"pr_reviews_given": 5, "doc_quality_score": 0.95, "assessment_score": 93.0}, 4.78, 0.92, [], "verified"),
            ("ev_13", "usr_amara", "UX Research", "non_coding_artifact", "Rural Clinic Triage Accessibility Audit", "Bilingual low-connectivity usability study and Figma prototype.", "https://cohertia.app/artifacts/carebridge-ux", 1, {"pr_reviews_given": 3, "doc_quality_score": 0.90}, 4.50, 0.86, [], "verified"),
            ("ev_14", "usr_priya", "Python", "github_analysis", "Multilingual Symptom Classifier Pipeline", "Clean scikit-learn/PyTorch baseline with stratified cross-validation.", "https://github.com/cohertia-teams/carebridge-copilot/pull/5", 0, {"commit_count": 14, "lines_changed": 510, "pr_reviews_given": 2, "test_coverage_pct": 74.0, "burst_commit_ratio": 0.18, "boilerplate_similarity": 0.14, "doc_quality_score": 0.82}, 4.18, 0.83, [], "verified"),
            # Flagged anomaly example 1: Commit spam + unsubstantiated expert claim (under human review dispute!)
            ("ev_15", "usr_devon", "React", "github_analysis", "Weekend Starter Template Submission", "92 micro-commits modifying README/whitespace with 68% template boilerplate overlap.", "https://github.com/devon-fast/weekend-mvp", 0, {"commit_count": 92, "lines_changed": 240, "pr_reviews_given": 0, "test_coverage_pct": 12.0, "burst_commit_ratio": 0.82, "boilerplate_similarity": 0.68, "doc_quality_score": 0.35}, 1.45, 0.24, [{"code": "commit_count_inflation", "severity": "high", "detail": "92 commits averaging only 2.6 lines/commit — commit volume does not reflect substantive engineering."}, {"code": "high_boilerplate_or_plagiarism", "severity": "high", "detail": "68% structural overlap with external templates without attribution."}, {"code": "deadline_burst_activity", "severity": "medium", "detail": "82% of changes landed in a single compressed burst window."}], "under_review"),
            ("ev_16", "usr_kenji", "TypeScript", "github_analysis", "CareBridge Interactive Intake Canvas", "Responsive offline-first intake state machine with unit tests.", "https://github.com/cohertia-teams/carebridge-copilot/pull/8", 0, {"commit_count": 18, "lines_changed": 690, "pr_reviews_given": 3, "test_coverage_pct": 77.0, "burst_commit_ratio": 0.16, "boilerplate_similarity": 0.12, "doc_quality_score": 0.84}, 4.42, 0.87, [], "verified"),
        ]

        for ev in evidence_seed:
            conn.execute(
                """
                INSERT INTO skill_evidence (
                    id, user_id, skill_name, source_type, title, description, artifact_url,
                    is_non_coding, metrics_json, quality_score, confidence, anomaly_flags_json, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ev[0], ev[1], ev[2], ev[3], ev[4], ev[5], ev[6], ev[7],
                    jdumps(ev[8]), ev[9], ev[10], jdumps(ev[11]), ev[12], now,
                ),
            )

        # Open Human-Review Dispute on ev_15
        conn.execute(
            """
            INSERT INTO assessment_disputes (id, evidence_id, user_id, reason, supporting_context, status, created_at)
            VALUES (?, 'ev_15', 'usr_devon', ?, ?, 'pending_review', ?)
            """,
            (
                "dsp_01",
                "Template scaffold was auto-generated by Vite CLI before I wrote custom state logic in a separate branch.",
                "Custom interactive logic lives in PR #4 (`feature/offline-sync`, 410 lines with Vitest tests) which wasn't linked initially.",
                now,
            ),
        )

        # Opportunities (Individual & Whole-Team Recruitment)
        opportunities = [
            ("opp_1", "NordicGrid Energy", "Climate AI & Distributed Systems Squad (Whole-Team Contract)", "team_contract", "team", "Stockholm / Remote EU-Global", "remote", 1, 320000, 440000, "USD", ["Python", "PyTorch", "React", "FastAPI", "Product Strategy"], ["SciPy Optimization", "UX Research"], ["backend", "ai_ml", "frontend", "product_design"], 2.0, "Climate Tech", "Engage an established 3-4 person cross-functional team for a 6-month grid optimization pilot with conversion to founding product pod."),
            ("opp_2", "VeriStack AI", "Senior Backend & Evaluation Infrastructure Engineer", "full_time", "individual", "London / Remote", "remote", 1, 115000, 155000, "USD", ["Python", "FastAPI", "Docker"], ["PostgreSQL", "LLM Evaluation"], [], 2.5, "AI Infrastructure", "Own high-throughput evaluation pipelines, trace storage, and reproducible benchmark runners."),
            ("opp_3", "VeriStack AI", "Founding Guardrails & Reliability Pod (Whole-Team Acquisition)", "startup", "both", "Remote (Global)", "remote", 1, 380000, 520000, "USD", ["Rust", "Kubernetes", "Graph Algorithms", "QA & Reproducibility"], ["AppSec Auditing", "PostgreSQL"], ["backend", "devops_security", "ai_ml", "leadership_ops"], 2.0, "AI Infrastructure", "Hire an established systems & reproducibility team to own our deterministic agent guardrail engine."),
            ("opp_4", "MedBridge Health", "Clinical AI Product Designer / UX Researcher", "full_time", "individual", "Toronto / Remote", "hybrid", 1, 85000, 115000, "USD", ["UX Research", "Figma"], ["Healthcare Compliance", "Product Strategy"], [], 1.5, "HealthTech", "Design explainable triage workflows tested directly with rural clinicians."),
            ("opp_5", "SynthLab Research", "Applied NLP & Evaluation Intern (Remote International)", "internship", "individual", "Singapore / Global Remote", "remote", 1, 42000, 58000, "USD", ["Python", "PyTorch"], ["Prompt & Eval Design", "LLM Evaluation"], [], 0.5, "AI Infrastructure", "Work alongside ML researchers on automated hallucination benchmarks and human-in-the-loop grading."),
            ("opp_6", "CanvasFlow Labs", "Staff Frontend & Data Visualization Engineer", "remote", "individual", "Global Remote", "remote", 1, 105000, 140000, "USD", ["React", "TypeScript", "Data Visualization"], ["Design Systems", "WebSockets"], [], 2.5, "Developer Tools", "Lead accessible interactive charts and collaborative canvas rendering."),
            ("opp_7", "PayPulse Global", "Principal AppSec & Cloud Infrastructure Consultant", "freelance", "individual", "Global Remote", "remote", 1, 110000, 150000, "USD", ["Kubernetes", "Terraform", "AppSec Auditing"], ["Go", "Automated Testing"], [], 3.0, "FinTech", "Audit multi-region payment pipelines and harden Kubernetes deployment controls."),
            ("opp_8", "OpenHealth Consortium", "Digital Triage Research Fellowship (Group or Individual)", "research", "both", "Global Remote", "remote", 1, 90000, 140000, "USD", ["Python", "UX Research", "React"], ["Healthcare Compliance", "PyTorch"], ["ai_ml", "frontend", "product_design"], 1.0, "HealthTech", "Publish open reproducible benchmarks and multilingual intake tools for community clinics."),
        ]

        for o in opportunities:
            conn.execute(
                """
                INSERT INTO opportunities (
                    id, org_name, title, opportunity_type, target_mode, location, remote_policy,
                    international_eligible, salary_min, salary_max, currency, required_skills_json,
                    preferred_skills_json, required_team_tracks_json, min_experience_years, domain,
                    description, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)
                """,
                (
                    o[0], o[1], o[2], o[3], o[4], o[5], o[6], o[7], o[8], o[9], o[10],
                    jdumps(o[11]), jdumps(o[12]), jdumps(o[13]), o[14], o[15], o[16], now,
                ),
            )

        # Whole-Team Recruitment Offer (awaiting member consent!)
        conn.execute(
            """
            INSERT INTO team_recruitment_offers (
                id, opportunity_id, org_name, title, engagement_type, team_id,
                compensation, message, status, member_consents_json, created_at
            ) VALUES (?, 'opp_1', 'NordicGrid Energy', '6-Month Microgrid Pilot Team Contract', 'project_contract', 'tm_verigrid',
                      '$380,000 Team Package ($95k/member equiv.)', ?, 'awaiting_member_consent', ?, ?)
            """,
            (
                "off_pilot1",
                "Your GridPulse submission demonstrated 24.1% simulated peak-load shaving with exceptional cross-functional delivery. We want to bring GridPulse Collective onboard as a unified pilot pod.",
                jdumps(
                    {
                        "usr_aarav": {"name": "Aarav Mehta", "decision": "approved"},
                        "usr_elena": {"name": "Elena Rostova", "decision": "approved"},
                        "usr_maya": {"name": "Maya Chen", "decision": "pending"},
                        "usr_tunde": {"name": "Tunde Adeyemi", "decision": "pending"},
                    }
                ),
                now,
            ),
        )

        # Seed audit logs
        conn.execute(
            "INSERT INTO audit_logs VALUES (?, 'system_seed', 'cohertia_core', 'platform', 'Initialized Cohertia ecosystem with verified builders, teams, challenges, and responsible AI controls.', '{}', ?)",
            ("aud_seed1", now),
        )
        conn.execute(
            "INSERT INTO audit_logs VALUES (?, 'anomaly_detected', 'verification_engine', 'ev_15', 'Flagged commit_count_inflation & boilerplate overlap on ev_15; queued for human review (dsp_01).', '{}', ?)",
            ("aud_seed2", now),
        )

        # Recompute every user's verified levels & confidence from seeded evidence
        for u in users:
            recompute_user_profile(conn, u["id"])
