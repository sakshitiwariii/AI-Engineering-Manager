"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams, useRouter } from "next/navigation";
import { DashboardLayout } from "@/components/DashboardLayout";
import { AnalysisProgress } from "@/components/AnalysisProgress";
import { api, AnalysisStatus, GitHubRepoItem, GitHubBranchItem } from "@/lib/api";
import { Github, Upload, Play, ArrowLeft, Search, Star, Lock, Globe, RefreshCw, Sparkles, GitBranch } from "lucide-react";
import Link from "next/link";

const PRESET_REPOS = [
  { name: "fastapi/fastapi", label: "FastAPI" },
  { name: "facebook/react", label: "React" },
  { name: "vercel/next.js", label: "Next.js" },
  { name: "torvalds/linux", label: "Linux Kernel" },
  { name: "pallets/flask", label: "Flask" },
];

export default function ProjectDetailPage() {
  const params = useParams();
  const router = useRouter();
  const projectId = params.id as string;

  const [activeTab, setActiveTab] = useState<"any_github" | "my_repos" | "upload">("any_github");
  
  // Any GitHub Repo State
  const [githubUrl, setGithubUrl] = useState("");
  const [branch, setBranch] = useState("");
  const [branches, setBranches] = useState<GitHubBranchItem[]>([]);
  const [fetchingBranches, setFetchingBranches] = useState(false);

  // My GitHub Repos State
  const [username, setUsername] = useState("");
  const [token, setToken] = useState("");
  const [myRepos, setMyRepos] = useState<GitHubRepoItem[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [fetchingRepos, setFetchingRepos] = useState(false);

  // Upload State
  const [file, setFile] = useState<File | null>(null);

  // Global State
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [analysis, setAnalysis] = useState<AnalysisStatus | null>(null);

  // Load cached github user credentials from localStorage
  useEffect(() => {
    if (typeof window !== "undefined") {
      const savedUser = localStorage.getItem("gh_username") || "";
      const savedToken = localStorage.getItem("gh_token") || "";
      if (savedUser) setUsername(savedUser);
      if (savedToken) setToken(savedToken);
    }
  }, []);

  const pollAnalysis = useCallback(async (analysisId: string) => {
    const result = await api.getAnalysis(analysisId);
    setAnalysis(result);
    if (result.status === "completed") {
      const reports = await api.getReports();
      const match = reports.items.find((r) => r.analysis_result_id === analysisId);
      if (match) router.push(`/reports/${match.id}`);
    } else if (result.status !== "failed") {
      setTimeout(() => pollAnalysis(analysisId), 2000);
    }
  }, [router]);

  const startAnalysisFlow = async (repositoryId: string) => {
    const result = await api.startAnalysis(repositoryId);
    setAnalysis(result);
    pollAnalysis(result.id);
  };

  // Fetch branches when URL changes
  useEffect(() => {
    if (!githubUrl || githubUrl.length < 4) {
      setBranches([]);
      return;
    }
    const timeout = setTimeout(async () => {
      setFetchingBranches(true);
      try {
        const fetched = await api.fetchGithubBranches(githubUrl, token || undefined);
        setBranches(fetched);
      } catch {
        setBranches([]);
      } finally {
        setFetchingBranches(false);
      }
    }, 600);
    return () => clearTimeout(timeout);
  }, [githubUrl, token]);

  const handleFetchMyRepos = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setError("");
    if (!username && !token) {
      setError("Please enter a GitHub username or Personal Access Token");
      return;
    }
    setFetchingRepos(true);
    try {
      if (typeof window !== "undefined") {
        localStorage.setItem("gh_username", username);
        localStorage.setItem("gh_token", token);
      }
      const repos = await api.fetchUserGithubRepos(username || undefined, token || undefined);
      setMyRepos(repos);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch repositories from GitHub");
    } finally {
      setFetchingRepos(false);
    }
  };

  const handleAnalyzeGithubRepo = async (urlToAnalyze: string, branchToUse?: string) => {
    setError("");
    setLoading(true);
    try {
      const repo = await api.addGithubRepo(projectId, urlToAnalyze, branchToUse || undefined);
      await startAnalysisFlow(repo.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start analysis");
    } finally {
      setLoading(false);
    }
  };

  const handleFormGithubSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!githubUrl) return;
    handleAnalyzeGithubRepo(githubUrl, branch);
  };

  const handleUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setError("");
    setLoading(true);
    try {
      const repo = await api.uploadRepo(projectId, file);
      await startAnalysisFlow(repo.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to upload repository");
    } finally {
      setLoading(false);
    }
  };

  const filteredMyRepos = myRepos.filter(
    (repo) =>
      repo.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      repo.full_name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      (repo.description && repo.description.toLowerCase().includes(searchQuery.toLowerCase()))
  );

  return (
    <DashboardLayout>
      <Link
        href="/projects"
        className="mb-4 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-brand-600 dark:text-slate-400 dark:hover:text-brand-400"
      >
        <ArrowLeft className="h-4 w-4" /> Back to Projects
      </Link>

      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Analyze Repository</h1>
        <p className="text-slate-500 dark:text-slate-400">
          Analyze any repository on GitHub (public or private) or import from your GitHub account.
        </p>
      </div>

      {analysis && (
        <div className="mb-6">
          <AnalysisProgress
            progress={analysis.progress}
            status={analysis.status}
            currentStep={analysis.current_step}
          />
          {analysis.error_message && (
            <p className="mt-2 text-sm text-red-600 dark:text-red-400">{analysis.error_message}</p>
          )}
        </div>
      )}

      <div className="card max-w-3xl">
        {/* Navigation Tabs */}
        <div className="mb-6 flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-700">
          <button
            onClick={() => setActiveTab("any_github")}
            className={`flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition ${
              activeTab === "any_github"
                ? "border-brand-600 text-brand-600 dark:border-brand-500 dark:text-brand-400 font-semibold"
                : "border-transparent text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200"
            }`}
          >
            <Sparkles className="h-4 w-4" /> Any GitHub Repo
          </button>

          <button
            onClick={() => setActiveTab("my_repos")}
            className={`flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition ${
              activeTab === "my_repos"
                ? "border-brand-600 text-brand-600 dark:border-brand-500 dark:text-brand-400 font-semibold"
                : "border-transparent text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200"
            }`}
          >
            <Github className="h-4 w-4" /> My GitHub Repos
          </button>

          <button
            onClick={() => setActiveTab("upload")}
            className={`flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition ${
              activeTab === "upload"
                ? "border-brand-600 text-brand-600 dark:border-brand-500 dark:text-brand-400 font-semibold"
                : "border-transparent text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200"
            }`}
          >
            <Upload className="h-4 w-4" /> Upload ZIP
          </button>
        </div>

        {error && (
          <div className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700 dark:bg-red-900/30 dark:text-red-300">
            {error}
          </div>
        )}

        {/* Tab 1: Any GitHub Repo */}
        {activeTab === "any_github" && (
          <div className="space-y-6">
            <form onSubmit={handleFormGithubSubmit} className="space-y-4">
              <div>
                <label className="mb-1 block text-sm font-medium text-slate-700 dark:text-slate-300">
                  GitHub Repository URL or Shorthand
                </label>
                <input
                  className="input"
                  placeholder="https://github.com/owner/repository OR owner/repo (e.g. fastapi/fastapi)"
                  value={githubUrl}
                  onChange={(e) => setGithubUrl(e.target.value)}
                  required
                />
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                  Enter any public or private repository path on GitHub owned by anyone.
                </p>
              </div>

              {/* Presets */}
              <div>
                <span className="mb-1.5 block text-xs font-medium text-slate-500 dark:text-slate-400">
                  Popular Repositories to Try:
                </span>
                <div className="flex flex-wrap gap-2">
                  {PRESET_REPOS.map((preset) => (
                    <button
                      key={preset.name}
                      type="button"
                      onClick={() => {
                        setGithubUrl(preset.name);
                        setBranch("");
                      }}
                      className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 hover:border-brand-500 hover:bg-brand-50 hover:text-brand-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:border-brand-500 dark:hover:bg-brand-900/30 dark:hover:text-brand-400 transition"
                    >
                      <Github className="h-3 w-3" />
                      {preset.label}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="mb-1 block text-sm font-medium text-slate-700 dark:text-slate-300">
                  Branch (optional)
                </label>
                {branches.length > 0 ? (
                  <select
                    className="input"
                    value={branch}
                    onChange={(e) => setBranch(e.target.value)}
                  >
                    <option value="">Default Branch</option>
                    {branches.map((b) => (
                      <option key={b.name} value={b.name}>
                        {b.name}
                      </option>
                    ))}
                  </select>
                ) : (
                  <div className="relative">
                    <input
                      className="input"
                      placeholder="main or master"
                      value={branch}
                      onChange={(e) => setBranch(e.target.value)}
                    />
                    {fetchingBranches && (
                      <div className="absolute right-3 top-2.5 text-xs text-slate-400">
                        Loading branches...
                      </div>
                    )}
                  </div>
                )}
              </div>

              <button
                type="submit"
                className="btn-primary w-full sm:w-auto"
                disabled={loading || !!analysis || !githubUrl}
              >
                <Play className="mr-2 h-4 w-4" />
                {loading ? "Cloning & Analyzing..." : "Start Analysis"}
              </button>
            </form>
          </div>
        )}

        {/* Tab 2: My GitHub Repositories */}
        {activeTab === "my_repos" && (
          <div className="space-y-6">
            <form onSubmit={handleFetchMyRepos} className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-sm font-medium text-slate-700 dark:text-slate-300">
                  GitHub Username
                </label>
                <input
                  className="input"
                  placeholder="e.g. torvalds or your-username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                />
              </div>

              <div>
                <label className="mb-1 block text-sm font-medium text-slate-700 dark:text-slate-300">
                  Personal Access Token (optional for private repos)
                </label>
                <input
                  type="password"
                  className="input"
                  placeholder="ghp_..."
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                />
              </div>

              <div className="sm:col-span-2">
                <button
                  type="submit"
                  className="btn-primary inline-flex items-center gap-2"
                  disabled={fetchingRepos}
                >
                  <RefreshCw className={`h-4 w-4 ${fetchingRepos ? "animate-spin" : ""}`} />
                  {fetchingRepos ? "Fetching Repositories..." : "Fetch Repositories"}
                </button>
              </div>
            </form>

            {myRepos.length > 0 && (
              <div className="space-y-4 border-t border-slate-200 pt-4 dark:border-slate-700">
                <div className="relative">
                  <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                  <input
                    className="input pl-9"
                    placeholder="Search fetched repositories..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                  />
                </div>

                <div className="max-h-96 overflow-y-auto space-y-3 pr-1">
                  {filteredMyRepos.map((repo) => (
                    <div
                      key={repo.id}
                      className="flex flex-col sm:flex-row sm:items-center justify-between p-4 rounded-lg border border-slate-200 bg-white hover:border-brand-500 hover:shadow-sm dark:border-slate-700 dark:bg-slate-800/50 transition gap-4"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-slate-900 dark:text-white">
                            {repo.full_name}
                          </span>
                          {repo.private ? (
                            <span className="inline-flex items-center gap-1 rounded bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800 dark:bg-amber-900/30 dark:text-amber-300">
                              <Lock className="h-3 w-3" /> Private
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600 dark:bg-slate-700 dark:text-slate-300">
                              <Globe className="h-3 w-3" /> Public
                            </span>
                          )}
                        </div>
                        {repo.description && (
                          <p className="text-xs text-slate-500 dark:text-slate-400 line-clamp-2">
                            {repo.description}
                          </p>
                        )}
                        <div className="flex items-center gap-4 text-xs text-slate-400 pt-1">
                          {repo.language && <span>{repo.language}</span>}
                          <span className="flex items-center gap-1">
                            <Star className="h-3 w-3 text-amber-500" /> {repo.stargazers_count}
                          </span>
                          <span className="flex items-center gap-1">
                            <GitBranch className="h-3 w-3 text-slate-400" /> {repo.default_branch}
                          </span>
                        </div>
                      </div>

                      <button
                        onClick={() => handleAnalyzeGithubRepo(repo.html_url, repo.default_branch)}
                        disabled={loading || !!analysis}
                        className="btn-primary text-xs shrink-0 self-start sm:self-center"
                      >
                        <Play className="mr-1 h-3.5 w-3.5" /> Analyze Repo
                      </button>
                    </div>
                  ))}

                  {filteredMyRepos.length === 0 && (
                    <p className="py-8 text-center text-sm text-slate-500 dark:text-slate-400">
                      No repositories match your search filter.
                    </p>
                  )}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Tab 3: Upload ZIP */}
        {activeTab === "upload" && (
          <form onSubmit={handleUploadSubmit} className="space-y-4">
            <div>
              <label className="mb-1 block text-sm font-medium text-slate-700 dark:text-slate-300">
                ZIP Archive
              </label>
              <input
                type="file"
                accept=".zip"
                className="input"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                required
              />
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                Upload a .zip file containing the repository source code.
              </p>
            </div>
            <button
              type="submit"
              className="btn-primary w-full sm:w-auto"
              disabled={loading || !!analysis || !file}
            >
              <Play className="mr-2 h-4 w-4" />
              {loading ? "Uploading & Analyzing..." : "Upload & Analyze"}
            </button>
          </form>
        )}
      </div>
    </DashboardLayout>
  );
}
