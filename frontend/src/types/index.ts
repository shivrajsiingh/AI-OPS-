export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  is_demo: boolean;
  role: string;
  created_at: string;
}

export interface Project {
  id: string;
  org_id: string;
  name: string;
  slug: string;
  environment: string;
  description: string;
  repo_url: string;
  is_demo: boolean;
  created_at: string;
}

export interface AgentStep {
  id: string;
  step_order: number;
  agent_name: string;
  tool_name: string;
  action: string;
  reason: string;
  status: "pending" | "running" | "completed" | "failed";
  result_json: Record<string, any>;
  error_message: string;
  started_at: string;
  completed_at: string | null;
}

export interface AgentTask {
  id: string;
  org_id: string;
  project_id: string;
  prompt: string;
  status: string;
  selected_agents_json: string[];
  plan_json: Array<{ agent: string; tool: string; action: string; reason: string }>;
  report_json: {
    problem_summary?: string;
    root_cause?: string;
    supporting_evidence?: string[];
    affected_services?: string[];
    relevant_logs?: Array<Record<string, any>>;
    relevant_metrics?: Array<Record<string, any>>;
    relevant_traces?: Array<Record<string, any>>;
    operational_memory_matches?: Array<Record<string, any>>;
    recommended_solution?: string;
    remediation_explanation?: string;
    follow_up_questions?: string[];
    risk_assessment?: string;
    verification_status?: string;
    confidence_score?: number;
    llm_provider?: string;
    llm_model?: string;
    fallback_used?: boolean;
    fallback_reason?: string | null;
    ai_error_category?: string | null;
    remaining_uncertainties?: string[];
    agents_invoked?: string[];
  };
  confidence_score: number;
  is_demo: boolean;
  created_at: string;
  completed_at: string | null;
  steps: AgentStep[];
}

export type NavSection =
  | "command-center"
  | "agent-workspace"
  | "infrastructure"
  | "observability"
  | "incidents"
  | "deployments"
  | "security"
  | "sre"
  | "remediation"
  | "analytics"
  | "memory"
  | "integrations"
  | "audit"
  | "settings";
