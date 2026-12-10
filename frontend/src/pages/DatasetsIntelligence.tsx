import React, { useEffect, useState } from 'react';
import {
  Database,
  GitBranch,
  Flame,
  ShieldAlert,
  Play,
  Upload,
  KeyRound,
  Send,
  CheckCircle2,
  AlertTriangle,
  Search,
  RefreshCw,
  ExternalLink,
  Layers,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from 'recharts';
import { api } from '../services/api';
import type {
  Incident,
  WorkflowAggregateMetric,
  WorkflowStressTestResult,
  IMSRPredictionResult,
} from '../types';

interface DatasetsIntelligenceProps {
  onSelectIncident: (id: string) => void;
}

type DatasetTab = 'workflow' | 'imsr' | 'guide' | 'uci_hybrid';

export const DatasetsIntelligence: React.FC<DatasetsIntelligenceProps> = ({
  onSelectIncident,
}) => {
  const [activeDatasetTab, setActiveDatasetTab] = useState<DatasetTab>('workflow');
  const [overview, setOverview] = useState<any>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [loading, setLoading] = useState(false);

  // --- WorkflowPerturb state ---
  const [wpReport, setWpReport] = useState<any>(null);
  const [wpType, setWpType] = useState('missing_step');
  const [wpPercent, setWpPercent] = useState<number | ''>('');
  const [wpSource, setWpSource] = useState('');
  const [wpSearch, setWpSearch] = useState('');
  const [selectedIncidentId, setSelectedIncidentId] = useState('');
  const [customStepsText, setCustomStepsText] = useState(
    'Verify CMDB configuration item health and dependency tree\n' +
      'Inspect Supervisor event logs and isolate affected service node\n' +
      'Apply verified remediation patch or service failover\n' +
      'Confirm SLA restoration and archive solution in IMDB'
  );
  const [solvePerturbType, setSolvePerturbType] = useState('missing_step');
  const [solvePerturbPercent, setSolvePerturbPercent] = useState(30);
  const [stressResult, setStressResult] = useState<WorkflowStressTestResult | null>(null);
  const [solvingWp, setSolvingWp] = useState(false);

  // --- US IMSR state ---
  const [imsrReport, setImsrReport] = useState<any>(null);
  const [imsrGaccFilter, setImsrGaccFilter] = useState('');
  const [imsrYearFilter, setImsrYearFilter] = useState('');
  const [imsrUncontainedOnly, setImsrUncontainedOnly] = useState(false);
  const [imsrSearch, setImsrSearch] = useState('');
  const [imsrForm, setImsrForm] = useState({
    new_fires: 145,
    new_large_fires: 9,
    contained_large_fires: 2,
    uncontained_large_fires: 18,
    active_imts: 8,
    gacc: 'OSCC',
    cumulative_size_acres: 240000,
  });
  const [imsrPrediction, setImsrPrediction] = useState<IMSRPredictionResult | null>(null);
  const [dispatchedId, setDispatchedId] = useState<string | null>(null);
  const [solvingImsr, setSolvingImsr] = useState(false);

  // --- Microsoft GUIDE state ---
  const [guideReport, setGuideReport] = useState<any>(null);
  const [kaggleUser, setKaggleUser] = useState('');
  const [kaggleKey, setKaggleKey] = useState('');
  const [guideNotice, setGuideNotice] = useState<string | null>(null);
  const [guideError, setGuideError] = useState<string | null>(null);
  const [syncingGuide, setSyncingGuide] = useState(false);
  const [triageForm, setTriageForm] = useState({
    alert_title: 'Suspicious PowerShell LSASS Credential Access',
    category: 'CredentialAccess',
    mitre_techniques: 'T1003;T1059',
    entity_type: 'User',
    suspicion_level: 'Suspicious',
    last_verdict: 'Suspicious',
  });
  const [triageResult, setTriageResult] = useState<any>(null);

  // --- UCI ServiceNow & Hybrid S_hyb Benchmark state ---
  const [hybridBenchmark, setHybridBenchmark] = useState<any>(null);
  const [runningBenchmark, setRunningBenchmark] = useState(false);

  const loadOverviewAndIncidents = async () => {
    setLoading(true);
    try {
      const [ov, incs] = await Promise.all([
        api.getDatasetsOverview(),
        api.getIncidents({ limit: 30 }),
      ]);
      setOverview(ov?.datasets || null);
      setIncidents(incs || []);
    } catch (err) {
      console.error('Failed to load dataset overview', err);
    } finally {
      setLoading(false);
    }
  };

  const loadWorkflowReport = async () => {
    try {
      const data = await api.getWorkflowPerturbReport({
        perturbation_type: wpType,
        perturbation_percent: wpPercent === '' ? undefined : Number(wpPercent),
        source: wpSource || undefined,
        search: wpSearch || undefined,
        limit: 15,
      });
      setWpReport(data);
    } catch (err) {
      console.error('Failed to load WorkflowPerturb report', err);
    }
  };

  const loadIMSRReport = async () => {
    try {
      const data = await api.getUSIMSRReport({
        gacc: imsrGaccFilter || undefined,
        year: imsrYearFilter || undefined,
        uncontained_only: imsrUncontainedOnly,
        search: imsrSearch || undefined,
        limit: 20,
      });
      setImsrReport(data);
    } catch (err) {
      console.error('Failed to load US IMSR report', err);
    }
  };

  const loadGUIDEReport = async () => {
    try {
      const data = await api.getGUIDEReport();
      setGuideReport(data);
    } catch (err) {
      console.error('Failed to load GUIDE report', err);
    }
  };

  const loadHybridBenchmark = async (force = false) => {
    setRunningBenchmark(true);
    try {
      const data = await api.getHybridBenchmark(force);
      setHybridBenchmark(data);
    } catch (err) {
      console.error('Failed to load Hybrid S_hyb benchmark', err);
    } finally {
      setRunningBenchmark(false);
    }
  };

  useEffect(() => {
    loadOverviewAndIncidents();
    loadWorkflowReport();
    loadIMSRReport();
    loadGUIDEReport();
    loadHybridBenchmark(false);
  }, []);

  useEffect(() => {
    loadWorkflowReport();
  }, [wpType, wpPercent, wpSource]);

  const handleRunWorkflowStressTest = async (e: React.FormEvent) => {
    e.preventDefault();
    setSolvingWp(true);
    try {
      const steps = customStepsText
        .split('\n')
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await api.solveWorkflowStressTest({
        workflow_name: selectedIncidentId ? `Incident ${selectedIncidentId}` : 'Custom ITIL Playbook',
        steps: selectedIncidentId ? [] : steps,
        incident_id: selectedIncidentId || undefined,
        perturbation_type: solvePerturbType,
        perturbation_percent: solvePerturbPercent,
      });
      setStressResult(res);
    } catch (err) {
      console.error('Stress test failed', err);
    } finally {
      setSolvingWp(false);
    }
  };

  const handleRunIMSRForecast = async (dispatch: boolean) => {
    setSolvingImsr(true);
    setDispatchedId(null);
    try {
      const res = await api.solveUSIMSRForecast({
        ...imsrForm,
        dispatch_to_imdb: dispatch,
      });
      setImsrPrediction(res.prediction);
      if (res.dispatched_incident?.incident_id) {
        setDispatchedId(res.dispatched_incident.incident_id);
      }
    } catch (err) {
      console.error('IMSR forecast failed', err);
    } finally {
      setSolvingImsr(false);
    }
  };

  const handleDispatchWildfireRow = async (wf: any) => {
    try {
      const res = await api.dispatchIMSRIncident({
        fire_name: wf.fire_name,
        gacc: wf.gacc,
        unit: wf.unit,
        imsr_date: wf.imsr_date,
        fire_size: wf.fire_size,
        percent_containment: wf.percent_containment,
        personnel: wf.personnel,
      });
      if (res?.incident_id) {
        onSelectIncident(res.incident_id);
      }
    } catch (err) {
      console.error('Dispatch wildfire incident failed', err);
    }
  };

  const handleKaggleSync = async (e: React.FormEvent) => {
    e.preventDefault();
    setSyncingGuide(true);
    setGuideError(null);
    setGuideNotice(null);
    try {
      const res = await api.syncGUIDEFromKaggle({
        username: kaggleUser || undefined,
        key: kaggleKey || undefined,
      });
      setGuideNotice(res.message || 'Microsoft GUIDE dataset downloaded.');
      setGuideReport(res.summary);
      await loadOverviewAndIncidents();
    } catch (err: any) {
      setGuideError(err?.response?.data?.detail || 'Kaggle sync failed.');
    } finally {
      setSyncingGuide(false);
    }
  };

  const handleGuideUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setSyncingGuide(true);
    setGuideError(null);
    setGuideNotice(null);
    try {
      const res = await api.uploadGUIDECSV(file);
      setGuideNotice(`Uploaded ${res.filename} successfully.`);
      setGuideReport(res.summary);
      await loadOverviewAndIncidents();
    } catch (err: any) {
      setGuideError(err?.response?.data?.detail || 'CSV upload failed.');
    } finally {
      setSyncingGuide(false);
    }
  };

  const handleRunGUIDETriage = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.solveGUIDETriage(triageForm);
      setTriageResult(res);
    } catch (err) {
      console.error('GUIDE triage failed', err);
    }
  };

  const wpAggChartData: WorkflowAggregateMetric[] =
    wpReport?.summary?.aggregate_metrics || [];

  const imsrYearlyData = imsrReport?.summary?.yearly_trends || [];
  const imsrGaccData = imsrReport?.summary?.gacc_breakdown || [];

  return (
    <div className="space-y-6 pb-16 font-sans text-[#EAE2D8]">
      {/* Page Header */}
      <div className="rounded-3xl bg-gradient-to-b from-[#1E1B18] to-[#141210] border border-[#3A332C] p-6 shadow-2xl flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="space-y-1.5">
          <div className="inline-flex items-center space-x-2 px-3 py-1 rounded-full bg-[#2B241D] border border-[#524436] text-[#D4AF37] text-[10px] font-mono uppercase tracking-widest">
            <Database className="w-3.5 h-3.5" />
            <span>External Datasets • ML Problem Solving & Reporting</span>
          </div>
          <h1 className="text-2xl font-serif text-[#F7F3EE]">
            Dataset Intelligence & <span className="italic text-[#C5A880]">Predictive Solvers</span>
          </h1>
          <p className="text-xs text-[#A8A096] max-w-3xl">
            Integrates Microsoft WorkflowPerturb (44,757 workflow variants), U.S. Incident Management
            Situation Reports 2007–2026 (181,929 records), and Microsoft Security Incident Prediction
            (GUIDE) for playbook stress-testing, resource forecasting, and SOC triage.
          </p>
        </div>

        <button
          type="button"
          onClick={loadOverviewAndIncidents}
          className="flex items-center space-x-2 px-4 py-2.5 rounded-xl bg-[#24201C] hover:bg-[#2C2723] border border-[#3E362E] text-xs font-semibold text-[#D8CEBF] cursor-pointer shrink-0"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh Telemetry</span>
        </button>
      </div>

      {/* 4 Dataset Status Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <button
          type="button"
          onClick={() => setActiveDatasetTab('workflow')}
          className={`text-left p-5 rounded-2xl border transition-all cursor-pointer ${
            activeDatasetTab === 'workflow'
              ? 'bg-[#211D18] border-[#C5A880] shadow-lg shadow-black/50'
              : 'bg-[#1A1714] border-[#362F28] hover:border-[#52463B]'
          }`}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2 text-[#D4AF37]">
              <GitBranch className="w-4 h-4" />
              <span className="text-xs font-mono uppercase tracking-wider font-bold">
                microsoft/WorkflowPerturb
              </span>
            </div>
            <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#232B24] text-[#B5C99A] border border-[#3A4A3C]">
              {overview?.workflow_perturb?.status === 'loaded' ? 'LOADED' : 'CHECK'}
            </span>
          </div>
          <div className="mt-3 text-2xl font-serif text-[#F7F3EE]">
            {(overview?.workflow_perturb?.total_perturbed_variants || 44757).toLocaleString()} variants
          </div>
          <p className="mt-1 text-[11px] text-[#8C8479]">
            4,973 golden workflows • Playbook stress-testing & structural F1 calibration
          </p>
        </button>

        <button
          type="button"
          onClick={() => setActiveDatasetTab('imsr')}
          className={`text-left p-5 rounded-2xl border transition-all cursor-pointer ${
            activeDatasetTab === 'imsr'
              ? 'bg-[#211D18] border-[#C5A880] shadow-lg shadow-black/50'
              : 'bg-[#1A1714] border-[#362F28] hover:border-[#52463B]'
          }`}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2 text-[#E0B589]">
              <Flame className="w-4 h-4" />
              <span className="text-xs font-mono uppercase tracking-wider font-bold">
                US IMSR (2007–2026)
              </span>
            </div>
            <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#232B24] text-[#B5C99A] border border-[#3A4A3C]">
              {overview?.us_imsr?.status === 'loaded' ? 'LOADED' : 'CHECK'}
            </span>
          </div>
          <div className="mt-3 text-2xl font-serif text-[#F7F3EE]">
            {(
              (overview?.us_imsr?.row_counts?.national_activity || 0) +
              (overview?.us_imsr?.row_counts?.gacc_activity || 0) +
              (overview?.us_imsr?.row_counts?.resource_summary || 0) +
              (overview?.us_imsr?.row_counts?.wildfire_activity || 0)
            ).toLocaleString()}{' '}
            records
          </div>
          <p className="mt-1 text-[11px] text-[#8C8479]">
            Figshare 33406060 • RandomForest Preparedness Level & resource forecasting
          </p>
        </button>

        <button
          type="button"
          onClick={() => setActiveDatasetTab('guide')}
          className={`text-left p-5 rounded-2xl border transition-all cursor-pointer ${
            activeDatasetTab === 'guide'
              ? 'bg-[#211D18] border-[#C5A880] shadow-lg shadow-black/50'
              : 'bg-[#1A1714] border-[#362F28] hover:border-[#52463B]'
          }`}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2 text-[#C5A880]">
              <ShieldAlert className="w-4 h-4" />
              <span className="text-xs font-mono uppercase tracking-wider font-bold">
                Microsoft GUIDE (Kaggle)
              </span>
            </div>
            <span
              className={`px-2 py-0.5 rounded-full text-[10px] font-mono border ${
                guideReport?.status === 'loaded'
                  ? 'bg-[#232B24] text-[#B5C99A] border-[#3A4A3C]'
                  : 'bg-[#2B231D] text-[#E0B589] border-[#4C3B2E]'
              }`}
            >
              {guideReport?.status === 'loaded' ? 'LOADED' : 'KAGGLE AUTH NEEDED'}
            </span>
          </div>
          <div className="mt-3 text-2xl font-serif text-[#F7F3EE]">
            {guideReport?.status === 'loaded'
              ? `${(guideReport.loaded_sample_rows || 0).toLocaleString()} alerts`
              : 'Awaiting CSV / Token'}
          </div>
          <p className="mt-1 text-[11px] text-[#8C8479]">
            SOC IncidentGrade (TP/BP/FP), MITRE ATT&CK & guided remediation
          </p>
        </button>

        <button
          type="button"
          onClick={() => setActiveDatasetTab('uci_hybrid')}
          className={`text-left p-5 rounded-2xl border transition-all cursor-pointer ${
            activeDatasetTab === 'uci_hybrid'
              ? 'bg-[#211D18] border-[#C5A880] shadow-lg shadow-black/50'
              : 'bg-[#1A1714] border-[#362F28] hover:border-[#52463B]'
          }`}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2 text-[#B5C99A]">
              <Layers className="w-4 h-4" />
              <span className="text-xs font-mono uppercase tracking-wider font-bold">
                UCI &amp; Hybrid S_hyb
              </span>
            </div>
            <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#232B24] text-[#B5C99A] border border-[#3A4A3C]">
              {overview?.uci_servicenow?.status === 'loaded' ? 'LOADED' : 'CHECK'}
            </span>
          </div>
          <div className="mt-3 text-2xl font-serif text-[#F7F3EE]">
            {(overview?.uci_servicenow?.unique_incidents || 24918).toLocaleString()} incidents
          </div>
          <p className="mt-1 text-[11px] text-[#8C8479]">
            141,712 events • 5-split MRR@5 ablation, S_hyb &amp; cost analysis
          </p>
        </button>
      </div>

      {/* ================================================================= */}
      {/* TAB 1: WORKFLOWPERTURB                                            */}
      {/* ================================================================= */}
      {activeDatasetTab === 'workflow' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Solver Card */}
            <form
              onSubmit={handleRunWorkflowStressTest}
              className="rounded-2xl p-6 bg-[#1A1714] border border-[#362F28] space-y-4 shadow-xl"
            >
              <div className="flex items-center justify-between border-b border-[#2C2620] pb-3">
                <div>
                  <h2 className="text-sm font-serif uppercase tracking-widest text-[#F7F3EE]">
                    Playbook Perturbation Solver
                  </h2>
                  <p className="text-[11px] text-[#8C8479]">
                    Stress-test an IMDB incident solution or custom workflow against WorkflowPerturb metrics.
                  </p>
                </div>
                <Play className="w-4 h-4 text-[#D4AF37]" />
              </div>

              <div>
                <label className="block text-[11px] font-mono text-[#A8A096] mb-1">
                  Target Existing IMDB Incident (optional)
                </label>
                <select
                  value={selectedIncidentId}
                  onChange={(e) => setSelectedIncidentId(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#12100E] border border-[#362F28] text-xs text-[#EAE2D8]"
                >
                  <option value="">-- Use Custom Workflow Steps Below --</option>
                  {incidents.map((inc) => (
                    <option key={inc.id} value={inc.id}>
                      {inc.id}: {inc.title} ({inc.status})
                    </option>
                  ))}
                </select>
              </div>

              {!selectedIncidentId && (
                <div>
                  <label className="block text-[11px] font-mono text-[#A8A096] mb-1">
                    Resolution Playbook Steps (one step per line)
                  </label>
                  <textarea
                    rows={4}
                    value={customStepsText}
                    onChange={(e) => setCustomStepsText(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-[#12100E] border border-[#362F28] text-xs text-[#EAE2D8] font-mono"
                  />
                </div>
              )}

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] font-mono text-[#A8A096] mb-1">
                    Perturbation Type
                  </label>
                  <select
                    value={solvePerturbType}
                    onChange={(e) => setSolvePerturbType(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-[#12100E] border border-[#362F28] text-xs text-[#EAE2D8]"
                  >
                    <option value="missing_step">Missing Step</option>
                    <option value="compressed_steps">Compressed Steps</option>
                    <option value="change_in_description">Description Drift</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-mono text-[#A8A096] mb-1">
                    Severity (%)
                  </label>
                  <select
                    value={solvePerturbPercent}
                    onChange={(e) => setSolvePerturbPercent(Number(e.target.value))}
                    className="w-full px-3 py-2 rounded-xl bg-[#12100E] border border-[#362F28] text-xs text-[#EAE2D8]"
                  >
                    <option value={10}>10% Perturbation</option>
                    <option value={30}>30% Perturbation</option>
                    <option value={50}>50% Perturbation</option>
                  </select>
                </div>
              </div>

              <button
                type="submit"
                disabled={solvingWp}
                className="w-full py-2.5 rounded-xl bg-gradient-to-r from-[#C5A880] to-[#A37B5C] text-[#141210] font-bold text-xs uppercase tracking-wider cursor-pointer"
              >
                {solvingWp ? 'Running Stress Test...' : 'Run Workflow Stress-Test'}
              </button>

              {stressResult && (
                <div className="p-4 rounded-xl bg-[#12100E] border border-[#453A30] space-y-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-bold text-[#D4AF37]">
                      {stressResult.resilience_grade}
                    </span>
                    <span className="font-mono text-[#B5C99A]">
                      Delta vs Benchmark:{' '}
                      {stressResult.resilience_delta_vs_benchmark >= 0 ? '+' : ''}
                      {stressResult.resilience_delta_vs_benchmark}
                    </span>
                  </div>
                  <div className="grid grid-cols-4 gap-2 text-center font-mono">
                    <div className="p-2 rounded-lg bg-[#1A1714] border border-[#2E2721]">
                      <div className="text-[10px] text-[#8C8479]">Graph F1</div>
                      <div className="text-sm font-bold text-[#F7F3EE]">
                        {stressResult.metrics.graph_f1}
                      </div>
                    </div>
                    <div className="p-2 rounded-lg bg-[#1A1714] border border-[#2E2721]">
                      <div className="text-[10px] text-[#8C8479]">Chain F1</div>
                      <div className="text-sm font-bold text-[#F7F3EE]">
                        {stressResult.metrics.chain_f1}
                      </div>
                    </div>
                    <div className="p-2 rounded-lg bg-[#1A1714] border border-[#2E2721]">
                      <div className="text-[10px] text-[#8C8479]">Cosine</div>
                      <div className="text-sm font-bold text-[#F7F3EE]">
                        {stressResult.metrics.node_cosine_similarity}
                      </div>
                    </div>
                    <div className="p-2 rounded-lg bg-[#1A1714] border border-[#2E2721]">
                      <div className="text-[10px] text-[#8C8479]">Kendall τ</div>
                      <div className="text-sm font-bold text-[#F7F3EE]">
                        {stressResult.metrics.kendall_tau}
                      </div>
                    </div>
                  </div>
                  <p className="text-[11px] text-[#D8CEBF]">{stressResult.recommendation}</p>
                  <div className="text-[10px] font-mono text-[#8C8479] space-y-1">
                    <div>Golden DAG: {stressResult.golden_topology}</div>
                    <div>Perturbed DAG: {stressResult.perturbed_topology}</div>
                  </div>
                </div>
              )}
            </form>

            {/* Calibrated Metrics Chart */}
            <div className="rounded-2xl p-6 bg-[#1A1714] border border-[#362F28] space-y-4 shadow-xl">
              <div className="border-b border-[#2C2620] pb-3 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-serif uppercase tracking-widest text-[#F7F3EE]">
                    Calibrated Metric Sensitivity Report
                  </h2>
                  <p className="text-[11px] text-[#8C8479]">
                    Mean Graph F1, Node Cosine, Kendall τ & Normalized LLM Judge across 4,973 golden workflows.
                  </p>
                </div>
                <a
                  href="https://huggingface.co/datasets/microsoft/WorkflowPerturb"
                  target="_blank"
                  rel="noreferrer"
                  className="text-[11px] text-[#C5A880] hover:text-[#D4AF37] flex items-center space-x-1"
                >
                  <span>HF Dataset</span>
                  <ExternalLink className="w-3 h-3" />
                </a>
              </div>

              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={wpAggChartData.map((r) => ({
                      label: `${r.perturbation_type.replace('_', ' ')} ${r.perturbation_percent}%`,
                      GraphF1: r.graph_f1_mean,
                      Cosine: r.node_cosine_similarity_mean,
                      KendallTau: r.kendall_tau_mean,
                      LLMJudge: r.llm_judge_score_normalized_mean,
                    }))}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#2E2721" />
                    <XAxis dataKey="label" tick={{ fill: '#A8A096', fontSize: 10 }} angle={-18} textAnchor="end" height={60} />
                    <YAxis domain={[0, 1]} tick={{ fill: '#A8A096', fontSize: 10 }} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#141210', borderColor: '#453A30', fontSize: 11 }}
                    />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="GraphF1" fill="#D4AF37" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Cosine" fill="#C5A880" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="KendallTau" fill="#B5C99A" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="LLMJudge" fill="#E0B589" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* WorkflowPerturb Records Explorer */}
          <div className="rounded-2xl p-6 bg-[#1A1714] border border-[#362F28] space-y-4 shadow-xl">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
              <h2 className="text-sm font-serif uppercase tracking-widest text-[#F7F3EE]">
                WorkflowPerturb Benchmark Explorer
              </h2>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={wpType}
                  onChange={(e) => setWpType(e.target.value)}
                  className="px-3 py-1.5 rounded-xl bg-[#12100E] border border-[#362F28] text-xs"
                >
                  <option value="missing_step">missing_step.csv</option>
                  <option value="compressed_steps">compressed_steps.csv</option>
                  <option value="change_in_description">change_in_description.csv</option>
                </select>
                <select
                  value={wpPercent}
                  onChange={(e) => setWpPercent(e.target.value ? Number(e.target.value) : '')}
                  className="px-3 py-1.5 rounded-xl bg-[#12100E] border border-[#362F28] text-xs"
                >
                  <option value="">All Severities</option>
                  <option value="10">10%</option>
                  <option value="30">30%</option>
                  <option value="50">50%</option>
                </select>
                <select
                  value={wpSource}
                  onChange={(e) => setWpSource(e.target.value)}
                  className="px-3 py-1.5 rounded-xl bg-[#12100E] border border-[#362F28] text-xs"
                >
                  <option value="">All Domains</option>
                  {Object.keys(wpReport?.summary?.domain_distribution || {}).map((src) => (
                    <option key={src} value={src}>
                      {src}
                    </option>
                  ))}
                </select>
                <div className="flex items-center space-x-1">
                  <input
                    type="text"
                    value={wpSearch}
                    onChange={(e) => setWpSearch(e.target.value)}
                    placeholder="Search workflow..."
                    className="px-3 py-1.5 rounded-xl bg-[#12100E] border border-[#362F28] text-xs"
                  />
                  <button
                    type="button"
                    onClick={loadWorkflowReport}
                    className="p-1.5 rounded-xl bg-[#2B241D] border border-[#4A3D31] text-[#D4AF37] cursor-pointer"
                  >
                    <Search className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#2C2620] text-[#8C8479] font-mono text-[10px] uppercase">
                    <th className="py-2 pr-3">Domain</th>
                    <th className="py-2 pr-3">Severity</th>
                    <th className="py-2 pr-3">Nodes</th>
                    <th className="py-2 pr-3">Graph F1</th>
                    <th className="py-2 pr-3">Cosine</th>
                    <th className="py-2 pr-3">Judge</th>
                    <th className="py-2">LLM Judge Rationale</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#26211C]">
                  {(wpReport?.records || []).map((rec: any, i: number) => (
                    <tr key={`${rec.row_index}-${i}`} className="hover:bg-[#201C18]">
                      <td className="py-2.5 pr-3 font-mono text-[#C5A880]">{rec.source}</td>
                      <td className="py-2.5 pr-3 font-mono">{rec.perturbation_percent}%</td>
                      <td className="py-2.5 pr-3 font-mono">
                        {rec.num_nodes} → {rec.expected_nodes_after}
                      </td>
                      <td className="py-2.5 pr-3 font-mono text-[#B5C99A]">{rec.graph_f1}</td>
                      <td className="py-2.5 pr-3 font-mono">{rec.node_cosine_similarity}</td>
                      <td className="py-2.5 pr-3 font-mono text-[#D4AF37]">{rec.llm_judge_score}/5</td>
                      <td className="py-2.5 text-[#A8A096] max-w-md truncate">{rec.llm_judge_reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ================================================================= */}
      {/* TAB 2: US IMSR 2007-2026                                          */}
      {/* ================================================================= */}
      {activeDatasetTab === 'imsr' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* ML Forecaster */}
            <div className="rounded-2xl p-6 bg-[#1A1714] border border-[#362F28] space-y-4 shadow-xl">
              <div className="border-b border-[#2C2620] pb-3 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-serif uppercase tracking-widest text-[#F7F3EE]">
                    ML Preparedness & Resource Forecaster
                  </h2>
                  <p className="text-[11px] text-[#8C8479]">
                    RandomForest models trained on 2007–2026 National & GACC Resource Situation Reports.
                  </p>
                </div>
                <Flame className="w-4 h-4 text-[#E0B589]" />
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                <div>
                  <label className="block text-[10px] font-mono text-[#A8A096] mb-1">GACC Region</label>
                  <select
                    value={imsrForm.gacc}
                    onChange={(e) => setImsrForm({ ...imsrForm, gacc: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-[#12100E] border border-[#362F28]"
                  >
                    {['OSCC', 'ONCC', 'SWCC', 'NWCC', 'GBCC', 'NRCC', 'RMCC', 'SACC', 'EACC', 'AICC'].map(
                      (g) => (
                        <option key={g} value={g}>
                          {g}
                        </option>
                      )
                    )}
                  </select>
                </div>
                <div>
                  <label className="block text-[10px] font-mono text-[#A8A096] mb-1">New Fires</label>
                  <input
                    type="number"
                    value={imsrForm.new_fires}
                    onChange={(e) => setImsrForm({ ...imsrForm, new_fires: Number(e.target.value) })}
                    className="w-full px-3 py-2 rounded-xl bg-[#12100E] border border-[#362F28]"
                  />
                </div>
                <div>
                  <label className="block text-[10px] font-mono text-[#A8A096] mb-1">
                    Uncontained Large
                  </label>
                  <input
                    type="number"
                    value={imsrForm.uncontained_large_fires}
                    onChange={(e) =>
                      setImsrForm({ ...imsrForm, uncontained_large_fires: Number(e.target.value) })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-[#12100E] border border-[#362F28]"
                  />
                </div>
                <div>
                  <label className="block text-[10px] font-mono text-[#A8A096] mb-1">
                    New Large Fires
                  </label>
                  <input
                    type="number"
                    value={imsrForm.new_large_fires}
                    onChange={(e) =>
                      setImsrForm({ ...imsrForm, new_large_fires: Number(e.target.value) })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-[#12100E] border border-[#362F28]"
                  />
                </div>
                <div>
                  <label className="block text-[10px] font-mono text-[#A8A096] mb-1">Active IMTs</label>
                  <input
                    type="number"
                    value={imsrForm.active_imts}
                    onChange={(e) => setImsrForm({ ...imsrForm, active_imts: Number(e.target.value) })}
                    className="w-full px-3 py-2 rounded-xl bg-[#12100E] border border-[#362F28]"
                  />
                </div>
                <div>
                  <label className="block text-[10px] font-mono text-[#A8A096] mb-1">
                    Cumulative Acres
                  </label>
                  <input
                    type="number"
                    value={imsrForm.cumulative_size_acres}
                    onChange={(e) =>
                      setImsrForm({ ...imsrForm, cumulative_size_acres: Number(e.target.value) })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-[#12100E] border border-[#362F28]"
                  />
                </div>
              </div>

              <div className="flex flex-wrap gap-3">
                <button
                  type="button"
                  disabled={solvingImsr}
                  onClick={() => handleRunIMSRForecast(false)}
                  className="flex-1 py-2.5 px-4 rounded-xl bg-gradient-to-r from-[#C5A880] to-[#A37B5C] text-[#141210] font-bold text-xs uppercase tracking-wider cursor-pointer"
                >
                  {solvingImsr ? 'Predicting...' : 'Forecast PL & Resources'}
                </button>
                <button
                  type="button"
                  disabled={solvingImsr}
                  onClick={() => handleRunIMSRForecast(true)}
                  className="py-2.5 px-4 rounded-xl bg-[#28221D] hover:bg-[#322B24] border border-[#4A3D31] text-xs font-semibold text-[#D8CEBF] flex items-center space-x-1.5 cursor-pointer"
                >
                  <Send className="w-3.5 h-3.5 text-[#D4AF37]" />
                  <span>Forecast & Dispatch Incident</span>
                </button>
              </div>

              {dispatchedId && (
                <div className="p-3 rounded-xl bg-[#232B24] border border-[#3A4A3C] text-xs text-[#B5C99A] flex items-center justify-between">
                  <span>Dispatched into MA-IMS as {dispatchedId}</span>
                  <button
                    type="button"
                    onClick={() => onSelectIncident(dispatchedId)}
                    className="underline font-bold cursor-pointer"
                  >
                    Open Incident
                  </button>
                </div>
              )}

              {imsrPrediction && (
                <div className="p-4 rounded-xl bg-[#12100E] border border-[#453A30] space-y-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-bold text-[#E0B589]">
                      Predicted Preparedness Level: PL-{imsrPrediction.predicted_preparedness_level}
                    </span>
                    <span className="font-mono text-[#B5C99A]">
                      ITIL {imsrPrediction.itil_mapping.priority} •{' '}
                      {imsrPrediction.itil_mapping.sla_allowed_minutes}m SLA
                    </span>
                  </div>
                  <div className="grid grid-cols-4 gap-2 text-center font-mono">
                    <div className="p-2 rounded-lg bg-[#1A1714] border border-[#2E2721]">
                      <div className="text-[10px] text-[#8C8479]">Personnel</div>
                      <div className="text-sm font-bold text-[#F7F3EE]">
                        {imsrPrediction.recommended_resources.personnel.toLocaleString()}
                      </div>
                    </div>
                    <div className="p-2 rounded-lg bg-[#1A1714] border border-[#2E2721]">
                      <div className="text-[10px] text-[#8C8479]">Crews</div>
                      <div className="text-sm font-bold text-[#F7F3EE]">
                        {imsrPrediction.recommended_resources.crews}
                      </div>
                    </div>
                    <div className="p-2 rounded-lg bg-[#1A1714] border border-[#2E2721]">
                      <div className="text-[10px] text-[#8C8479]">Engines</div>
                      <div className="text-sm font-bold text-[#F7F3EE]">
                        {imsrPrediction.recommended_resources.engines}
                      </div>
                    </div>
                    <div className="p-2 rounded-lg bg-[#1A1714] border border-[#2E2721]">
                      <div className="text-[10px] text-[#8C8479]">Helicopters</div>
                      <div className="text-sm font-bold text-[#F7F3EE]">
                        {imsrPrediction.recommended_resources.helicopters}
                      </div>
                    </div>
                  </div>
                  <div className="text-[11px] text-[#D8CEBF]">
                    IMT Recommendation: {imsrPrediction.recommended_resources.imt_recommendation}
                  </div>
                  <div className="text-[10px] font-mono text-[#8C8479]">
                    Model CV Accuracy: {(imsrPrediction.model_metrics.preparedness_accuracy * 100).toFixed(1)}%
                    (F1: {imsrPrediction.model_metrics.preparedness_f1_weighted}) across{' '}
                    {imsrPrediction.model_metrics.national_training_rows.toLocaleString()} reports
                  </div>
                </div>
              )}
            </div>

            {/* 2007-2026 Trends Chart */}
            <div className="rounded-2xl p-6 bg-[#1A1714] border border-[#362F28] space-y-4 shadow-xl">
              <div className="border-b border-[#2C2620] pb-3 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-serif uppercase tracking-widest text-[#F7F3EE]">
                    National Situation Trends (2007–2026)
                  </h2>
                  <p className="text-[11px] text-[#8C8479]">
                    Annual reported large fires & peak uncontained incidents across U.S. GACCs.
                  </p>
                </div>
                <a
                  href="https://figshare.com/articles/dataset/Dataset_of_United_States_Incident_Management_Situation_Reports_from_2007_to_2026/33406060"
                  target="_blank"
                  rel="noreferrer"
                  className="text-[11px] text-[#C5A880] hover:text-[#D4AF37] flex items-center space-x-1"
                >
                  <span>Figshare</span>
                  <ExternalLink className="w-3 h-3" />
                </a>
              </div>

              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={imsrYearlyData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#2E2721" />
                    <XAxis dataKey="year" tick={{ fill: '#A8A096', fontSize: 10 }} />
                    <YAxis tick={{ fill: '#A8A096', fontSize: 10 }} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#141210', borderColor: '#453A30', fontSize: 11 }}
                    />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Area
                      type="monotone"
                      dataKey="new_large_fires"
                      name="New Large Fires"
                      stroke="#D4AF37"
                      fill="#D4AF37"
                      fillOpacity={0.25}
                    />
                    <Area
                      type="monotone"
                      dataKey="max_uncontained"
                      name="Peak Uncontained"
                      stroke="#E0B589"
                      fill="#E0B589"
                      fillOpacity={0.2}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
              <p className="text-[10px] text-[#8C8479]">
                Citation: {imsrReport?.summary?.citation}
              </p>
            </div>
          </div>

          {/* GACC Regional Resource Peak Summary + Major Wildfires Table */}
          <div className="rounded-2xl p-6 bg-[#1A1714] border border-[#362F28] space-y-4 shadow-xl">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-serif uppercase tracking-widest text-[#F7F3EE]">
                  Historical Wildfire Situation Reports (Dispatch to MA-IMS)
                </h2>
                <p className="text-[11px] text-[#8C8479]">
                  Query 131,971 wildfire situation records and dispatch any case directly into the 6-agent pipeline.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2 text-xs">
                <input
                  type="text"
                  value={imsrGaccFilter}
                  onChange={(e) => setImsrGaccFilter(e.target.value)}
                  placeholder="GACC (e.g. OSCC)"
                  className="w-28 px-2.5 py-1.5 rounded-xl bg-[#12100E] border border-[#362F28]"
                />
                <input
                  type="text"
                  value={imsrYearFilter}
                  onChange={(e) => setImsrYearFilter(e.target.value)}
                  placeholder="Year (e.g. 2025)"
                  className="w-28 px-2.5 py-1.5 rounded-xl bg-[#12100E] border border-[#362F28]"
                />
                <label className="flex items-center space-x-1.5 text-[11px] text-[#D8CEBF]">
                  <input
                    type="checkbox"
                    checked={imsrUncontainedOnly}
                    onChange={(e) => setImsrUncontainedOnly(e.target.checked)}
                  />
                  <span>Uncontained &lt;100%</span>
                </label>
                <input
                  type="text"
                  value={imsrSearch}
                  onChange={(e) => setImsrSearch(e.target.value)}
                  placeholder="Fire name / unit..."
                  className="px-2.5 py-1.5 rounded-xl bg-[#12100E] border border-[#362F28]"
                />
                <button
                  type="button"
                  onClick={loadIMSRReport}
                  className="px-3 py-1.5 rounded-xl bg-[#2B241D] border border-[#4A3D31] text-[#D4AF37] font-semibold cursor-pointer"
                >
                  Filter
                </button>
              </div>
            </div>

            {imsrGaccData.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {imsrGaccData.slice(0, 8).map((g: any) => (
                  <div
                    key={g.gacc}
                    className="px-3 py-1.5 rounded-xl bg-[#12100E] border border-[#2E2721] text-[10px] font-mono"
                  >
                    <span className="text-[#D4AF37] font-bold">{g.gacc}</span> • Peak Personnel:{' '}
                    {Number(g.peak_personnel).toLocaleString()} • Engines: {g.peak_engines}
                  </div>
                ))}
              </div>
            )}

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#2C2620] text-[#8C8479] font-mono text-[10px] uppercase">
                    <th className="py-2 pr-3">Date</th>
                    <th className="py-2 pr-3">GACC</th>
                    <th className="py-2 pr-3">Incident Name</th>
                    <th className="py-2 pr-3">Size (Acres)</th>
                    <th className="py-2 pr-3">Containment</th>
                    <th className="py-2 pr-3">Personnel</th>
                    <th className="py-2 pr-3">Cost</th>
                    <th className="py-2 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#26211C]">
                  {(imsrReport?.wildfires || []).map((wf: any, i: number) => (
                    <tr key={`${wf.row_index}-${i}`} className="hover:bg-[#201C18]">
                      <td className="py-2.5 pr-3 font-mono text-[#A8A096]">{wf.imsr_date}</td>
                      <td className="py-2.5 pr-3 font-mono text-[#D4AF37]">{wf.gacc}</td>
                      <td className="py-2.5 pr-3 font-semibold text-[#F7F3EE]">
                        {wf.fire_name}{' '}
                        <span className="text-[10px] text-[#8C8479] font-mono">({wf.unit})</span>
                      </td>
                      <td className="py-2.5 pr-3 font-mono">{Number(wf.fire_size).toLocaleString()}</td>
                      <td className="py-2.5 pr-3 font-mono text-[#B5C99A]">{wf.percent_containment}%</td>
                      <td className="py-2.5 pr-3 font-mono">{Number(wf.personnel).toLocaleString()}</td>
                      <td className="py-2.5 pr-3 font-mono text-[#C5A880]">{wf.cost_to_date}</td>
                      <td className="py-2.5 text-right">
                        <button
                          type="button"
                          onClick={() => handleDispatchWildfireRow(wf)}
                          className="px-2.5 py-1 rounded-lg bg-[#2B241D] hover:bg-[#3A3026] border border-[#524436] text-[10px] font-bold text-[#D4AF37] cursor-pointer"
                        >
                          Dispatch to Agents
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ================================================================= */}
      {/* TAB 3: MICROSOFT GUIDE (KAGGLE)                                   */}
      {/* ================================================================= */}
      {activeDatasetTab === 'guide' && (
        <div className="space-y-6">
          {guideNotice && (
            <div className="p-3 rounded-xl bg-[#232B24] border border-[#3A4A3C] text-[#B5C99A] text-xs flex items-center space-x-2">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{guideNotice}</span>
            </div>
          )}
          {guideError && (
            <div className="p-3 rounded-xl bg-[#2E1D19] border border-[#523027] text-[#E8A598] text-xs flex items-center space-x-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{guideError}</span>
            </div>
          )}

          {guideReport?.status !== 'loaded' ? (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Kaggle Sync Form */}
              <form
                onSubmit={handleKaggleSync}
                className="rounded-2xl p-6 bg-[#1A1714] border border-[#362F28] space-y-4 shadow-xl"
              >
                <div className="flex items-center space-x-2 text-[#D4AF37]">
                  <KeyRound className="w-4 h-4" />
                  <h2 className="text-sm font-serif uppercase tracking-widest text-[#F7F3EE]">
                    Option 1: Sync via Official Kaggle API
                  </h2>
                </div>
                <p className="text-xs text-[#A8A096] leading-relaxed">
                  Kaggle requires an authenticated API token to download{' '}
                  <span className="font-mono text-[#EAE2D8]">
                    Microsoft/microsoft-security-incident-prediction
                  </span>
                  . Enter your Kaggle username &amp; API key (or leave blank if{' '}
                  <span className="font-mono">~/.kaggle/kaggle.json</span> is configured).
                </p>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  <input
                    type="text"
                    value={kaggleUser}
                    onChange={(e) => setKaggleUser(e.target.value)}
                    placeholder="Kaggle Username"
                    className="px-3 py-2 rounded-xl bg-[#12100E] border border-[#362F28]"
                  />
                  <input
                    type="password"
                    value={kaggleKey}
                    onChange={(e) => setKaggleKey(e.target.value)}
                    placeholder="Kaggle API Key"
                    className="px-3 py-2 rounded-xl bg-[#12100E] border border-[#362F28]"
                  />
                </div>

                <button
                  type="submit"
                  disabled={syncingGuide}
                  className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-[#C5A880] to-[#A37B5C] text-[#141210] font-bold text-xs uppercase tracking-wider cursor-pointer"
                >
                  {syncingGuide ? 'Downloading from Kaggle...' : 'Download Microsoft GUIDE Dataset'}
                </button>
              </form>

              {/* Manual Upload Card */}
              <div className="rounded-2xl p-6 bg-[#1A1714] border border-[#362F28] space-y-4 shadow-xl">
                <div className="flex items-center space-x-2 text-[#C5A880]">
                  <Upload className="w-4 h-4" />
                  <h2 className="text-sm font-serif uppercase tracking-widest text-[#F7F3EE]">
                    Option 2: Upload GUIDE CSV Files
                  </h2>
                </div>
                <p className="text-xs text-[#A8A096] leading-relaxed">
                  If you downloaded <span className="font-mono text-[#EAE2D8]">GUIDE_Train.csv</span>{' '}
                  or <span className="font-mono text-[#EAE2D8]">GUIDE_Test.csv</span> from{' '}
                  <a
                    href="https://www.kaggle.com/datasets/Microsoft/microsoft-security-incident-prediction"
                    target="_blank"
                    rel="noreferrer"
                    className="text-[#D4AF37] underline"
                  >
                    Kaggle
                  </a>
                  , upload it here or copy it into{' '}
                  <span className="font-mono text-[#EAE2D8]">backend/datasets/microsoft_guide/</span>.
                </p>

                <label className="flex flex-col items-center justify-center p-6 rounded-xl border-2 border-dashed border-[#453A30] hover:border-[#C5A880] bg-[#12100E] cursor-pointer transition-colors">
                  <Upload className="w-6 h-6 text-[#C5A880] mb-2" />
                  <span className="text-xs font-semibold text-[#EAE2D8]">
                    Select GUIDE_Train.csv / GUIDE_Test.csv
                  </span>
                  <input
                    type="file"
                    accept=".csv"
                    onChange={handleGuideUpload}
                    className="hidden"
                  />
                </label>

                <div className="text-[10px] font-mono text-[#8C8479]">
                  Expected schema ready: {(guideReport?.expected_schema || []).join(', ')}
                </div>
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Triage Solver */}
              <form
                onSubmit={handleRunGUIDETriage}
                className="rounded-2xl p-6 bg-[#1A1714] border border-[#362F28] space-y-4 shadow-xl"
              >
                <h2 className="text-sm font-serif uppercase tracking-widest text-[#F7F3EE]">
                  SOC IncidentGrade & Remediation Solver
                </h2>
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <input
                    type="text"
                    value={triageForm.alert_title}
                    onChange={(e) => setTriageForm({ ...triageForm, alert_title: e.target.value })}
                    placeholder="Alert Title"
                    className="col-span-2 px-3 py-2 rounded-xl bg-[#12100E] border border-[#362F28]"
                  />
                  <input
                    type="text"
                    value={triageForm.category}
                    onChange={(e) => setTriageForm({ ...triageForm, category: e.target.value })}
                    placeholder="Category"
                    className="px-3 py-2 rounded-xl bg-[#12100E] border border-[#362F28]"
                  />
                  <input
                    type="text"
                    value={triageForm.mitre_techniques}
                    onChange={(e) =>
                      setTriageForm({ ...triageForm, mitre_techniques: e.target.value })
                    }
                    placeholder="MITRE Techniques"
                    className="px-3 py-2 rounded-xl bg-[#12100E] border border-[#362F28]"
                  />
                </div>
                <button
                  type="submit"
                  className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-[#C5A880] to-[#A37B5C] text-[#141210] font-bold text-xs uppercase tracking-wider cursor-pointer"
                >
                  Predict IncidentGrade & Action
                </button>
                {triageResult && (
                  <div className="p-4 rounded-xl bg-[#12100E] border border-[#453A30] text-xs space-y-1">
                    <div className="font-mono font-bold text-[#D4AF37]">
                      Predicted Grade: {triageResult.predicted_incident_grade}
                    </div>
                    <div className="text-[#B5C99A]">
                      Recommended Action: {triageResult.recommended_action_grouped}
                    </div>
                  </div>
                )}
              </form>

              {/* GUIDE Report Chart */}
              <div className="rounded-2xl p-6 bg-[#1A1714] border border-[#362F28] space-y-4 shadow-xl">
                <h2 className="text-sm font-serif uppercase tracking-widest text-[#F7F3EE]">
                  GUIDE Triage Grade Distribution
                </h2>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={Object.entries(guideReport.grade_distribution || {}).map(
                        ([grade, count]) => ({ grade, count })
                      )}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#2E2721" />
                      <XAxis dataKey="grade" tick={{ fill: '#A8A096', fontSize: 11 }} />
                      <YAxis tick={{ fill: '#A8A096', fontSize: 11 }} />
                      <Tooltip
                        contentStyle={{ backgroundColor: '#141210', borderColor: '#453A30', fontSize: 11 }}
                      />
                      <Bar dataKey="count" fill="#C5A880" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ================================================================= */}
      {/* TAB 4: UCI SERVICENOW & HYBRID S_hyb ABLATION (REVIEW 2)          */}
      {/* ================================================================= */}
      {activeDatasetTab === 'uci_hybrid' && (
        <div className="space-y-6">
          <div className="rounded-2xl p-6 bg-[#1A1714] border border-[#362F28] space-y-4 shadow-xl">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#2C2620] pb-3">
              <div>
                <h2 className="text-sm font-serif uppercase tracking-widest text-[#F7F3EE]">
                  UCI ServiceNow Audit &amp; 5-Split Hybrid Ablation (Review 2 Criterion 3)
                </h2>
                <p className="text-[11px] text-[#8C8479]">
                  {hybridBenchmark?.audit_summary?.citation}
                </p>
              </div>
              <button
                type="button"
                disabled={runningBenchmark}
                onClick={() => loadHybridBenchmark(true)}
                className="px-4 py-2 rounded-xl bg-gradient-to-r from-[#C5A880] to-[#A37B5C] text-[#141210] font-bold text-xs uppercase tracking-wider cursor-pointer shrink-0"
              >
                {runningBenchmark ? 'Running 5-Split Grid Search...' : 'Re-Run 5-Split Ablation'}
              </button>
            </div>

            {hybridBenchmark?.audit_summary && (
              <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs font-mono">
                <div className="p-3 rounded-xl bg-[#12100E] border border-[#2E2721]">
                  <div className="text-[10px] text-[#8C8479]">Unique Incidents</div>
                  <div className="text-lg font-bold text-[#F7F3EE]">
                    {hybridBenchmark.audit_summary.unique_incidents?.toLocaleString()}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-[#12100E] border border-[#2E2721]">
                  <div className="text-[10px] text-[#8C8479]">Total Events (36 Attrs)</div>
                  <div className="text-lg font-bold text-[#D4AF37]">
                    {hybridBenchmark.audit_summary.total_events?.toLocaleString()}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-[#12100E] border border-[#2E2721]">
                  <div className="text-[10px] text-[#8C8479]">2-Level Ontology Tree</div>
                  <div className="text-lg font-bold text-[#C5A880]">
                    {hybridBenchmark.audit_summary.ontology_2level_tree?.unique_categories} cats →{' '}
                    {hybridBenchmark.audit_summary.ontology_2level_tree?.unique_subcategories} subs
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-[#12100E] border border-[#2E2721]">
                  <div className="text-[10px] text-[#8C8479]">Derived Cache (N=24,918, d=384)</div>
                  <div className="text-lg font-bold text-[#B5C99A]">
                    {hybridBenchmark.cost_analysis_N24918?.cache_memory_mb_derived} MB
                  </div>
                </div>
              </div>
            )}

            {hybridBenchmark?.audit_summary?.anonymised_text_audit && (
              <div className="p-3.5 rounded-xl bg-[#12100E] border border-[#453A30] text-xs text-[#D8CEBF]">
                <span className="font-mono font-bold text-[#E0B589]">UCI Text Audit Finding: </span>
                {hybridBenchmark.audit_summary.anonymised_text_audit.finding}
              </div>
            )}
          </div>

          {/* 4-Row Ablation Tables (UCI + NL Paraphrase m=0) */}
          {(['uci_servicenow_5split', 'nl_paraphrase_5split'] as const).map((trackKey) => {
            const track = hybridBenchmark?.[trackKey];
            if (!track?.ablation_table) return null;
            return (
              <div
                key={trackKey}
                className="rounded-2xl p-6 bg-[#1A1714] border border-[#362F28] space-y-4 shadow-xl"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#2C2620] pb-3">
                  <div>
                    <h3 className="text-sm font-serif uppercase tracking-widest text-[#F7F3EE]">
                      {trackKey === 'uci_servicenow_5split'
                        ? `Track A: UCI ServiceNow 5-Split Ablation (N=${track.num_incidents})`
                        : `Track B: Natural-Language Paraphrase m=0 Recovery (N=${track.num_incidents})`}
                    </h3>
                    <p className="text-[11px] font-mono text-[#8C8479]">
                      Grid-Search Optimal α* = {track.best_alpha} | w_k* = [{(track.best_weights || []).join(', ')}] | Δ MRR@5 vs Baseline ={' '}
                      <span className="text-[#B5C99A] font-bold">
                        {track.delta_mrr5_vs_baseline >= 0 ? '+' : ''}
                        {track.delta_mrr5_vs_baseline}
                      </span>
                    </p>
                  </div>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-center">
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs font-mono">
                      <thead>
                        <tr className="border-b border-[#2C2620] text-[#8C8479] text-[10px] uppercase">
                          <th className="py-2 pr-3">Ablation Row</th>
                          <th className="py-2 pr-3">MRR@5 (mean ± std)</th>
                          <th className="py-2 pr-3">Recall@1</th>
                          <th className="py-2 pr-3">Recall@5</th>
                          <th className="py-2">m=0 MRR@5</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#26211C]">
                        {track.ablation_table.map((row: any, idx: number) => (
                          <tr key={idx} className="hover:bg-[#201C18]">
                            <td className="py-2.5 pr-3 text-[#EAE2D8] font-sans font-medium">
                              {row.variant}
                            </td>
                            <td className="py-2.5 pr-3 text-[#D4AF37] font-bold">
                              {row.mrr_at_5_mean.toFixed(4)} ± {row.mrr_at_5_std.toFixed(4)}
                            </td>
                            <td className="py-2.5 pr-3">{row.recall_at_1_mean.toFixed(4)}</td>
                            <td className="py-2.5 pr-3 text-[#B5C99A]">{row.recall_at_5_mean.toFixed(4)}</td>
                            <td className="py-2.5">{row.mrr5_m0_subset.toFixed(4)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  <div className="h-56">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={track.ablation_table.map((r: any, i: number) => ({
                          name: i === 0 ? 'Baseline' : i === 1 ? 'Text Only' : i === 2 ? 'Fitted w_k' : 'Full S_hyb',
                          MRR5: r.mrr_at_5_mean,
                          Recall5: r.recall_at_5_mean,
                        }))}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#2E2721" />
                        <XAxis dataKey="name" tick={{ fill: '#A8A096', fontSize: 11 }} />
                        <YAxis domain={[0, 1]} tick={{ fill: '#A8A096', fontSize: 10 }} />
                        <Tooltip
                          contentStyle={{ backgroundColor: '#141210', borderColor: '#453A30', fontSize: 11 }}
                        />
                        <Legend wrapperStyle={{ fontSize: 11 }} />
                        <Bar dataKey="MRR5" fill="#D4AF37" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="Recall5" fill="#B5C99A" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>
            );
          })}

          {/* Empirical 3x3 Impact x Urgency -> Priority Matrix (Stage 4) + Cost Table */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="rounded-2xl p-6 bg-[#1A1714] border border-[#362F28] space-y-3 shadow-xl">
              <h3 className="text-sm font-serif uppercase tracking-widest text-[#F7F3EE]">
                Stage 4 Empirical Matrix g(impact, urgency) from UCI Log
              </h3>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs font-mono">
                  <thead>
                    <tr className="border-b border-[#2C2620] text-[#8C8479] text-[10px] uppercase">
                      <th className="py-2 pr-3">Impact</th>
                      <th className="py-2 pr-3">Urgency</th>
                      <th className="py-2 pr-3">Dominant Priority</th>
                      <th className="py-2">Incidents</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#26211C]">
                    {(hybridBenchmark?.audit_summary?.impact_urgency_priority_matrix || []).map(
                      (cell: any, idx: number) => (
                        <tr key={idx}>
                          <td className="py-2 pr-3">{cell.impact}</td>
                          <td className="py-2 pr-3">{cell.urgency}</td>
                          <td className="py-2 pr-3 text-[#D4AF37] font-bold">
                            {cell.dominant_priority}
                          </td>
                          <td className="py-2 text-[#A8A096]">{cell.count.toLocaleString()}</td>
                        </tr>
                      )
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="rounded-2xl p-6 bg-[#1A1714] border border-[#362F28] space-y-3 shadow-xl">
              <h3 className="text-sm font-serif uppercase tracking-widest text-[#F7F3EE]">
                Derived Compute &amp; Memory Cost (Slide 19, N = 24,918)
              </h3>
              {hybridBenchmark?.cost_analysis_N24918 && (
                <div className="space-y-2 text-xs font-mono">
                  <div className="flex justify-between p-2.5 rounded-xl bg-[#12100E] border border-[#2E2721]">
                    <span className="text-[#A8A096]">4-Tuple Comparisons (4N)</span>
                    <span className="text-[#F7F3EE]">
                      {hybridBenchmark.cost_analysis_N24918.field_comparisons_4N.toLocaleString()}
                    </span>
                  </div>
                  <div className="flex justify-between p-2.5 rounded-xl bg-[#12100E] border border-[#2E2721]">
                    <span className="text-[#A8A096]">Cosine Multiply-Adds (N·d)</span>
                    <span className="text-[#F7F3EE]">
                      {hybridBenchmark.cost_analysis_N24918.cosine_multiply_adds_Nd.toLocaleString()}
                    </span>
                  </div>
                  <div className="flex justify-between p-2.5 rounded-xl bg-[#12100E] border border-[#2E2721]">
                    <span className="text-[#A8A096]">Encoder Pass (L=64 tokens)</span>
                    <span className="text-[#D4AF37]">
                      {hybridBenchmark.cost_analysis_N24918.encoder_gflops_per_query_L64} GFLOPs
                    </span>
                  </div>
                  <div className="flex justify-between p-2.5 rounded-xl bg-[#12100E] border border-[#2E2721]">
                    <span className="text-[#A8A096]">Cache + Encoder Footprint (fp32)</span>
                    <span className="text-[#B5C99A]">
                      {hybridBenchmark.cost_analysis_N24918.cache_memory_mb_derived} MB +{' '}
                      {hybridBenchmark.cost_analysis_N24918.encoder_memory_mb_fp32} MB
                    </span>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
