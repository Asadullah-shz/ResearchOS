import { useEffect, useMemo, useState, type FormEvent } from "react";

const API_BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000/api/v1").replace(/\/$/, "");
type Project = { id: string; name: string; research_question?: string };
type Candidate = { provider: "crossref" | "openalex" | "arxiv" | "europe_pmc"; provider_id: string; title: string; authors: string[]; abstract?: string; source_url?: string; doi?: string; year?: number; relevance_score: number; screening_rationale: string };
type SavedPaper = { id: string; title: string; authors: string[]; year?: number; doi?: string };
type Dataset = { id: string; dataset_group_id: string; version: number; sha256: string; parent_dataset_id?: string | null; source_url?: string | null; license?: string | null; filename: string; row_count: number; column_count: number; column_schema: { columns: { name: string; inferred_type: string; missing_count: number }[] } };
type Manuscript = { id: string; title: string; version: number; sections: { heading: string; body: string; order: number; citations: string[] }[] };
type EvidenceChunk = { id: string; filename: string; page_number: number; content: string; relevance_score: number };
type DatasetReport = { id: string; result: Record<string, any>; status: string };
type Experiment = { id: string; dataset_id: string; config: Record<string, any>; config_sha256: string; status: string };
type EvidenceCandidate = { chunk_id: string; filename: string; page_number: number; text: string; candidate_categories: string[]; status: string };
type ResearchPlan = { id: string; project_id: string; version: number; status: "draft" | "awaiting_approval" | "approved" | "changes_requested"; content: { title: string; research_question: string; objectives: string[]; hypotheses: string[]; methodology: string; inclusion_criteria: string[]; exclusion_criteria: string[]; planned_outputs: string[]; assumptions: string[] }; content_sha256: string; created_at: string };
type Approval = { id: string; milestone: string; artifact_type: string; artifact_id: string; artifact_version: number; artifact_sha256: string; status: string; summary: string; rationale: string; created_at: string };
type ResearchWorkflow = { id: string; plan_id: string; plan_version: number; workflow_type: string; query: string; provider: string; status: string; current_stage: string; progress: number; attempt: number; max_attempts: number; last_error: string; result: { summary?: Record<string, unknown>; candidates?: Candidate[] }; created_at: string; updated_at: string };
type WorkflowEvent = { id: string; event_type: string; stage: string; payload: Record<string, unknown>; created_at: string };
type LiteratureCandidate = { id: string; provider: string; provider_id: string; doi?: string; title: string; relevance_score: number; screening_status: "awaiting_researcher_screening" | "included" | "excluded" | "uncertain"; rationale: string; metadata: Candidate };

async function api<T>(path: string, token: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", "Bearer " + token);
  if (options.body && !(options.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const response = await fetch(API_BASE + path, { ...options, headers });
  if (!response.ok) {
    let message = response.status + " " + response.statusText;
    try {
      const payload = await response.json();
      message = typeof payload.detail === "string" ? payload.detail : JSON.stringify(payload.detail ?? payload);
    } catch { /* Keep the HTTP status. */ }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

export default function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem("researchos_token") || "");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [projectName, setProjectName] = useState("");
  const [question, setQuestion] = useState("");
  const [tab, setTab] = useState("Overview");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [synthesisWarnings, setSynthesisWarnings] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [reviewQuery, setReviewQuery] = useState("");
  const [literatureProvider, setLiteratureProvider] = useState("crossref");
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [paperQuery, setPaperQuery] = useState("");
  const [papers, setPapers] = useState<Array<{ title: string; authors: string[]; year?: number; doi?: string }>>([]);
  const [savedPapers, setSavedPapers] = useState<SavedPaper[]>([]);
  const [selectedCitationIds, setSelectedCitationIds] = useState<string[]>([]);
  const [integrity, setIntegrity] = useState<{ valid: boolean; unknown_citation_ids: string[]; uncited_content_sections: string[] } | null>(null);
  const [readiness, setReadiness] = useState<Record<string, any> | null>(null);
  const [pdf, setPdf] = useState<File | null>(null);
  const [evidenceQuery, setEvidenceQuery] = useState("");
  const [evidenceResults, setEvidenceResults] = useState<EvidenceChunk[]>([]);
  const [claimText, setClaimText] = useState("");
  const [claimId, setClaimId] = useState("");
  const [csv, setCsv] = useState<File | null>(null);
  const [datasetSourceUrl, setDatasetSourceUrl] = useState("");
  const [datasetLicense, setDatasetLicense] = useState("");
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [datasetValidation, setDatasetValidation] = useState<DatasetReport | null>(null);
  const [splitManifest, setSplitManifest] = useState<DatasetReport | null>(null);
  const [experiments, setExperiments] = useState<Experiment[]>([]);
  const [experimentRuns, setExperimentRuns] = useState<Record<string, any> | null>(null);
  const [experimentName, setExperimentName] = useState("Baseline experiment");
  const [experimentType, setExperimentType] = useState("classification_baseline");
  const [splitStrategy, setSplitStrategy] = useState("stratified");
  const [splitGroupColumn, setSplitGroupColumn] = useState("");
  const [splitTimeColumn, setSplitTimeColumn] = useState("");
  const [targetColumn, setTargetColumn] = useState("");
  const [featureColumns, setFeatureColumns] = useState("");
  const [outcomeColumn, setOutcomeColumn] = useState("");
  const [groupColumn, setGroupColumn] = useState("");
  const [firstColumn, setFirstColumn] = useState("");
  const [secondColumn, setSecondColumn] = useState("");
  const [uploadedDocumentId, setUploadedDocumentId] = useState("");
  const [evidenceCandidates, setEvidenceCandidates] = useState<EvidenceCandidate[]>([]);
  const [sourceQuality, setSourceQuality] = useState<Record<string, any> | null>(null);
  const [eda, setEda] = useState<Record<string, unknown> | null>(null);
  const [manuscript, setManuscript] = useState<Manuscript | null>(null);
  const [manuscriptTitle, setManuscriptTitle] = useState("Untitled research manuscript");
  const [heading, setHeading] = useState("Introduction");
  const [body, setBody] = useState("");
  const [sectionOrder, setSectionOrder] = useState(1);
  const [templateId, setTemplateId] = useState("ieee_conference_v1");
  const [researchPlan, setResearchPlan] = useState<ResearchPlan | null>(null);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [workflows, setWorkflows] = useState<ResearchWorkflow[]>([]);
  const [selectedWorkflow, setSelectedWorkflow] = useState<ResearchWorkflow | null>(null);
  const [workflowEvents, setWorkflowEvents] = useState<WorkflowEvent[]>([]);
  const [workflowCandidates, setWorkflowCandidates] = useState<LiteratureCandidate[]>([]);
  const [workflowQuery, setWorkflowQuery] = useState("");
  const [planTitle, setPlanTitle] = useState("Research protocol");
  const [planObjectives, setPlanObjectives] = useState("Identify the main research approaches\nCompare reported evaluation results\nIdentify limitations and research gaps");
  const [planHypotheses, setPlanHypotheses] = useState("");
  const [planMethodology, setPlanMethodology] = useState("Conduct a structured literature review using documented search queries and screening criteria. Extract methods, datasets, evaluation metrics and limitations. Synthesize only claims supported by inspected source passages.");
  const selectedProject = useMemo(() => projects.find((item) => item.id === projectId), [projects, projectId]);

  async function loadProjects(currentToken: string) {
    const result = await api<Project[]>("/projects", currentToken);
    setProjects(result);
    if (!projectId && result.length) setProjectId(result[0].id);
  }

  useEffect(() => {
    if (!token) return;
    loadProjects(token).catch((reason: Error) => {
      setError(reason.message);
      setToken("");
      sessionStorage.removeItem("researchos_token");
    });
    // Authentication changes trigger a project refresh.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  useEffect(() => {
    setSavedPapers([]);
    setDataset(null);
    setDatasets([]);
    setDatasetValidation(null);
    setSplitManifest(null);
    setEda(null);
    setExperiments([]);
    setExperimentRuns(null);
    setResearchPlan(null);
    setApprovals([]);
    setWorkflows([]);
    setSelectedWorkflow(null);
    setWorkflowEvents([]);
    setWorkflowCandidates([]);
    setManuscript(null);
    setIntegrity(null);
    setSynthesisWarnings([]);
    if (!token || !projectId) return;
    let active = true;
    api<SavedPaper[]>("/projects/" + projectId + "/papers", token)
      .then((items) => { if (active) setSavedPapers(items); })
      .catch((reason: Error) => { if (active) setError(reason.message); });
    api<ResearchPlan[]>("/projects/" + projectId + "/research-plans", token)
      .then((items) => { if (active) setResearchPlan(items[0] || null); })
      .catch((reason: Error) => { if (active) setError(reason.message); });
    api<Approval[]>("/projects/" + projectId + "/approvals", token)
      .then((items) => { if (active) setApprovals(items); })
      .catch((reason: Error) => { if (active) setError(reason.message); });
    api<Dataset[]>("/projects/" + projectId + "/datasets", token)
      .then((items) => { if (active) { setDatasets(items); setDataset((current) => current && items.some((item) => item.id === current.id) ? current : items[0] || null); } })
      .catch((reason: Error) => { if (active) setError(reason.message); });
    api<Experiment[]>("/projects/" + projectId + "/experiments", token)
      .then((items) => { if (active) setExperiments(items); })
      .catch((reason: Error) => { if (active) setError(reason.message); });
    api<ResearchWorkflow[]>("/projects/" + projectId + "/research-workflows", token)
      .then(async (items) => {
        if (!active) return;
        setWorkflows(items);
        const latest = items[0] || null;
        setSelectedWorkflow(latest);
        if (latest) {
          const [events, candidates] = await Promise.all([
            api<WorkflowEvent[]>("/projects/" + projectId + "/research-workflows/" + latest.id + "/events", token),
            api<LiteratureCandidate[]>("/projects/" + projectId + "/research-workflows/" + latest.id + "/candidates", token),
          ]);
          if (active) { setWorkflowEvents(events); setWorkflowCandidates(candidates); }
        } else {
          setWorkflowEvents([]);
          setWorkflowCandidates([]);
        }
      })
      .catch((reason: Error) => { if (active) setError(reason.message); });
    api<Manuscript[]>("/projects/" + projectId + "/manuscripts", token)
      .then((items) => {
        if (!active) return;
        const latest = items[0] || null;
        setManuscript(latest);
        setIntegrity(null);
        if (latest) {
          setManuscriptTitle(latest.title);
          const firstSection = latest.sections[0];
          if (firstSection) {
            setHeading(firstSection.heading);
            setBody(firstSection.body);
            setSectionOrder(firstSection.order);
            setSelectedCitationIds(firstSection.citations || []);
          }
        } else {
          setManuscriptTitle("Untitled research manuscript");
          setHeading("Abstract");
          setBody("");
          setSectionOrder(1);
          setSelectedCitationIds([]);
        }
      })
      .catch((reason: Error) => { if (active) setError(reason.message); });
    return () => { active = false; };
  }, [token, projectId]);

  useEffect(() => {
    if (!token || !projectId || !selectedWorkflow || !["queued", "running"].includes(selectedWorkflow.status)) return;
    const interval = window.setInterval(() => {
      refreshWorkflows().catch((reason: Error) => setError(reason.message));
    }, 3000);
    return () => window.clearInterval(interval);
  }, [token, projectId, selectedWorkflow?.id, selectedWorkflow?.status]);

  useEffect(() => {
    if (!token || !projectId || !dataset) return;
    let active = true;
    api<DatasetReport[]>("/projects/" + projectId + "/datasets/" + dataset.id + "/analysis", token)
      .then((items) => {
        if (!active) return;
        const split = items.find((item) => item.result.report_type === "dataset_split");
        setSplitManifest(split || null);
        const validation = items.find((item) => item.result.report_type === "dataset_integrity");
        setDatasetValidation(validation || null);
      })
      .catch((reason: Error) => { if (active) setError(reason.message); });
    return () => { active = false; };
  }, [token, projectId, dataset?.id]);

  async function authenticate(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      if (authMode === "register") {
        await api("/auth/register", "", { method: "POST", body: JSON.stringify({ email, password }) });
      }
      const result = await api<{ access_token: string }>("/auth/login", "", {
        method: "POST", body: JSON.stringify({ email, password }),
      });
      sessionStorage.setItem("researchos_token", result.access_token);
      setToken(result.access_token);
      setNotice("Signed in successfully.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Authentication failed"); }
    finally { setBusy(false); }
  }

  async function createProject(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const project = await api<Project>("/projects", token, {
        method: "POST", body: JSON.stringify({ name: projectName, research_question: question }),
      });
      await loadProjects(token); setProjectId(project.id); setProjectName(""); setQuestion("");
      setNotice("Research project created.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not create project"); }
    finally { setBusy(false); }
  }

  async function createResearchPlan(event: FormEvent) {
    event.preventDefault(); if (!projectId) return; setBusy(true); setError("");
    try {
      const payload = {
        title: planTitle,
        research_question: selectedProject?.research_question || question || "Define the research question in the project overview.",
        objectives: planObjectives.split(/\r?\n/).map((item) => item.trim()).filter(Boolean),
        hypotheses: planHypotheses.split(/\r?\n/).map((item) => item.trim()).filter(Boolean),
        methodology: planMethodology,
        inclusion_criteria: ["Relevant to the stated research question", "Provides identifiable methods or evidence"],
        exclusion_criteria: ["Duplicate records", "Insufficient bibliographic or methodological information"],
        planned_outputs: ["Screened evidence matrix", "Reproducible analysis report", "Academic manuscript"],
        assumptions: ["All extracted statements remain provisional until checked against original sources."],
      };
      const result = await api<ResearchPlan>("/projects/" + projectId + "/research-plans", token, { method: "POST", body: JSON.stringify(payload) });
      setResearchPlan(result); setNotice("Research protocol saved as version " + result.version + ". Request owner approval before proceeding.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not save research protocol"); }
    finally { setBusy(false); }
  }

  async function requestProtocolApproval() {
    if (!researchPlan) return; setBusy(true); setError("");
    try {
      const result = await api<Approval>("/projects/" + projectId + "/approvals", token, {
        method: "POST",
        body: JSON.stringify({
          milestone: "protocol", artifact_type: "research_plan", artifact_id: researchPlan.id,
          artifact_version: researchPlan.version, artifact_sha256: researchPlan.content_sha256,
          summary: "Review and approve the research question, objectives, hypotheses, inclusion criteria and methodology before evidence collection.",
        }),
      });
      setApprovals((items) => [result, ...items]);
      setResearchPlan((plan) => plan ? { ...plan, status: "awaiting_approval" } : plan);
      setNotice("Protocol approval requested. Only the project owner can approve this milestone.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not request approval"); }
    finally { setBusy(false); }
  }

  async function decideProtocolApproval(approvalId: string, decision: "approved" | "changes_requested" | "rejected") {
    setBusy(true); setError("");
    try {
      const result = await api<Approval>("/projects/" + projectId + "/approvals/" + approvalId + "/decision", token, {
        method: "POST", body: JSON.stringify({ decision, rationale: decision === "approved" ? "Research protocol reviewed and approved by the project owner." : "Research protocol requires researcher revision before proceeding." }),
      });
      setApprovals((items) => items.map((item) => item.id === approvalId ? result : item));
      if (researchPlan && result.artifact_id === researchPlan.id) {
        setResearchPlan({ ...researchPlan, status: decision === "approved" ? "approved" : decision === "changes_requested" ? "changes_requested" : "draft" });
      }
      setNotice("Milestone decision recorded: " + decision.replace("_", " ") + ".");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not record approval decision"); }
    finally { setBusy(false); }
  }

  async function refreshWorkflows() {
    const items = await api<ResearchWorkflow[]>("/projects/" + projectId + "/research-workflows", token);
    setWorkflows(items);
    if (selectedWorkflow) {
      const latest = items.find((item) => item.id === selectedWorkflow.id);
      if (latest) {
        setSelectedWorkflow(latest);
        const [events, candidates] = await Promise.all([
          api<WorkflowEvent[]>("/projects/" + projectId + "/research-workflows/" + latest.id + "/events", token),
          api<LiteratureCandidate[]>("/projects/" + projectId + "/research-workflows/" + latest.id + "/candidates", token),
        ]);
        setWorkflowEvents(events);
        setWorkflowCandidates(candidates);
      }
    }
  }

  async function startResearchWorkflow() {
    if (!researchPlan || researchPlan.status !== "approved") return;
    setBusy(true); setError("");
    try {
      const result = await api<ResearchWorkflow>("/projects/" + projectId + "/research-workflows", token, {
        method: "POST",
        body: JSON.stringify({ plan_id: researchPlan.id, plan_version: researchPlan.version, query: workflowQuery, provider: "crossref" }),
      });
      setSelectedWorkflow(result);
      setWorkflowEvents([]);
      setWorkflowCandidates([]);
      setWorkflows((items) => [result, ...items]);
      setNotice("Durable research workflow queued. The background worker will process it independently of this browser session.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not queue research workflow"); }
    finally { setBusy(false); }
  }

  async function openWorkflow(item: ResearchWorkflow) {
    setSelectedWorkflow(item);
    try {
      const events = await api<WorkflowEvent[]>("/projects/" + projectId + "/research-workflows/" + item.id + "/events", token);
      const candidates = await api<LiteratureCandidate[]>("/projects/" + projectId + "/research-workflows/" + item.id + "/candidates", token);
      setWorkflowEvents(events);
      setWorkflowCandidates(candidates);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not load workflow events"); }
  }

  async function decideWorkflow(id: string, decision: "approved" | "changes_requested" | "rejected") {
    setBusy(true); setError("");
    try {
      await api<ResearchWorkflow>("/projects/" + projectId + "/research-workflows/" + id + "/decision", token, {
        method: "POST",
        body: JSON.stringify({ decision, rationale: decision === "approved" ? "Literature discovery reviewed by the project owner." : "Researcher requested changes or rejected the candidate set." }),
      });
      await refreshWorkflows();
      const events = await api<WorkflowEvent[]>("/projects/" + projectId + "/research-workflows/" + id + "/events", token);
      const candidates = await api<LiteratureCandidate[]>("/projects/" + projectId + "/research-workflows/" + id + "/candidates", token);
      setWorkflowEvents(events);
      setWorkflowCandidates(candidates);
      setNotice("Workflow milestone decision recorded: " + decision.replace("_", " ") + ".");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not decide workflow milestone"); }
    finally { setBusy(false); }
  }

  async function screenLiteratureCandidate(candidateId: string, decision: "included" | "excluded" | "uncertain") {
    if (!selectedWorkflow) return;
    setBusy(true); setError("");
    try {
      const result = await api<LiteratureCandidate>("/projects/" + projectId + "/research-workflows/" + selectedWorkflow.id + "/candidates/" + candidateId + "/decision", token, {
        method: "POST",
        body: JSON.stringify({ decision, rationale: decision === "included" ? "Meets the protocol's initial title/abstract screening criteria; verify full text before final synthesis." : decision === "excluded" ? "Does not meet the protocol's inclusion criteria after researcher screening." : "Insufficient information; retrieve and inspect the full text before deciding." }),
      });
      setWorkflowCandidates((items) => items.map((item) => item.id === candidateId ? result : item));
      const events = await api<WorkflowEvent[]>("/projects/" + projectId + "/research-workflows/" + selectedWorkflow.id + "/events", token);
      setWorkflowEvents(events);
      setNotice("Literature candidate marked " + decision + ".");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not screen literature candidate"); }
    finally { setBusy(false); }
  }

  async function cancelWorkflow(id: string) {
    setBusy(true); setError("");
    try {
      await api<ResearchWorkflow>("/projects/" + projectId + "/research-workflows/" + id + "/cancel", token, { method: "POST" });
      await refreshWorkflows();
      setNotice("Workflow cancellation recorded.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not cancel workflow"); }
    finally { setBusy(false); }
  }

  async function retryWorkflow(id: string) {
    setBusy(true); setError("");
    try {
      const result = await api<ResearchWorkflow>("/projects/" + projectId + "/research-workflows/" + id + "/retry", token, { method: "POST" });
      setSelectedWorkflow(result);
      await refreshWorkflows();
      setNotice("Failed workflow requeued.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not retry workflow"); }
    finally { setBusy(false); }
  }

  async function runReview(event: FormEvent) {
    event.preventDefault(); if (!projectId) return; setBusy(true); setError("");
    try {
      const result = await api<{ candidates: Candidate[] }>("/projects/" + projectId + "/literature/reviews", token, {
        method: "POST", body: JSON.stringify({ query: reviewQuery, provider: literatureProvider, per_page: 20 }),
      });
      setCandidates(result.candidates);
      setNotice("Literature discovery completed. Screen every candidate before inclusion.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Literature workflow failed"); }
    finally { setBusy(false); }
  }

  async function saveCandidate(candidate: Candidate) {
    try {
      await api("/projects/" + projectId + "/papers/import", token, {
        method: "POST",
        body: JSON.stringify({
          provider: candidate.provider,
          provider_id: candidate.provider_id,
          title: candidate.title,
          authors: candidate.authors || [],
          year: candidate.year,
          doi: candidate.doi,
          abstract: candidate.abstract || "",
          source_url: candidate.source_url,
        }),
      });
      setNotice("Candidate paper saved to the project library.");
      api<SavedPaper[]>("/projects/" + projectId + "/papers", token).then(setSavedPapers).catch(() => {});
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not save candidate"); }
  }

  async function searchPapers(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const result = await api<Array<{ title: string; authors: string[]; year?: number; doi?: string }>>(
        "/search/papers?q=" + encodeURIComponent(paperQuery) + "&source=crossref&per_page=10", token,
      );
      setPapers(result);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Academic search failed"); }
    finally { setBusy(false); }
  }

  async function savePaper(paper: { title: string; authors: string[]; year?: number; doi?: string }) {
    try {
      await api("/projects/" + projectId + "/papers/import", token, {
        method: "POST", body: JSON.stringify({ provider: "crossref", provider_id: paper.doi || paper.title, ...paper }),
      });
      setNotice("Paper saved to project library.");
      api<SavedPaper[]>("/projects/" + projectId + "/papers", token).then(setSavedPapers).catch(() => {});
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not save paper"); }
  }

  async function searchEvidence(event: FormEvent) {
    event.preventDefault(); if (!projectId) return; setBusy(true); setError("");
    try {
      const result = await api<EvidenceChunk[]>("/projects/" + projectId + "/evidence/search?q=" + encodeURIComponent(evidenceQuery), token);
      setEvidenceResults(result);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Evidence search failed"); }
    finally { setBusy(false); }
  }

  async function createClaim(event: FormEvent) {
    event.preventDefault(); if (!projectId) return; setBusy(true); setError("");
    try {
      const result = await api<{ id: string }>("/projects/" + projectId + "/claims", token, {
        method: "POST", body: JSON.stringify({ claim_text: claimText, claim_type: "finding", confidence: "unassessed" }),
      });
      setClaimId(result.id); setNotice("Research claim created. Link source passages below.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not create claim"); }
    finally { setBusy(false); }
  }

  async function linkEvidence(chunk: EvidenceChunk) {
    if (!claimId) { setError("Create a research claim before linking evidence."); return; }
    setBusy(true); setError("");
    try {
      await api("/projects/" + projectId + "/claims/" + claimId + "/evidence", token, {
        method: "POST", body: JSON.stringify({ chunk_id: chunk.id, relation: "supports", assessment: "candidate", rationale: "Candidate source passage; researcher review required." }),
      });
      setNotice("Evidence passage linked to the claim as an unreviewed candidate.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not link evidence"); }
    finally { setBusy(false); }
  }

  async function uploadPdf(event: FormEvent) {
    event.preventDefault(); if (!pdf) return;
    const form = new FormData(); form.append("file", pdf); setBusy(true); setError("");
    try {
      const result = await api<{ id: string; filename: string; text_chunks: number }>("/projects/" + projectId + "/papers/upload", token, { method: "POST", body: form });
      setNotice("Indexed " + result.filename + ": " + result.text_chunks + " evidence chunks."); setUploadedDocumentId(result.id); setEvidenceCandidates([]); setPdf(null);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "PDF upload failed"); }
    finally { setBusy(false); }
  }

  async function uploadCsv(event: FormEvent) {
    event.preventDefault(); if (!csv) return;
    const form = new FormData(); form.append("file", csv); form.append("source_url", datasetSourceUrl); form.append("license", datasetLicense); setBusy(true); setError("");
    try {
      const result = await api<Dataset>("/projects/" + projectId + "/datasets/upload", token, { method: "POST", body: form });
      setDataset(result); setDatasets((current) => [result, ...current.filter((item) => item.id !== result.id)]); setEda(null); setNotice("Registered " + result.filename + " with " + result.row_count + " rows.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Dataset upload failed"); }
    finally { setBusy(false); }
  }

  async function analyzeCsv() {
    if (!dataset) return; setBusy(true); setError("");
    try {
      const result = await api<{ result: Record<string, unknown> }>("/projects/" + projectId + "/datasets/" + dataset.id + "/analysis", token, {
        method: "POST", body: JSON.stringify({ max_rows: 100000 }),
      });
      setEda(result.result); setNotice("Descriptive analysis saved.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Dataset analysis failed"); }
    finally { setBusy(false); }
  }

  async function validateSelectedDataset() {
    if (!dataset) return;
    setBusy(true); setError("");
    try {
      const report = await api<DatasetReport>("/projects/" + projectId + "/datasets/" + dataset.id + "/validation", token, {
        method: "POST", body: JSON.stringify({ max_rows: 100000, target_column: targetColumn || null }),
      });
      setDatasetValidation(report); setNotice("Dataset integrity report saved.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Dataset validation failed"); }
    finally { setBusy(false); }
  }

  async function createSplitManifest() {
    if (!dataset) return;
    setBusy(true); setError("");
    try {
      const report = await api<DatasetReport>("/projects/" + projectId + "/datasets/" + dataset.id + "/splits", token, {
        method: "POST", body: JSON.stringify({
          seed: 42, train_fraction: 0.7, validation_fraction: 0.15, test_fraction: 0.15,
          strategy: splitStrategy, target_column: targetColumn || null,
          group_column: splitGroupColumn || null, time_column: splitTimeColumn || null,
          feature_columns: featureColumns.split(",").map((item) => item.trim()).filter(Boolean),
        }),
      });
      setSplitManifest(report); setNotice("Deterministic split manifest created. Request owner approval before using it.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Dataset split failed"); }
    finally { setBusy(false); }
  }

  async function requestArtifactApproval(artifactType: string, artifactId: string, version: number, digest: string, milestone: string, summary: string) {
    const result = await api<Approval>("/projects/" + projectId + "/approvals", token, {
      method: "POST", body: JSON.stringify({
        milestone, artifact_type: artifactType, artifact_id: artifactId,
        artifact_version: version, artifact_sha256: digest, summary,
      }),
    });
    setApprovals((current) => [result, ...current]);
    return result;
  }

  async function requestDatasetApproval() {
    if (!dataset) return;
    setBusy(true); setError("");
    try {
      await requestArtifactApproval("dataset", dataset.id, dataset.version, (dataset as any).sha256, "dataset_methods",
        "Review dataset source, license, schema, integrity report and intended use.");
      setNotice("Dataset approval requested from the project owner.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not request dataset approval"); }
    finally { setBusy(false); }
  }

  async function requestSplitApproval() {
    if (!splitManifest) return;
    setBusy(true); setError("");
    try {
      await requestArtifactApproval("analysis", splitManifest.id, 1, String(splitManifest.result.split_sha256), "dataset_methods",
        "Review the exact train, validation and test split manifest, target and feature definitions.");
      setNotice("Split approval requested from the project owner.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not request split approval"); }
    finally { setBusy(false); }
  }

  async function createExperimentPlan() {
    if (!dataset) return;
    setBusy(true); setError("");
    try {
      const created = await api<Experiment>("/projects/" + projectId + "/experiments", token, {
        method: "POST", body: JSON.stringify({
          name: experimentName, dataset_id: dataset.id, research_plan_id: researchPlan?.id, research_plan_version: researchPlan?.version, experiment_type: experimentType,
          outcome_column: outcomeColumn || null, group_column: groupColumn || null,
          first_column: firstColumn || null, second_column: secondColumn || null,
          target_column: targetColumn || null,
          feature_columns: featureColumns.split(",").map((item) => item.trim()).filter(Boolean),
          split_sha256: splitManifest?.result.split_sha256 || null, seed: 42,
          parameters: { alpha: 0.05 },
        }),
      });
      setExperiments((current) => [created, ...current]);
      await requestArtifactApproval("experiment", created.id, 1, created.config_sha256, "experiment_execution",
        "Approve this exact experiment configuration, dataset version, statistical method and split before execution.");
      setNotice("Experiment plan created. Owner approval is required before execution.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Experiment planning failed"); }
    finally { setBusy(false); }
  }

  async function approveMilestone(approvalId: string) {
    setBusy(true); setError("");
    try {
      const result = await api<Approval>("/projects/" + projectId + "/approvals/" + approvalId + "/decision", token, {
        method: "POST", body: JSON.stringify({ decision: "approved", rationale: "Reviewed and approved this exact versioned research artifact." }),
      });
      setApprovals((current) => current.map((item) => item.id === approvalId ? result : item));
      const updated = await api<Experiment[]>("/projects/" + projectId + "/experiments", token);
      setExperiments(updated);
      setNotice("Milestone approved.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Approval failed"); }
    finally { setBusy(false); }
  }

  async function executeExperiment(experimentId: string) {
    setBusy(true); setError("");
    try {
      const result = await api<Record<string, any>>("/projects/" + projectId + "/experiments/" + experimentId + "/run", token, { method: "POST" });
      setExperimentRuns(result); setNotice("Approved experiment completed and its reproducibility manifest was saved.");
      const updated = await api<Experiment[]>("/projects/" + projectId + "/experiments", token);
      setExperiments(updated);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Experiment execution failed"); }
    finally { setBusy(false); }
  }

  async function assessPaperQuality(paper: { title: string; authors: string[]; year?: number; doi?: string }) {
    setBusy(true); setError("");
    try {
      const result = await api<Record<string, any>>("/projects/" + projectId + "/literature/source-quality", token, {
        method: "POST", body: JSON.stringify({ ...paper, source_url: paper.doi ? "https://doi.org/" + paper.doi : null }),
      });
      setSourceQuality(result.assessment);
      setNotice("Source metadata and Crossref update checks saved. Inspect warnings before citing.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Source assessment failed"); }
    finally { setBusy(false); }
  }

  async function extractDocumentEvidence() {
    if (!uploadedDocumentId) return;
    setBusy(true); setError("");
    try {
      const result = await api<{ candidates: EvidenceCandidate[] }>("/projects/" + projectId + "/documents/" + uploadedDocumentId + "/evidence-candidates", token);
      setEvidenceCandidates(result.candidates);
      setNotice(result.candidates.length + " reviewable passage candidates extracted.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Evidence extraction failed"); }
    finally { setBusy(false); }
  }

  async function synthesizeManuscript() {
    if (!projectId || !researchPlan || researchPlan.status !== "approved") return;
    setBusy(true); setError("");
    try {
      const result = await api<{ manuscript: Manuscript; findings_approval: Approval; warnings: string[] }>(
        "/projects/" + projectId + "/manuscripts/synthesize", token,
        { method: "POST", body: JSON.stringify({ research_plan_id: researchPlan.id, research_plan_version: researchPlan.version }) },
      );
      setManuscript(result.manuscript);
      setManuscriptTitle(result.manuscript.title);
      const first = result.manuscript.sections[0];
      if (first) { setSectionOrder(first.order); setHeading(first.heading); setBody(first.body); setSelectedCitationIds(first.citations || []); }
      setApprovals((items) => [result.findings_approval, ...items]);
      setNotice("Candidate manuscript synthesized. Review the G5 findings approval and every generated section.");
      setSynthesisWarnings(result.warnings || []);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not synthesize manuscript"); }
    finally { setBusy(false); }
  }

  async function saveManuscript(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError("");
    const sections = manuscript
      ? manuscript.sections.map((item) => item.order === sectionOrder ? { ...item, heading, body, citations: selectedCitationIds } : item)
      : [{ heading, body, order: sectionOrder, citations: selectedCitationIds }];
    if (manuscript && !manuscript.sections.some((item) => item.order === sectionOrder)) sections.push({ heading, body, order: sectionOrder, citations: selectedCitationIds });
    try {
      const result = manuscript
        ? await api<Manuscript>("/projects/" + projectId + "/manuscripts/" + manuscript.id, token, {
            method: "PUT", body: JSON.stringify({ title: manuscriptTitle, expected_version: manuscript.version, sections }),
          })
        : await api<Manuscript>("/projects/" + projectId + "/manuscripts", token, {
            method: "POST", body: JSON.stringify({ title: manuscriptTitle, sections }),
          });
      setManuscript(result); setNotice("Manuscript revision saved. Request a new G5 review for this exact version before packaging.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not save manuscript"); }
    finally { setBusy(false); }
  }

  async function requestFindingsApproval() {
    if (!manuscript) return;
    setBusy(true); setError("");
    try {
      const result = await api<Approval>("/projects/" + projectId + "/manuscripts/" + manuscript.id + "/findings-approval", token, { method: "POST" });
      setApprovals((items) => [result, ...items]);
      setNotice("G5 findings approval requested for manuscript version " + manuscript.version + ".");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not request G5 approval"); }
    finally { setBusy(false); }
  }

  async function exportManuscript(format: "docx" | "latex" | "pdf") {
    if (!manuscript) return; setBusy(true); setError("");
    try {
      const response = await fetch(API_BASE + "/projects/" + projectId + "/manuscripts/" + manuscript.id + "/export", {
        method: "POST",
        headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
        body: JSON.stringify({ format, expected_version: manuscript.version, template_id: templateId }),
      });
      if (!response.ok) throw new Error("Export failed: " + response.status);
      const url = URL.createObjectURL(await response.blob());
      const anchor = document.createElement("a");
      const ext = format === "latex" ? "tex" : format;
      anchor.href = url; anchor.download = "researchos-manuscript-v" + manuscript.version + "." + ext; anchor.click();
      URL.revokeObjectURL(url); setNotice(format.toUpperCase() + " export generated.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Export failed"); }
    finally { setBusy(false); }
  }

  async function exportPublicationPackage() {
    if (!manuscript) return;
    setBusy(true); setError("");
    try {
      const response = await fetch(API_BASE + "/projects/" + projectId + "/manuscripts/" + manuscript.id + "/publication-package", {
        method: "POST",
        headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
        body: JSON.stringify({ expected_version: manuscript.version, target_name: templateId, include_formats: ["docx", "latex", "pdf"] }),
      });
      if (!response.ok) {
        let message = "Publication package failed: " + response.status;
        try { const payload = await response.json(); message = typeof payload.detail === "string" ? payload.detail : JSON.stringify(payload.detail ?? payload); } catch { /* retain status */ }
        throw new Error(message);
      }
      const approvalId = response.headers.get("X-ResearchOS-Publication-Approval") || "created";
      const url = URL.createObjectURL(await response.blob());
      const anchor = document.createElement("a");
      anchor.href = url; anchor.download = "researchos-submission-v" + manuscript.version + ".zip"; anchor.click();
      URL.revokeObjectURL(url);
      setNotice("Submission package generated. G6 publication approval request: " + approvalId + ". External submission is not performed.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Publication package failed"); }
    finally { setBusy(false); }
  }

  function signOut() {
    sessionStorage.removeItem("researchos_token"); setToken(""); setProjects([]); setProjectId("");
  }

  if (!token) return (
    <main className="auth-shell">
      <section className="auth-card">
        <div className="brand-mark">R</div><p className="eyebrow">EVIDENCE-GROUNDED RESEARCH</p>
        <h1>ResearchOS</h1><p className="muted">A workspace for literature, evidence, datasets, and manuscripts.</p>
        <div className="auth-switch">
          <button className={authMode === "login" ? "active" : ""} onClick={() => setAuthMode("login")}>Sign in</button>
          <button className={authMode === "register" ? "active" : ""} onClick={() => setAuthMode("register")}>Create account</button>
        </div>
        <form onSubmit={authenticate} className="stack-form">
          <label>Email<input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
          <label>Password<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} minLength={authMode === "register" ? 12 : 1} required /></label>
          <button className="primary full" disabled={busy}>{busy ? "Please wait…" : authMode === "login" ? "Sign in" : "Create account"}</button>
        </form>
        {error && <p className="alert error">{error}</p>}
      </section>
    </main>
  );

  const tabs = ["Overview", "Planning", "Workflows", "Literature", "Documents", "Datasets", "Experiments", "Manuscripts"];
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-row"><div className="brand-mark small">R</div><div><strong>ResearchOS</strong><span>Research workspace</span></div></div>
        <p className="sidebar-label">WORKSPACE</p>
        <label className="project-select-label">Current project
          <select value={projectId} onChange={(event) => { setProjectId(event.target.value); setManuscript(null); setCandidates([]); setDataset(null); setEda(null); }}>
            <option value="">Select a project</option>
            {projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
          </select>
        </label>
        <nav className="nav-list">{tabs.map((item) => <button key={item} className={tab === item ? "nav-item selected" : "nav-item"} onClick={() => setTab(item)}>{item}</button>)}</nav>
        <div className="sidebar-bottom"><span className="status-line"><i className="status-dot" /> API workspace</span><button className="nav-item" onClick={signOut}>Sign out</button></div>
      </aside>
      <main className="main-area">
        <header className="topbar"><div><p className="eyebrow">RESEARCH WORKSPACE</p><h1>{tab}</h1></div><span className="topbar-project">{selectedProject?.name || "No project selected"}</span></header>
        {error && <div className="alert error">{error}<button onClick={() => setError("")}>Dismiss</button></div>}
        {notice && <div className="alert success">{notice}<button onClick={() => setNotice("")}>Dismiss</button></div>}
        {!projectId && tab !== "Overview" && <div className="empty-state"><h2>Select or create a project</h2><p>Research artifacts are scoped to a project.</p></div>}

        {tab === "Overview" && <div className="content-grid">
          <section className="welcome-panel"><p className="eyebrow">RESEARCH, WITH PROVENANCE</p><h2>Move from research question to evidence-backed output.</h2><p className="muted">Discover papers, inspect source passages, profile datasets, and maintain revisioned manuscripts.</p></section>
          <section className="panel project-panel"><div className="panel-heading"><div><h2>Your projects</h2><p className="muted">Create a separate workspace for each research effort.</p></div><span className="count">{projects.length}</span></div>
            {projects.map((project) => <button key={project.id} className="project-row" onClick={() => { setProjectId(project.id); setTab("Literature"); }}><span className="project-icon">R</span><span><strong>{project.name}</strong><small>{project.research_question || "No research question yet"}</small></span><b>→</b></button>)}
            <form className="create-project-form" onSubmit={createProject}><label>Project name<input value={projectName} onChange={(event) => setProjectName(event.target.value)} placeholder="Research project name" required /></label><label>Research question<input value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="What are you investigating?" /></label><button className="primary" disabled={busy}>Create project</button></form>
          </section>
          <section className="metric-card"><span>Projects</span><strong>{projects.length}</strong><small>Research workspaces</small></section>
          <section className="metric-card"><span>API status</span><strong className="healthy">Connected</strong><small>Authenticated session</small></section>
        </div>}

        {tab === "Planning" && projectId && <div className="two-column">
          <section className="panel">
            <p className="eyebrow">MILESTONE G1 · RESEARCH PROTOCOL</p>
            <h2>Research planning</h2>
            <p className="muted">Define the protocol before systematic evidence collection. Saving a protocol does not approve it.</p>
            <form className="stack-form" onSubmit={createResearchPlan}>
              <label>Protocol title<input value={planTitle} onChange={(event) => setPlanTitle(event.target.value)} required /></label>
              <label>Objectives (one per line)<textarea rows={4} value={planObjectives} onChange={(event) => setPlanObjectives(event.target.value)} required /></label>
              <label>Hypotheses (one per line)<textarea rows={3} value={planHypotheses} onChange={(event) => setPlanHypotheses(event.target.value)} /></label>
              <label>Proposed methodology<textarea rows={7} value={planMethodology} onChange={(event) => setPlanMethodology(event.target.value)} required /></label>
              <button className="primary" disabled={busy || !planObjectives.trim()}>Save protocol draft</button>
            </form>
          </section>
          <section className="panel">
            <h2>Protocol review and approvals</h2>
            {researchPlan ? <>
              <div className="result-card">
                <div className="result-meta"><span>Version {researchPlan.version}</span><span>{researchPlan.status.replace("_", " ")}</span></div>
                <h3>{researchPlan.content.title}</h3>
                <p>{researchPlan.content.research_question}</p>
                <strong>Objectives</strong>
                <ul>{researchPlan.content.objectives.map((item, index) => <li key={index}>{item}</li>)}</ul>
                <strong>Methodology</strong><p className="muted">{researchPlan.content.methodology}</p>
                <p className="tiny muted">SHA-256: {researchPlan.content_sha256}</p>
                {researchPlan.status === "draft" || researchPlan.status === "changes_requested" ?
                  <button className="primary" onClick={requestProtocolApproval} disabled={busy}>Request protocol approval</button> :
                  <p className="tiny muted">This version is awaiting or has received its milestone decision.</p>}
              </div>
            </> : <div className="empty-state compact"><p>No research protocol saved for this project yet.</p></div>}
            <h3>Approval history</h3>
            {approvals.length ? approvals.map((approval) => <article className="result-card" key={approval.id}>
              <div className="result-meta"><span>{approval.milestone} · v{approval.artifact_version}</span><span>{approval.status}</span></div>
              <p>{approval.summary}</p>
              {approval.status === "pending" && <div className="export-buttons">
                <button className="primary" disabled={busy} onClick={() => decideProtocolApproval(approval.id, "approved")}>Approve</button>
                <button className="secondary" disabled={busy} onClick={() => decideProtocolApproval(approval.id, "changes_requested")}>Request changes</button>
                <button className="secondary" disabled={busy} onClick={() => decideProtocolApproval(approval.id, "rejected")}>Reject</button>
              </div>}
              {approval.rationale && <p className="tiny muted">{approval.rationale}</p>}
            </article>) : <p className="tiny muted">No milestone approvals requested yet.</p>}
            <div className="info-note">Approval decisions are restricted to the project owner. The approval records the exact protocol version and SHA-256 digest; revisions cannot reuse an earlier approval.</div>
          </section>
        </div>}

        {tab === "Workflows" && projectId && <div className="two-column">
          <section className="panel">
            <p className="eyebrow">AUTONOMOUS RESEARCH · DURABLE EXECUTION</p>
            <h2>Start a research workflow</h2>
            <p className="muted">Queue literature discovery against an approved protocol. The worker runs independently and stores checkpoints and an audit trail.</p>
            {researchPlan ? <div className="result-card">
              <div className="result-meta"><span>Protocol v{researchPlan.version}</span><span>{researchPlan.status.replace("_", " ")}</span></div>
              <h3>{researchPlan.content.title}</h3>
              <p>{researchPlan.content.research_question}</p>
            </div> : <div className="empty-state compact"><p>Create a research protocol in Planning first.</p></div>}
            <label>Literature search query<input value={workflowQuery} onChange={(event) => setWorkflowQuery(event.target.value)} placeholder={researchPlan?.content.research_question || "Use the approved protocol question"} /></label>
            <button className="primary" disabled={busy || !researchPlan || researchPlan.status !== "approved"} onClick={startResearchWorkflow}>Queue autonomous workflow</button>
            {researchPlan?.status !== "approved" && <p className="tiny muted">The exact protocol version must receive owner approval before execution can start.</p>}
            <div className="info-note">The current durable pipeline executes literature discovery and pauses for researcher approval. Dataset experiments, statistical analysis and manuscript synthesis are subsequent implementation milestones.</div>
          </section>
          <section className="panel">
            <div className="panel-heading"><div><h2>Workflow runs</h2><p className="muted">Persistent queue, stage status and approval history.</p></div><button className="secondary" onClick={() => refreshWorkflows()} disabled={busy}>Refresh</button></div>
            {workflows.length ? workflows.map((item) => <button key={item.id} className="project-row" onClick={() => openWorkflow(item)}>
              <span className="project-icon">W</span><span><strong>{item.status.replace("_", " ")}</strong><small>{item.query} · attempt {item.attempt}/{item.max_attempts}</small></span><b>{item.progress}%</b>
            </button>) : <div className="empty-state compact"><p>No autonomous workflow runs yet.</p></div>}
            {selectedWorkflow && <article className="result-card">
              <div className="result-meta"><span>{selectedWorkflow.current_stage.replaceAll("_", " ")}</span><span>{selectedWorkflow.progress}%</span></div>
              <h3>Run {selectedWorkflow.id.slice(0, 8)}</h3>
              <div className="progress-track"><div className="progress-fill" style={{ width: selectedWorkflow.progress + "%" }} /></div>
              <p className="tiny muted">Status: {selectedWorkflow.status} · protocol v{selectedWorkflow.plan_version} · {selectedWorkflow.provider}</p>
              {selectedWorkflow.last_error && <p className="alert error">{selectedWorkflow.last_error}</p>}
              {selectedWorkflow.status === "awaiting_approval" && <div className="export-buttons">
                <button className="primary" disabled={busy || workflowCandidates.some((candidate) => candidate.screening_status === "awaiting_researcher_screening" || candidate.screening_status === "uncertain")} onClick={() => decideWorkflow(selectedWorkflow.id, "approved")}>Approve literature stage</button>
                <button className="secondary" disabled={busy} onClick={() => decideWorkflow(selectedWorkflow.id, "changes_requested")}>Request changes</button>
                <button className="secondary" disabled={busy} onClick={() => decideWorkflow(selectedWorkflow.id, "rejected")}>Reject</button>
              </div>}
              {["queued", "running", "awaiting_approval"].includes(selectedWorkflow.status) && <button className="text-button" disabled={busy} onClick={() => cancelWorkflow(selectedWorkflow.id)}>Cancel workflow</button>}
              {selectedWorkflow.status === "failed" && <button className="secondary" disabled={busy} onClick={() => retryWorkflow(selectedWorkflow.id)}>Retry workflow</button>}
              {selectedWorkflow.result?.summary && <pre className="tiny muted">{JSON.stringify(selectedWorkflow.result.summary, null, 2)}</pre>}
              {selectedWorkflow.status === "awaiting_approval" && <><h3>Literature screening</h3><p className="tiny muted">Screen every candidate. Uncertain records must be resolved before approving this milestone.</p>
                {workflowCandidates.map((candidate) => <article className="result-card" key={candidate.id}>
                  <div className="result-meta"><span>{candidate.provider} · score {candidate.relevance_score.toFixed(2)}</span><span>{candidate.screening_status.replaceAll("_", " ")}</span></div>
                  <h3>{candidate.title}</h3>
                  <p className="tiny muted">{candidate.metadata.authors?.join(", ") || "Authors unavailable"} · {candidate.metadata.year || "Year unavailable"} · {candidate.doi || "DOI unavailable"}</p>
                  <p className="tiny muted">{candidate.metadata.abstract || "Abstract unavailable from provider metadata."}</p>
                  {candidate.rationale && <p className="tiny muted">{candidate.rationale}</p>}
                  <div className="export-buttons">
                    <button className="primary" disabled={busy} onClick={() => screenLiteratureCandidate(candidate.id, "included")}>Include</button>
                    <button className="secondary" disabled={busy} onClick={() => screenLiteratureCandidate(candidate.id, "excluded")}>Exclude</button>
                    <button className="secondary" disabled={busy} onClick={() => screenLiteratureCandidate(candidate.id, "uncertain")}>Needs full text</button>
                  </div>
                </article>)}
              </>}
              <h3>Lifecycle events</h3>
              {workflowEvents.map((event) => <div className="stat-row" key={event.id}><strong>{event.event_type.replaceAll("_", " ")}</strong><span>{new Date(event.created_at).toLocaleString()}</span></div>)}
              <p className="tiny muted">Only the project owner can approve or reject a workflow milestone.</p>
            </article>}
          </section>
        </div>}

        {tab === "Literature" && projectId && <div className="two-column">
          <section className="panel"><h2>Literature discovery</h2><p className="muted">LangGraph retrieval, DOI/title deduplication, and lexical screening.</p>
            <form className="stack-form" onSubmit={runReview}><label>Academic provider<select value={literatureProvider} onChange={(event) => setLiteratureProvider(event.target.value)}><option value="crossref">Crossref</option><option value="openalex">OpenAlex</option><option value="arxiv">arXiv</option><option value="europe_pmc">Europe PMC</option></select></label><label>Research query<input value={reviewQuery} onChange={(event) => setReviewQuery(event.target.value)} minLength={3} placeholder="e.g. graph neural networks in drug discovery" required /></label><button className="primary" disabled={busy}>Discover literature</button></form>
            <p className="tiny muted">Candidates are not automatically included or excluded. Researcher screening is required.</p>
            {candidates.map((item, index) => <article className="result-card" key={item.doi || item.title}><div className="result-meta"><span>Candidate {index + 1}</span><span>Score {item.relevance_score.toFixed(2)}</span></div><h3>{item.title}</h3><p className="tiny muted">{item.doi || "DOI unavailable"} · {item.year || "Year unavailable"}</p><p className="tiny muted">{item.screening_rationale}</p><button className="text-button" onClick={() => saveCandidate(item)}>+ Save candidate to paper library</button></article>)}
          </section>
          <section className="panel"><h2>Search academic metadata</h2><p className="muted">Search Crossref and save selected records.</p>{sourceQuality && <div className="info-note"><strong>Source assessment</strong><p>Metadata completeness: {Math.round(sourceQuality.metadata_completeness * 100)}%</p><p>Crossref status: {sourceQuality.crossref_update_status}</p>{(sourceQuality.warnings || []).map((warning: string) => <p className="tiny" key={warning}>{warning}</p>)}</div> }
            <form className="stack-form" onSubmit={searchPapers}><label>Paper search<input value={paperQuery} onChange={(event) => setPaperQuery(event.target.value)} minLength={2} required /></label><button className="secondary" disabled={busy}>Search Crossref</button></form>
            {papers.map((paper, index) => <article className="result-card" key={paper.doi || paper.title + index}><h3>{paper.title}</h3><p className="muted">{paper.authors.join(", ")} · {paper.year || "Year n/a"}</p><button className="text-button" onClick={() => savePaper(paper)}>+ Save to project</button><button className="text-button" onClick={() => assessPaperQuality(paper)}>Assess metadata and retraction links</button></article>)}
          </section>
        </div>}

        {tab === "Documents" && projectId && <div className="two-column">
          <section className="panel"><p className="eyebrow">SOURCE INGESTION</p><h2>Upload academic PDFs</h2><p className="muted">Extract page-aware chunks and preserve document provenance for evidence retrieval.</p><form className="stack-form" onSubmit={uploadPdf}><label>PDF document<input type="file" accept="application/pdf,.pdf" onChange={(event) => setPdf(event.target.files?.[0] || null)} required /></label><button className="primary" disabled={busy || !pdf}>Upload and index PDF</button></form><div className="info-note">AI extraction is unreviewed. Verify quotations, methods, and findings against the source paper.</div>{uploadedDocumentId && <div className="dataset-summary"><button className="secondary" onClick={extractDocumentEvidence} disabled={busy}>Extract evidence passage candidates</button>{evidenceCandidates.map((item, index) => <article className="result-card" key={item.chunk_id + index}><p className="tiny muted">Page {item.page_number} · {item.candidate_categories.join(", ")}</p><p className="evidence-text">{item.text}</p><span className="tiny muted">Unreviewed source passage; link to a claim only after inspecting context.</span></article>)}</div>}</section>
          <section className="panel"><p className="eyebrow">EVIDENCE TRACEABILITY</p><h2>Search source passages</h2><form className="stack-form" onSubmit={searchEvidence}><label>Evidence query<input value={evidenceQuery} onChange={(event) => setEvidenceQuery(event.target.value)} minLength={2} placeholder="Search extracted PDF text" required /></label><button className="secondary" disabled={busy}>Search project evidence</button></form>
            <form className="stack-form claim-form" onSubmit={createClaim}><label>Research claim<input value={claimText} onChange={(event) => setClaimText(event.target.value)} minLength={8} placeholder="Enter a finding or hypothesis to assess" required /></label><button className="primary" disabled={busy}>Create claim</button></form>
            {claimId && <p className="tiny muted">Active claim: {claimId}</p>}
            {evidenceResults.map((item) => <article className="result-card" key={item.id}><div className="result-meta"><span>{item.filename} · page {item.page_number}</span><span>{item.relevance_score.toFixed(2)}</span></div><p className="evidence-text">{item.content}</p><button className="text-button" onClick={() => linkEvidence(item)}>Link as candidate support</button></article>)}
          </section>
        </div>}

        {tab === "Datasets" && projectId && <div className="two-column">
          <section className="panel"><p className="eyebrow">R4 · DATASET STEWARDSHIP</p><h2>Register a dataset</h2><p className="muted">Upload CSV, Parquet, JSON, JSONL or XLSX data. Record source and license provenance.</p><form className="stack-form" onSubmit={uploadCsv}><label>Dataset file<input type="file" accept=".csv,.parquet,.json,.jsonl,.xlsx,text/csv,application/json,application/vnd.apache.parquet,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" onChange={(event) => setCsv(event.target.files?.[0] || null)} required /></label><label>Source URL (optional)<input type="url" value={datasetSourceUrl} onChange={(event) => setDatasetSourceUrl(event.target.value)} placeholder="Dataset repository or DOI URL" /></label><label>Dataset license (optional)<input value={datasetLicense} onChange={(event) => setDatasetLicense(event.target.value)} placeholder="e.g. CC BY 4.0" /></label><button className="primary" disabled={busy || !csv}>Upload dataset</button></form>
            {datasets.length > 0 && <label>Selected dataset<select value={dataset?.id || ""} onChange={(event) => { const item = datasets.find((entry) => entry.id === event.target.value) || null; setDataset(item); setEda(null); setSplitManifest(null); setDatasetValidation(null); }}><option value="">Choose dataset</option>{datasets.map((item) => <option key={item.id} value={item.id}>{item.filename} · v{item.version}</option>)}</select></label>}
            {dataset && <div className="dataset-summary"><h3>{dataset.filename} · v{dataset.version}</h3><p className="muted">{dataset.row_count.toLocaleString()} rows · {dataset.column_count} columns</p><p className="tiny muted">{dataset.license || "License not recorded"} · {dataset.source_url || "Source URL not recorded"}</p><button className="secondary" onClick={analyzeCsv} disabled={busy}>Run descriptive EDA</button><button className="secondary" onClick={validateSelectedDataset} disabled={busy}>Run integrity and leakage diagnostics</button><button className="secondary" onClick={requestDatasetApproval} disabled={busy || approvals.some((item) => item.artifact_type === "dataset" && item.artifact_id === dataset.id && ["pending","approved"].includes(item.status))}>Request dataset approval</button><ul>{dataset.column_schema.columns.map((column) => <li key={column.name}><strong>{column.name}</strong><span>{column.inferred_type} · {column.missing_count} missing</span></li>)}</ul></div>}
            {datasetValidation && <div className="info-note"><strong>Integrity report</strong><p>Duplicate rows: {String(datasetValidation.result.duplicate_row_count)} ({String(datasetValidation.result.duplicate_row_fraction ?? "n/a")} fraction) · repeated groups: {String(datasetValidation.result.duplicate_group_count ?? "n/a")}</p><p>Feature duplicates with conflicting target: {String(datasetValidation.result.feature_duplicate_diagnostics?.conflicting_target_group_count ?? "not assessed")}</p><p>Possible identifier columns: {(datasetValidation.result.possible_identifier_columns || []).join(", ") || "None flagged"}</p><p>Missingness: {JSON.stringify(datasetValidation.result.missingness)}</p></div>}
          </section>
          <section className="panel"><h2>Exploratory analysis</h2>{eda ? <><p className="muted">Rows analyzed: {String(eda.rows_analyzed)}</p><h3>Numeric summaries</h3>{(eda.numeric_summary as Array<Record<string, unknown>> || []).map((item) => <div className="stat-row" key={String(item.column)}><strong>{String(item.column)}</strong><span>Mean {String(item.mean)} · Median {String(item.median)} · Range {String(item.minimum)}–{String(item.maximum)}</span></div>)}<h3>Categorical summaries</h3>{(eda.categorical_summary as Array<Record<string, unknown>> || []).map((item) => <div className="stat-row" key={String(item.column)}><strong>{String(item.column)}</strong><span>{String(item.distinct_count)} distinct values</span></div>)}<div className="info-note">Descriptive statistics do not establish causality.</div></> : <div className="empty-state compact"><p>Upload a dataset and run EDA to view summaries.</p></div>}</section>
        </div>}

        {tab === "Experiments" && projectId && <div className="two-column">
          <section className="panel"><p className="eyebrow">R5 · G3 / G4 APPROVAL GATES</p><h2>Prepare a reproducible experiment</h2><p className="muted">An approved research protocol is required first. Approve the dataset and split at G3, then approve the exact experiment configuration at G4 before execution.</p><div className="info-note">Protocol gate: {researchPlan ? "v" + researchPlan.version + " · " + researchPlan.status : "No protocol found"}. {researchPlan?.status !== "approved" ? "Open Planning and obtain owner approval before preparing an experiment." : "Approved protocol is ready for experiment planning."}</div>
            {dataset && <p className="tiny muted">Dataset: {dataset.filename} · v{dataset.version} · SHA-256 {dataset.sha256.slice(0, 16)}…</p>}
            {!dataset && <p className="alert error">Select or upload a dataset in the Datasets tab first.</p>}
            <label>Experiment type<select value={experimentType} onChange={(event) => { const value = event.target.value; setExperimentType(value); if (value === "regression_baseline") setSplitStrategy("random"); if (value === "classification_baseline") setSplitStrategy("stratified"); }}><option value="classification_baseline">Classification baseline (Random Forest)</option><option value="regression_baseline">Regression baseline (Random Forest)</option><option value="independent_t_test">Welch independent t-test</option><option value="paired_t_test">Paired t-test</option><option value="mann_whitney_u">Mann–Whitney U</option><option value="pearson_correlation">Pearson correlation</option><option value="spearman_correlation">Spearman correlation</option><option value="chi_square">Chi-square independence test</option></select></label>
            <label>Experiment name<input value={experimentName} onChange={(event) => setExperimentName(event.target.value)} /></label>
            <label>Split strategy<select value={splitStrategy} onChange={(event) => setSplitStrategy(event.target.value)}><option value="stratified">Stratified (classification)</option><option value="random">Random</option><option value="group">Group-aware</option><option value="temporal">Temporal</option></select></label><label>Target column<input value={targetColumn} onChange={(event) => setTargetColumn(event.target.value)} placeholder="Required for baseline models" /></label>
            <label>Split group column<input value={splitGroupColumn} onChange={(event) => setSplitGroupColumn(event.target.value)} placeholder="Required for group-aware splits" /></label><label>Split time column<input value={splitTimeColumn} onChange={(event) => setSplitTimeColumn(event.target.value)} placeholder="Required for temporal splits" /></label><label>Feature columns (comma separated)<input value={featureColumns} onChange={(event) => setFeatureColumns(event.target.value)} placeholder="feature_a, feature_b" /></label>
            <label>Outcome column<input value={outcomeColumn} onChange={(event) => setOutcomeColumn(event.target.value)} placeholder="For group comparison tests" /></label>
            <label>Group column<input value={groupColumn} onChange={(event) => setGroupColumn(event.target.value)} placeholder="For independent t-test / Mann–Whitney" /></label>
            <label>First column<input value={firstColumn} onChange={(event) => setFirstColumn(event.target.value)} placeholder="For paired, correlation or chi-square tests" /></label>
            <label>Second column<input value={secondColumn} onChange={(event) => setSecondColumn(event.target.value)} placeholder="For paired, correlation or chi-square tests" /></label>
            <div className="export-buttons"><button className="secondary" onClick={createSplitManifest} disabled={busy || !dataset || !targetColumn || !featureColumns.trim()}>Create deterministic split</button><button className="secondary" onClick={requestSplitApproval} disabled={busy || !splitManifest || approvals.some((item) => item.artifact_type === "analysis" && item.artifact_id === splitManifest.id && ["pending","approved"].includes(item.status))}>Request split approval</button></div>
            {splitManifest && <div className="info-note">Split {String(splitManifest.result.split_sha256).slice(0, 16)}… · {JSON.stringify(splitManifest.result.counts)}. Approval status: {approvals.find((item) => item.artifact_type === "analysis" && item.artifact_id === splitManifest.id)?.status || "not requested"}.</div>}
            <button className="primary" onClick={createExperimentPlan} disabled={busy || !dataset || researchPlan?.status !== "approved"}>Create experiment and request G4 approval</button>
          </section>
          <section className="panel"><h2>Milestone approvals</h2>{approvals.filter((item) => ["dataset","analysis","experiment","manuscript"].includes(item.artifact_type)).map((item) => <article className="result-card" key={item.id}><div className="result-meta"><span>{item.milestone.replaceAll("_", " ")} · {item.artifact_type}</span><strong>{item.status}</strong></div><p>{item.summary}</p>{item.status === "pending" && <button className="secondary" onClick={() => approveMilestone(item.id)} disabled={busy}>Approve exact artifact</button>}</article>)}
            <h2>Experiment plans</h2>{experiments.map((item) => <article className="result-card" key={item.id}><div className="result-meta"><span>{item.config.experiment_type}</span><strong>{item.status}</strong></div><h3>{item.config.name}</h3><p className="tiny muted">Dataset {item.dataset_id} · config SHA-256 {item.config_sha256.slice(0, 16)}…</p>{item.status === "approved" && <button className="primary" onClick={() => executeExperiment(item.id)} disabled={busy}>Run approved experiment</button>}</article>)}
            {experimentRuns && <div className="info-note"><strong>Latest run result</strong><pre>{JSON.stringify(experimentRuns.result, null, 2)}</pre><p className="tiny muted">Manifest: {JSON.stringify(experimentRuns.manifest)}</p></div>}
          </section>
        </div>}

        {tab === "Manuscripts" && projectId && <section className="panel narrow-panel"><p className="eyebrow">PUBLICATION WORKSPACE</p><h2>Revisioned manuscript</h2><p className="muted">Generate an evidence-grounded candidate from an approved protocol and completed experiments, then review and revise it.</p><div className="info-note">R6 synthesis requires an approved protocol. It records machine results and source IDs without inventing interpretations or treating metadata as verified evidence.</div>{synthesisWarnings.length > 0 && <div className="info-note"><strong>Synthesis review reminders</strong><p>{synthesisWarnings.join(" ")}</p></div>}<button className="secondary" onClick={synthesizeManuscript} disabled={busy || researchPlan?.status !== "approved"}>Generate candidate manuscript (R6)</button><form className="stack-form" onSubmit={saveManuscript}><label>Manuscript title<input value={manuscriptTitle} onChange={(event) => setManuscriptTitle(event.target.value)} required /></label>{manuscript && <label>Section to edit<select value={sectionOrder} onChange={(event) => { const order = Number(event.target.value); const item = manuscript.sections.find((entry) => entry.order === order); if (item) { setSectionOrder(order); setHeading(item.heading); setBody(item.body); setSelectedCitationIds(item.citations || []); } }}>{manuscript.sections.map((item) => <option key={item.order} value={item.order}>{item.heading}</option>)}</select></label>}<label>Section heading<input value={heading} onChange={(event) => setHeading(event.target.value)} required /></label><label>Section content<textarea value={body} onChange={(event) => setBody(event.target.value)} rows={10} placeholder="Write your research section…" /></label><button className="primary" disabled={busy}>{manuscript ? "Save revision " + (manuscript.version + 1) : "Create manuscript"}</button></form>
          <div className="citation-picker"><h3>Link project papers to this section</h3><p className="tiny muted">Select saved papers to include in the section bibliography.</p>
            {savedPapers.length ? savedPapers.map((paper) => <label className="citation-option" key={paper.id}><input type="checkbox" checked={selectedCitationIds.includes(paper.id)} onChange={(event) => setSelectedCitationIds((current) => event.target.checked ? [...current, paper.id] : current.filter((id) => id !== paper.id))} /><span><strong>{paper.title}</strong><small>{paper.authors.join(", ")} · {paper.year || "Year n/a"}</small></span></label>) : <p className="tiny muted">No saved papers yet. Search and save papers in the Literature tab.</p>}
          </div>
          {manuscript && <div className="export-panel"><div><strong>Version {manuscript.version}</strong><p className="tiny muted">{manuscript.sections.length} sections saved</p></div><div><label>Manuscript format<select value={templateId} onChange={(event) => setTemplateId(event.target.value)}><option value="ieee_conference_v1">IEEE Conference</option><option value="acm_article_v1">ACM Article</option><option value="springer_journal_v1">Springer Journal</option><option value="elsevier_journal_v1">Elsevier Journal</option><option value="apa7_manuscript_v1">APA 7</option><option value="vancouver_biomedical_v1">Vancouver Biomedical</option><option value="generic_academic_v1">Generic Academic</option><option value="prisma_2020_v1">PRISMA 2020</option><option value="strobe_v4_v1">STROBE</option></select></label></div><div className="export-buttons"><button className="secondary" onClick={() => exportManuscript("docx")}>DOCX</button><button className="secondary" onClick={() => exportManuscript("latex")}>LaTeX</button><button className="secondary" onClick={() => exportManuscript("pdf")}>PDF</button><button className="secondary" onClick={requestFindingsApproval} disabled={busy}>Request G5 findings approval</button><button className="secondary" onClick={exportPublicationPackage} disabled={busy}>Build submission ZIP (G7)</button><button className="secondary" onClick={async () => { const result = await api<typeof integrity>("/projects/" + projectId + "/manuscripts/" + manuscript.id + "/integrity", token); setIntegrity(result); }}>Check citations</button><button className="secondary" onClick={async () => { const result = await api<Record<string, any>>("/projects/" + projectId + "/manuscripts/" + manuscript.id + "/readiness", token); setReadiness(result); }}>Run readiness audit</button></div></div>}
          {manuscript && approvals.filter((item) => item.artifact_type === "manuscript" && item.artifact_id === manuscript.id).map((item) => <article className="result-card" key={item.id}><div className="result-meta"><span>G5 findings · version {item.artifact_version}</span><strong>{item.status}</strong></div><p>{item.summary}</p>{item.status === "pending" && <button className="secondary" onClick={() => approveMilestone(item.id)} disabled={busy}>Approve exact manuscript version</button>}</article>)}
          {readiness && <div className={readiness.status === "blocked" ? "alert error" : "info-note"}><strong>Manuscript readiness: {String(readiness.status).replaceAll("_", " ")}</strong><p>{String(readiness.blocker_count)} blockers · {String(readiness.issue_count)} total issues</p>{(readiness.issues || []).map((item: any) => <p className="tiny muted" key={item.code}>{item.severity.toUpperCase()}: {item.message}</p>)}<p className="tiny muted">{readiness.disclaimer}</p></div>}
          {integrity && <div className={integrity.valid ? "info-note" : "alert error"}>{integrity.valid ? "All citation IDs resolve to project papers." : "Unknown citation IDs: " + integrity.unknown_citation_ids.join(", ")}{integrity.uncited_content_sections.length ? " Uncited sections: " + integrity.uncited_content_sections.join(", ") : ""}</div>}
          <div className="info-note">Citation ID checks do not prove that a source supports a statement.</div>
        </section>}
      </main>
    </div>
  );
}
