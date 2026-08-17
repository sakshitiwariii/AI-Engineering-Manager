const rawApiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
export const API_URL = rawApiUrl.endsWith("/api/v1")
  ? rawApiUrl
  : rawApiUrl.endsWith("/")
  ? `${rawApiUrl}api/v1`
  : `${rawApiUrl}/api/v1`;

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface Project {
  id: string;
  name: string;
  description: string | null;
  created_at: string;
  updated_at: string;
}

export interface GitHubRepoItem {
  id: number;
  name: string;
  full_name: string;
  html_url: string;
  description: string | null;
  stargazers_count: number;
  language: string | null;
  default_branch: string;
  private: boolean;
  updated_at: string | null;
}

export interface GitHubBranchItem {
  name: string;
  is_default: boolean;
}

export interface Repository {
  id: string;
  project_id: string;
  source_type: "github" | "upload";
  source_url: string | null;
  local_path: string;
  branch: string | null;
  created_at: string;
}

export interface AnalysisStatus {
  id: string;
  repository_id: string;
  status: string;
  progress: number;
  current_step: string | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface ReportSummary {
  id: string;
  project_id: string;
  analysis_result_id: string;
  title: string;
  overall_score: number;
  summary: string;
  created_at: string;
}

export interface ReportDetail extends ReportSummary {
  report_data: Record<string, unknown>;
}

class ApiClient {
  private token: string | null = null;

  setToken(token: string | null) {
    this.token = token;
    if (typeof window !== "undefined") {
      if (token) localStorage.setItem("token", token);
      else localStorage.removeItem("token");
    }
  }

  getToken(): string | null {
    if (this.token) return this.token;
    if (typeof window !== "undefined") {
      this.token = localStorage.getItem("token");
    }
    return this.token;
  }

  private async request<T>(path: string, options: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = {
      ...(options.headers as Record<string, string>),
    };
    const token = this.getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
    if (!(options.body instanceof FormData)) {
      headers["Content-Type"] = headers["Content-Type"] || "application/json";
    }

    const response = await fetch(`${API_URL}${path}`, { ...options, headers });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ error: "Request failed" }));
      throw new Error(error.error || error.detail || "Request failed");
    }
    if (response.status === 204) return undefined as T;
    return response.json();
  }

  register(email: string, password: string, full_name: string) {
    return this.request<User>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password, full_name }),
    });
  }

  login(email: string, password: string) {
    return this.request<{ access_token: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  }

  me() {
    return this.request<User>("/auth/me");
  }

  getProjects() {
    return this.request<{ items: Project[]; total: number }>("/projects");
  }

  createProject(name: string, description?: string) {
    return this.request<Project>("/projects", {
      method: "POST",
      body: JSON.stringify({ name, description }),
    });
  }

  addGithubRepo(project_id: string, github_url: string, branch?: string) {
    return this.request<Repository>("/repositories/github", {
      method: "POST",
      body: JSON.stringify({ project_id, github_url, branch }),
    });
  }

  fetchUserGithubRepos(username?: string, token?: string) {
    const params = new URLSearchParams();
    if (username) params.append("username", username);
    if (token) params.append("token", token);
    const query = params.toString() ? `?${params.toString()}` : "";
    return this.request<GitHubRepoItem[]>(`/repositories/github/user-repos${query}`);
  }

  fetchGithubBranches(githubUrl: string, token?: string) {
    const params = new URLSearchParams({ github_url: githubUrl });
    if (token) params.append("token", token);
    return this.request<GitHubBranchItem[]>(`/repositories/github/branches?${params.toString()}`);
  }

  uploadRepo(project_id: string, file: File) {
    const form = new FormData();
    form.append("project_id", project_id);
    form.append("file", file);
    return this.request<Repository>("/repositories/upload", {
      method: "POST",
      body: form,
    });
  }

  startAnalysis(repository_id: string) {
    return this.request<AnalysisStatus>("/analysis/start", {
      method: "POST",
      body: JSON.stringify({ repository_id }),
    });
  }

  getAnalysis(id: string) {
    return this.request<AnalysisStatus>(`/analysis/${id}`);
  }

  getReports() {
    return this.request<{ items: ReportSummary[]; total: number }>("/reports");
  }

  getReport(id: string) {
    return this.request<ReportDetail>(`/reports/${id}`);
  }

  deleteReport(id: string) {
    return this.request<void>(`/reports/${id}`, { method: "DELETE" });
  }

  getReportPdfUrl(id: string) {
    return `${API_URL}/reports/${id}/pdf`;
  }

  getReportJsonUrl(id: string) {
    return `${API_URL}/reports/${id}/json`;
  }
}

export const api = new ApiClient();
