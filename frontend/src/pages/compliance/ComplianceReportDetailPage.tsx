import React, { useEffect, useState, useMemo } from 'react';
import { useParams, Link } from 'react-router-dom';
import { complianceApi } from '../../api/complianceApi';
import {
  ComplianceReportResponse,
  ComplianceFindingResponse,
} from '../../types/compliance';
import { StatusBadge } from '../../components/common/StatusBadge';
import { Button } from '../../components/common/Button';
import { LoadingSpinner } from '../../components/common/LoadingSpinner';
import { ErrorAlert } from '../../components/common/ErrorAlert';
import { getErrorMessage } from '../../api/client';
import {
  aggregateEvidenceReferences,
  buildExecutiveSummaryPoints,
  buildFinalRecommendation,
  buildPrioritizedChecklist,
  classifyEvidenceMatch,
  cleanRequirementTitle,
  dedupePoints,
  formatCategoryLabel,
  formatDocumentType,
  stripPageReferences,
  toBriefPoints,
} from '../../utils/compliancePresentation';
import {
  ArrowLeft,
  Sparkles,
  AlertTriangle,
  FileText,
  Printer,
  Clock,
  Layers,
  ChevronDown,
  ChevronUp,
  Search,
  CheckCircle2,
  XCircle,
  HelpCircle,
  AlertOctagon,
  ListOrdered,
  FileSpreadsheet,
  Upload,
  ShieldCheck,
  ShieldAlert,
  ArrowRight,
  Info,
  BookmarkCheck,
} from 'lucide-react';

export const ComplianceReportDetailPage: React.FC = () => {
  const { reportId } = useParams<{ reportId: string }>();
  const [report, setReport] = useState<ComplianceReportResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedFindings, setExpandedFindings] = useState<Record<string, boolean>>({});
  const [expandedClauses, setExpandedClauses] = useState<Record<string, boolean>>({});
  const [expandedExcerpts, setExpandedExcerpts] = useState<Record<string, boolean>>({});
  const [showAllEvidence, setShowAllEvidence] = useState(false);

  // Search, Filter & Sort States (preserved)
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [categoryFilter, setCategoryFilter] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [sortBy, setSortBy] = useState<'PRIORITY' | 'ID' | 'STATUS'>('PRIORITY');

  useEffect(() => {
    async function fetchReport() {
      if (!reportId) return;
      setLoading(true);
      setError(null);
      try {
        const data = await complianceApi.getReport(reportId);
        setReport(data);
        const initialExpanded: Record<string, boolean> = {};
        data.findings.forEach((f) => {
          initialExpanded[f.id] = true;
        });
        setExpandedFindings(initialExpanded);
      } catch (err: unknown) {
        setError(getErrorMessage(err));
      } finally {
        setLoading(false);
      }
    }
    fetchReport();
  }, [reportId]);

  const toggleFinding = (id: string) => {
    setExpandedFindings((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const toggleAllFindings = (expand: boolean) => {
    if (!report) return;
    const next: Record<string, boolean> = {};
    report.findings.forEach((f) => {
      next[f.id] = expand;
    });
    setExpandedFindings(next);
  };

  const toggleClause = (id: string) => {
    setExpandedClauses((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const toggleExcerpt = (key: string) => {
    setExpandedExcerpts((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const handlePrint = () => {
    window.print();
  };

  const filteredFindings = useMemo(() => {
    if (!report) return [];

    return report.findings
      .filter((f) => {
        if (statusFilter !== 'ALL' && f.status !== statusFilter) {
          return false;
        }

        const cat = (f.category || f.rule_type || '').toUpperCase();
        if (categoryFilter !== 'ALL' && cat !== categoryFilter.toUpperCase()) {
          return false;
        }

        if (searchQuery.trim()) {
          const q = searchQuery.toLowerCase();
          const matchTitle = (f.title || f.requirement_description || '').toLowerCase().includes(q);
          const matchClause = (f.original_clause || '').toLowerCase().includes(q);
          const matchReason = (f.reason || '').toLowerCase().includes(q);
          const matchExp = (f.ai_explanation || '').toLowerCase().includes(q);
          const matchId = (f.requirement_id || '').toLowerCase().includes(q);
          return matchTitle || matchClause || matchReason || matchExp || matchId;
        }

        return true;
      })
      .sort((a, b) => {
        if (sortBy === 'PRIORITY') {
          const rank = (f: ComplianceFindingResponse) => {
            if (f.status === 'FAIL' && f.is_mandatory) return 1;
            if (f.status === 'FAIL') return 2;
            if (f.status === 'MISSING_EVIDENCE' && f.is_mandatory) return 3;
            if (f.status === 'MISSING_EVIDENCE') return 4;
            if (f.status === 'NEEDS_REVIEW') return 5;
            if (f.status === 'PASS') return 6;
            return 7;
          };
          return rank(a) - rank(b);
        } else if (sortBy === 'ID') {
          return a.requirement_id.localeCompare(b.requirement_id);
        } else {
          return a.status.localeCompare(b.status);
        }
      });
  }, [report, statusFilter, categoryFilter, searchQuery, sortBy]);

  const counts = useMemo(() => {
    if (!report) {
      return { total: 0, pass: 0, fail: 0, missing: 0, review: 0, notApplicable: 0 };
    }
    const pass = report.status_counts?.pass ?? report.findings.filter((f) => f.status === 'PASS').length;
    const fail = report.status_counts?.fail ?? report.findings.filter((f) => f.status === 'FAIL').length;
    const missing =
      report.status_counts?.missing_evidence ??
      report.findings.filter((f) => f.status === 'MISSING_EVIDENCE').length;
    const review =
      report.status_counts?.needs_review ??
      report.findings.filter((f) => f.status === 'NEEDS_REVIEW').length;
    const notApplicable =
      report.status_counts?.not_applicable ??
      report.findings.filter((f) => f.status === 'NOT_APPLICABLE').length;
    return {
      total: report.findings.length,
      pass,
      fail,
      missing,
      review,
      notApplicable,
    };
  }, [report]);

  const executiveBullets = useMemo(
    () => (report ? buildExecutiveSummaryPoints(report, counts) : []),
    [report, counts]
  );

  const evidenceReferences = useMemo(
    () => (report ? aggregateEvidenceReferences(report) : []),
    [report]
  );

  const actionChecklist = useMemo(
    () => (report ? buildPrioritizedChecklist(report) : []),
    [report]
  );

  const finalRecommendation = useMemo(
    () => (report ? buildFinalRecommendation(report, counts) : null),
    [report, counts]
  );

  if (loading) {
    return <LoadingSpinner message="Loading compliance evaluation report..." />;
  }

  if (!report) {
    return (
      <div className="space-y-4">
        <Link
          to="/compliance/reports"
          className="inline-flex items-center gap-1 text-sm text-blue-600 hover:underline"
        >
          <ArrowLeft className="w-4 h-4" /> Back to Reports List
        </Link>
        <ErrorAlert message={error || 'Report not found or unauthorized.'} />
      </div>
    );
  }

  const missingDocs = report.missing_documents || [];
  const comparisons = report.technical_financial_comparisons || [];
  const limitations = report.limitations || [];
  const docCoverage = report.document_coverage;

  const numericScore =
    report.overall_score !== null && report.overall_score !== undefined
      ? Math.max(0, Math.min(100, Number(report.overall_score)))
      : null;

  const scoreAccentClass =
    numericScore === null
      ? 'text-slate-800 bg-slate-100'
      : numericScore >= 80
      ? 'text-emerald-700 bg-emerald-600'
      : numericScore >= 50
      ? 'text-amber-700 bg-amber-500'
      : 'text-rose-700 bg-rose-600';

  const evaluatedDate = new Date(report.created_at).toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });

  const visibleEvidence = showAllEvidence ? evidenceReferences : evidenceReferences.slice(0, 6);

  return (
    <div className="space-y-6 w-full max-w-6xl mx-auto print:max-w-none print:space-y-5 print:p-0">
      {/* Top Action Bar (Hidden in Print) */}
      <div className="flex flex-wrap items-center justify-between gap-3 print:hidden">
        <Link
          to="/compliance/reports"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="w-4 h-4" /> Back to Compliance History
        </Link>

        <div className="flex items-center gap-2.5">
          <Link to={`/tenders/${report.tender_id}`}>
            <Button variant="outline" size="sm">
              View Tender Notice
            </Button>
          </Link>
          <Button
            variant="outline"
            size="sm"
            icon={<Printer className="w-4 h-4" />}
            onClick={handlePrint}
          >
            Print / Export Official Audit PDF
          </Button>
        </div>
      </div>

      {/* Print-Only Formal Header */}
      <div className="hidden print:block border-b-2 border-slate-800 pb-3 mb-4">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-xl font-bold text-slate-900">
              TenderBid AI — Official Tender Compliance Evaluation Report
            </h1>
            <p className="text-xs text-slate-600 mt-0.5">
              Generated on {evaluatedDate} • Rule Engine {report.rule_engine_version || 'v1.0.0'}
            </p>
          </div>
          <StatusBadge status={report.overall_status} size="md" />
        </div>
      </div>

      {error && <ErrorAlert message={error} onDismiss={() => setError(null)} />}

      {/* Scope Limitations Alert */}
      {limitations.length > 0 && (
        <div className="p-4 rounded-2xl bg-amber-50 border border-amber-300 text-amber-950">
          <div className="flex items-start gap-2.5">
            <AlertOctagon className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-amber-950">
                Evaluation Scope Notice
              </p>
              <ul className="list-disc list-inside text-xs mt-1 space-y-1 text-amber-900">
                {limitations.map((lim, lIdx) => (
                  <li key={lIdx}>{stripPageReferences(lim)}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}

      {/* =================================================================== */}
      {/* SECTION 1: Tender Evaluation Overview                               */}
      {/* =================================================================== */}
      <section
        aria-labelledby="section-overview"
        className="bg-white rounded-2xl border border-slate-200 p-6 sm:p-7 shadow-xs space-y-6 print:shadow-none print:break-inside-avoid"
      >
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Section 1 • Tender Evaluation Overview
              </span>
              {docCoverage && (
                <span className="text-xs font-medium text-slate-600 bg-slate-100 px-2.5 py-0.5 rounded-full">
                  {docCoverage.indexed_documents}/{docCoverage.total_documents} Tender Docs Indexed
                </span>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <StatusBadge status={report.overall_status} size="lg" />
            </div>

            <div className="flex flex-wrap items-center gap-4 text-xs text-slate-500">
              <span className="inline-flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5 text-slate-400" />
                Evaluated: <strong className="text-slate-700 font-medium">{evaluatedDate}</strong>
              </span>
              <span>•</span>
              <span>
                Rule Engine: <strong className="text-slate-700 font-medium">{report.rule_engine_version || 'v1.0.0'}</strong>
              </span>
            </div>
          </div>

          {/* Visually Prominent Eligibility Score */}
          {numericScore !== null && (
            <div className="bg-slate-50 border border-slate-200 rounded-2xl p-5 min-w-[230px] print:bg-white">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Overall Eligibility Score
              </p>
              <div className="flex items-baseline gap-2 mt-1">
                <span className={`text-4xl font-extrabold tracking-tight bg-transparent ${scoreAccentClass.split(' ')[0]}`}>
                  {numericScore.toFixed(0)}%
                </span>
                <span className="text-xs text-slate-500 font-medium">
                  ({counts.pass} of {counts.total} passed)
                </span>
              </div>
              <div className="w-full h-2 bg-slate-200 rounded-full overflow-hidden mt-3">
                <div
                  className={`h-full rounded-full transition-all ${scoreAccentClass.split(' ')[1]}`}
                  style={{ width: `${numericScore}%` }}
                />
              </div>
            </div>
          )}
        </div>

        {/* Summary Metric Cards */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 pt-2 border-t border-slate-100">
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <p className="text-xs font-medium text-slate-500">Total Requirements</p>
            <p className="text-2xl font-bold text-slate-900 mt-1">{counts.total}</p>
          </div>
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-4">
            <p className="text-xs font-medium text-emerald-700 flex items-center gap-1">
              <CheckCircle2 className="w-3.5 h-3.5" /> Passed
            </p>
            <p className="text-2xl font-bold text-emerald-700 mt-1">{counts.pass}</p>
          </div>
          <div className="rounded-xl border border-rose-200 bg-rose-50/60 p-4">
            <p className="text-xs font-medium text-rose-700 flex items-center gap-1">
              <XCircle className="w-3.5 h-3.5" /> Failed
            </p>
            <p className="text-2xl font-bold text-rose-700 mt-1">{counts.fail}</p>
          </div>
          <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4">
            <p className="text-xs font-medium text-amber-800 flex items-center gap-1">
              <AlertTriangle className="w-3.5 h-3.5" /> Missing
            </p>
            <p className="text-2xl font-bold text-amber-700 mt-1">{counts.missing}</p>
          </div>
          <div className="rounded-xl border border-blue-200 bg-blue-50/60 p-4 col-span-2 sm:col-span-1">
            <p className="text-xs font-medium text-blue-700 flex items-center gap-1">
              <HelpCircle className="w-3.5 h-3.5" /> Needs Review
            </p>
            <p className="text-2xl font-bold text-blue-700 mt-1">{counts.review}</p>
          </div>
        </div>
      </section>

      {/* =================================================================== */}
      {/* SECTION 2: Executive Summary                                        */}
      {/* =================================================================== */}
      {executiveBullets.length > 0 && (
        <section
          aria-labelledby="section-executive-summary"
          className="bg-white rounded-2xl border border-slate-200 p-6 sm:p-7 shadow-xs space-y-3 print:shadow-none print:break-inside-avoid"
        >
          <div className="flex items-center justify-between">
            <h2
              id="section-executive-summary"
              className="text-base font-bold text-slate-900 flex items-center gap-2"
            >
              <Sparkles className="w-5 h-5 text-blue-600" />
              Analysis Summary
            </h2>
            <span className="text-xs font-medium text-slate-400">Key Evaluation Takeaways</span>
          </div>

          <ul className="space-y-2 text-sm text-slate-700">
            {executiveBullets.map((point, idx) => (
              <li key={idx} className="flex items-start gap-2.5 leading-relaxed">
                <span className="w-1.5 h-1.5 rounded-full bg-blue-600 mt-2 shrink-0" />
                <span>{point}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* =================================================================== */}
      {/* SECTION 3: Missing Documents                                        */}
      {/* =================================================================== */}
      <section
        aria-labelledby="section-missing-documents"
        className="bg-white rounded-2xl border border-slate-200 p-6 sm:p-7 shadow-xs space-y-4 print:shadow-none"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2
              id="section-missing-documents"
              className="text-base font-bold text-slate-900 flex items-center gap-2"
            >
              <AlertTriangle
                className={`w-5 h-5 ${missingDocs.length > 0 ? 'text-amber-600' : 'text-emerald-600'}`}
              />
              Missing Documents ({missingDocs.length})
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              {missingDocs.length > 0
                ? 'Required documents not verified in your Company Document Vault'
                : 'All detected mandatory document proofs are accounted for'}
            </p>
          </div>
        </div>

        {missingDocs.length === 0 ? (
          <div className="p-4 rounded-xl bg-emerald-50/60 border border-emerald-200 text-xs text-emerald-900 flex items-center gap-2.5">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>No missing mandatory documents were flagged in this evaluation.</span>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {missingDocs.map((item, idx) => {
              const priorityBadge =
                item.priority === 'CRITICAL'
                  ? 'bg-rose-100 text-rose-800 border-rose-200'
                  : item.priority === 'HIGH'
                  ? 'bg-amber-100 text-amber-900 border-amber-200'
                  : 'bg-slate-100 text-slate-700 border-slate-200';

              return (
                <div
                  key={idx}
                  className="p-5 rounded-xl bg-amber-50/40 border border-amber-200 flex flex-col justify-between gap-4 print:break-inside-avoid"
                >
                  <div className="space-y-3">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-bold text-slate-900">
                          {item.document_name}
                        </h3>
                        <p className="text-xs font-medium text-amber-800 mt-0.5">
                          Status: Missing
                        </p>
                      </div>
                      <span
                        className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full border uppercase tracking-wide shrink-0 ${priorityBadge}`}
                      >
                        {item.priority || (item.is_mandatory ? 'HIGH' : 'MEDIUM')} Priority
                      </span>
                    </div>

                    <ul className="space-y-1.5 text-xs text-slate-700">
                      <li className="flex items-start gap-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-amber-500 mt-1.5 shrink-0" />
                        <span>{stripPageReferences(item.why_required)}</span>
                      </li>
                      <li className="flex items-start gap-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-amber-500 mt-1.5 shrink-0" />
                        <span>
                          {item.available_doc_checked
                            ? `Vault check: ${stripPageReferences(item.available_doc_checked)}`
                            : 'Not found in your Company Document Vault.'}
                        </span>
                      </li>
                      <li className="flex items-start gap-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-amber-500 mt-1.5 shrink-0" />
                        <span className="font-medium text-slate-900">
                          {stripPageReferences(item.action_to_resolve)}
                        </span>
                      </li>
                    </ul>
                  </div>

                  <div className="pt-3 border-t border-amber-200/70 flex items-center justify-end print:hidden">
                    <Link to="/vault">
                      <Button size="sm" variant="primary" icon={<Upload className="w-3.5 h-3.5" />}>
                        Upload Document
                      </Button>
                    </Link>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Optional Numerical Comparison Summary (preserved cleanly when present) */}
      {comparisons.length > 0 && (
        <section className="bg-white rounded-2xl border border-slate-200 p-6 sm:p-7 shadow-xs space-y-4 print:shadow-none print:break-inside-avoid">
          <div>
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <FileSpreadsheet className="w-5 h-5 text-blue-600" />
              Technical &amp; Financial Threshold Comparison
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Verified company figures compared against stated tender thresholds
            </p>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-200">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 font-semibold">
                <tr>
                  <th className="p-3">Parameter</th>
                  <th className="p-3">Tender Requirement</th>
                  <th className="p-3">Company Record</th>
                  <th className="p-3">Variance</th>
                  <th className="p-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {comparisons.map((c, cIdx) => (
                  <tr key={cIdx} className="hover:bg-slate-50/50">
                    <td className="p-3 font-semibold text-slate-900">
                      {c.parameter}
                      {c.source && (
                        <span className="block text-[11px] text-slate-400 font-normal">
                          {stripPageReferences(c.source)}
                        </span>
                      )}
                    </td>
                    <td className="p-3 text-slate-700">{c.required_value}</td>
                    <td className="p-3 text-slate-900 font-medium">{c.observed_value}</td>
                    <td className="p-3 font-medium">
                      <span
                        className={
                          c.difference.startsWith('-')
                            ? 'text-rose-600'
                            : c.difference.startsWith('+')
                            ? 'text-emerald-600'
                            : 'text-slate-600'
                        }
                      >
                        {c.difference}
                      </span>
                    </td>
                    <td className="p-3">
                      <StatusBadge status={c.status} size="sm" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* =================================================================== */}
      {/* SECTION 4: Compliance Analysis – Requirement by Requirement         */}
      {/* =================================================================== */}
      <section aria-labelledby="section-requirements" className="space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2
              id="section-requirements"
              className="text-lg font-bold text-slate-900 flex items-center gap-2"
            >
              <Layers className="w-5 h-5 text-blue-600" />
              Compliance Analysis — Requirement by Requirement ({filteredFindings.length} of {report.findings.length})
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Clear breakdown of what each requirement asks for, your company status, risk, and next action
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs print:hidden">
            <button
              type="button"
              onClick={() => toggleAllFindings(true)}
              className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 font-medium"
            >
              Expand All
            </button>
            <button
              type="button"
              onClick={() => toggleAllFindings(false)}
              className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 font-medium"
            >
              Collapse All
            </button>
            <span className="text-slate-500 font-medium ml-1">Sort:</span>
            <select
              aria-label="Sort requirements"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as 'PRIORITY' | 'ID' | 'STATUS')}
              className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white text-slate-800"
            >
              <option value="PRIORITY">Priority &amp; Risk</option>
              <option value="ID">Requirement ID</option>
              <option value="STATUS">Compliance Status</option>
            </select>
          </div>
        </div>

        {/* Search & Filter Bar (Hidden in Print) */}
        <div className="bg-white p-4 rounded-2xl border border-slate-200 flex flex-col sm:flex-row items-center gap-3 print:hidden">
          <div className="relative flex-1 w-full">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              placeholder="Search requirements, clauses, or keywords..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-9 pr-4 py-2 text-xs rounded-xl border border-slate-300 bg-white focus:outline-none focus:ring-2 focus:ring-blue-100"
            />
          </div>

          <div className="flex items-center gap-2 w-full sm:w-auto">
            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-xl border border-slate-300 px-3 py-2 text-xs bg-white text-slate-800 focus:outline-none w-full sm:w-auto"
            >
              <option value="ALL">All Statuses</option>
              <option value="PASS">Passed Only</option>
              <option value="FAIL">Failed Only</option>
              <option value="MISSING_EVIDENCE">Missing Only</option>
              <option value="NEEDS_REVIEW">Needs Review</option>
              <option value="NOT_APPLICABLE">Not Applicable</option>
            </select>

            <select
              aria-label="Filter by category"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="rounded-xl border border-slate-300 px-3 py-2 text-xs bg-white text-slate-800 focus:outline-none w-full sm:w-auto"
            >
              <option value="ALL">All Categories</option>
              <option value="FINANCIAL">Financial (Turnover)</option>
              <option value="ELIGIBILITY">Eligibility (Experience)</option>
              <option value="CERTIFICATES">Certifications (ISO)</option>
              <option value="MANDATORY_DOCUMENTS">Mandatory Documents</option>
              <option value="DEADLINE">Deadlines</option>
              <option value="COMMERCIAL">Commercial (EMD)</option>
              <option value="TECHNICAL">Technical Specs</option>
              <option value="LEGAL">Legal &amp; Statutory</option>
              <option value="SUBMISSION">Submission Forms</option>
            </select>
          </div>
        </div>

        {/* Requirement Cards */}
        {filteredFindings.length === 0 ? (
          <div className="p-8 text-center bg-white rounded-2xl border border-slate-200 text-slate-500 text-sm">
            No requirements match the selected filter criteria.
          </div>
        ) : (
          <div className="space-y-4">
            {filteredFindings.map((finding) => {
              const isExpanded = expandedFindings[finding.id] ?? true;
              const reqName = cleanRequirementTitle(finding);
              const categoryLabel = formatCategoryLabel(finding.category || finding.rule_type);

              const rawClause = stripPageReferences(
                finding.original_clause || finding.requirement_description
              );
              const isLongClause = rawClause.length > 200;
              const isClauseExpanded = expandedClauses[finding.id] ?? false;
              const displayedClause =
                isLongClause && !isClauseExpanded ? `${rawClause.slice(0, 200).trim()}...` : rawClause;

              const tenderRequiresPoints = dedupePoints(
                [
                  ...toBriefPoints(finding.plain_english_interpretation, 2),
                  ...toBriefPoints(finding.specific_condition, 2),
                  finding.requirement_description !== reqName ? finding.requirement_description : null,
                ],
                3
              );

              const companyStatusPoints = dedupePoints(
                [
                  finding.applicable_company_info && finding.applicable_company_info !== 'Company Profile Record'
                    ? finding.applicable_company_info
                    : null,
                  finding.company_evidence
                    ? `Company document checked: ${finding.company_evidence}`
                    : finding.status === 'MISSING_EVIDENCE'
                    ? 'No matching valid document found in the company vault.'
                    : null,
                ],
                3
              );

              const evaluationPoints = dedupePoints(
                [
                  ...toBriefPoints(finding.reason, 2),
                  ...toBriefPoints(finding.comparison_evaluation, 2),
                  finding.evidence_gap && finding.status !== 'PASS'
                    ? `Gap: ${finding.evidence_gap}`
                    : null,
                ],
                3
              );

              const impactPoints = dedupePoints(
                [
                  finding.risk_and_consequence
                    ? finding.risk_and_consequence
                    : finding.status === 'PASS'
                    ? 'Requirement satisfied; no compliance risk identified.'
                    : finding.is_mandatory
                    ? 'May lead to technical disqualification if unresolved.'
                    : 'May affect optional evaluation score or review.',
                ],
                2
              );

              const actionPoints = dedupePoints(
                [
                  ...toBriefPoints(finding.recommended_action, 2),
                  ...toBriefPoints(finding.ai_explanation, 2),
                ].filter((pt) => {
                  const ptLower = pt.toLowerCase();
                  return !evaluationPoints.some((ev) => ev.toLowerCase() === ptLower);
                }),
                3
              );

              const citations = finding.evidence_citations || [];

              return (
                <div
                  key={finding.id}
                  className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden print:shadow-none print:break-inside-avoid"
                >
                  {/* Requirement Card Header */}
                  <div
                    onClick={() => toggleFinding(finding.id)}
                    className="p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 cursor-pointer hover:bg-slate-50/70 transition-colors"
                  >
                    <div className="space-y-1.5 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-xs px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-700 font-medium border border-blue-100">
                          {categoryLabel}
                        </span>
                        {finding.is_mandatory ? (
                          <span className="text-[11px] font-semibold uppercase tracking-wide px-2.5 py-0.5 rounded-full bg-rose-50 text-rose-700 border border-rose-200">
                            Mandatory
                          </span>
                        ) : (
                          <span className="text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-600 border border-slate-200">
                            Optional
                          </span>
                        )}
                        <span className="text-[11px] font-mono text-slate-400">
                          {finding.requirement_id}
                        </span>
                      </div>
                      <h3 className="text-base font-bold text-slate-900">{reqName}</h3>
                    </div>

                    <div className="flex items-center gap-3 shrink-0">
                      <StatusBadge status={finding.status} isMandatory={finding.is_mandatory} />
                      <button
                        type="button"
                        aria-label={isExpanded ? 'Collapse requirement' : 'Expand requirement'}
                        className="text-slate-400 p-1 print:hidden"
                      >
                        {isExpanded ? (
                          <ChevronUp className="w-5 h-5" />
                        ) : (
                          <ChevronDown className="w-5 h-5" />
                        )}
                      </button>
                    </div>
                  </div>

                  {/* Requirement Body (always visible in print) */}
                  <div
                    className={`${
                      isExpanded ? 'block' : 'hidden print:block'
                    } px-5 pb-5 pt-3 border-t border-slate-100 space-y-4`}
                  >
                    {/* Original Tender Clause (Expandable if lengthy) */}
                    <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 text-xs space-y-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-slate-600 uppercase tracking-wider text-[11px]">
                          Original Tender Clause
                          {finding.tender_source
                            ? ` • ${stripPageReferences(finding.tender_source)}`
                            : ''}
                        </span>
                        {isLongClause && (
                          <button
                            type="button"
                            onClick={() => toggleClause(finding.id)}
                            className="text-blue-600 hover:underline font-medium text-[11px] print:hidden"
                          >
                            {isClauseExpanded ? 'Show less' : 'Show full clause'}
                          </button>
                        )}
                      </div>
                      <p className="text-slate-700 italic leading-relaxed">
                        &ldquo;{displayedClause}&rdquo;
                      </p>
                    </div>

                    {/* Point-wise Structured Breakdown */}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                      {/* What the tender requires */}
                      <div className="p-4 rounded-xl bg-white border border-slate-200 space-y-2">
                        <p className="font-bold text-slate-800 text-xs">What the tender requires</p>
                        <ul className="space-y-1.5 text-slate-700">
                          {(tenderRequiresPoints.length > 0
                            ? tenderRequiresPoints
                            : [rawClause]
                          ).map((pt, i) => (
                            <li key={i} className="flex items-start gap-2 leading-relaxed">
                              <span className="w-1.5 h-1.5 rounded-full bg-slate-400 mt-1.5 shrink-0" />
                              <span>{pt}</span>
                            </li>
                          ))}
                        </ul>
                      </div>

                      {/* Current company status & available evidence */}
                      <div className="p-4 rounded-xl bg-white border border-slate-200 space-y-2">
                        <p className="font-bold text-slate-800 text-xs">
                          Current company status &amp; evidence
                        </p>
                        <ul className="space-y-1.5 text-slate-700">
                          {(companyStatusPoints.length > 0
                            ? companyStatusPoints
                            : ['Evaluated against company profile and vault records.']
                          ).map((pt, i) => (
                            <li key={i} className="flex items-start gap-2 leading-relaxed">
                              <span className="w-1.5 h-1.5 rounded-full bg-slate-400 mt-1.5 shrink-0" />
                              <span>{pt}</span>
                            </li>
                          ))}
                        </ul>
                      </div>

                      {/* Evaluation result & Impact */}
                      <div className="p-4 rounded-xl bg-slate-50/70 border border-slate-200 space-y-2">
                        <p className="font-bold text-slate-800 text-xs">
                          Evaluation result &amp; impact
                        </p>
                        <ul className="space-y-1.5 text-slate-700">
                          {evaluationPoints.map((pt, i) => (
                            <li key={`ev-${i}`} className="flex items-start gap-2 leading-relaxed">
                              <span className="w-1.5 h-1.5 rounded-full bg-blue-500 mt-1.5 shrink-0" />
                              <span>{pt}</span>
                            </li>
                          ))}
                          {impactPoints.map((pt, i) => (
                            <li key={`imp-${i}`} className="flex items-start gap-2 leading-relaxed">
                              <span
                                className={`w-1.5 h-1.5 rounded-full mt-1.5 shrink-0 ${
                                  finding.status === 'PASS' ? 'bg-emerald-500' : 'bg-rose-500'
                                }`}
                              />
                              <span
                                className={
                                  finding.status === 'PASS' ? 'text-emerald-800' : 'text-rose-800 font-medium'
                                }
                              >
                                {pt}
                              </span>
                            </li>
                          ))}
                        </ul>
                      </div>

                      {/* Recommended next action */}
                      <div className="p-4 rounded-xl bg-blue-50/50 border border-blue-200/80 space-y-2">
                        <p className="font-bold text-blue-950 text-xs flex items-center gap-1.5">
                          <Info className="w-3.5 h-3.5 text-blue-600" />
                          What you should do
                        </p>
                        <ul className="space-y-1.5 text-blue-950">
                          {(actionPoints.length > 0
                            ? actionPoints
                            : [
                                finding.status === 'PASS'
                                  ? 'No immediate action required; keep your records valid.'
                                  : 'Review this criterion and update supporting records.',
                              ]
                          ).map((pt, i) => (
                            <li key={i} className="flex items-start gap-2 leading-relaxed">
                              <span className="w-1.5 h-1.5 rounded-full bg-blue-600 mt-1.5 shrink-0" />
                              <span>{pt}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    </div>

                    {/* Supporting Evidence Snippets (No Page Numbers, Weak Matches Marked) */}
                    {citations.length > 0 && (
                      <div className="pt-2 space-y-2">
                        <p className="text-xs font-semibold text-slate-700 flex items-center gap-1.5">
                          <BookmarkCheck className="w-4 h-4 text-slate-600" />
                          Related Document References ({citations.length})
                        </p>

                        <div className="space-y-2">
                          {citations.map((cite, cIdx) => {
                            const matchInfo = classifyEvidenceMatch({
                              sourceType: cite.source_type,
                              sourceFilename: cite.source_filename,
                              relevanceScore: cite.relevance_score,
                              retrievalMethod: cite.retrieval_method,
                              findingStatus: finding.status,
                            });

                            const cardTone =
                              matchInfo.strength === 'VERIFIED'
                                ? 'bg-emerald-50/40 border-emerald-200'
                                : matchInfo.strength === 'WEAK'
                                ? 'bg-slate-50 border-slate-200'
                                : 'bg-blue-50/30 border-blue-200/80';

                            const badgeTone =
                              matchInfo.strength === 'VERIFIED'
                                ? 'bg-emerald-100 text-emerald-800'
                                : matchInfo.strength === 'WEAK'
                                ? 'bg-amber-100 text-amber-900'
                                : 'bg-blue-100 text-blue-800';

                            return (
                              <div
                                key={cIdx}
                                className={`p-3.5 rounded-xl border text-xs space-y-2 ${cardTone}`}
                              >
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <div className="flex flex-wrap items-center gap-2 text-slate-800">
                                    <FileText className="w-3.5 h-3.5 text-slate-500 shrink-0" />
                                    <span>
                                      <strong>Source Document:</strong>{' '}
                                      <span className="font-semibold break-all">
                                        {cite.source_filename}
                                      </span>
                                    </span>
                                    <span className="text-slate-300">•</span>
                                    <span>
                                      <strong>Document Type:</strong> {matchInfo.documentTypeLabel}
                                    </span>
                                  </div>

                                  <span
                                    className={`text-[11px] font-semibold px-2 py-0.5 rounded-full ${badgeTone}`}
                                  >
                                    {matchInfo.strengthLabel}
                                  </span>
                                </div>

                                <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-500">
                                  <span>Method: {matchInfo.methodLabel}</span>
                                  {matchInfo.confidenceLabel && (
                                    <>
                                      <span>•</span>
                                      <span>{matchInfo.confidenceLabel}</span>
                                    </>
                                  )}
                                </div>

                                {cite.excerpt && (
                                  <blockquote className="italic text-slate-700 pl-3 border-l-2 border-slate-300 text-xs leading-relaxed">
                                    &ldquo;{stripPageReferences(cite.excerpt)}&rdquo;
                                  </blockquote>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* =================================================================== */}
      {/* SECTION 5: Evidence and Document References                         */}
      {/* =================================================================== */}
      <section
        aria-labelledby="section-evidence"
        className="bg-white rounded-2xl border border-slate-200 p-6 sm:p-7 shadow-xs space-y-4 print:shadow-none"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2
              id="section-evidence"
              className="text-base font-bold text-slate-900 flex items-center gap-2"
            >
              <FileText className="w-5 h-5 text-blue-600" />
              Evidence and Document References ({evidenceReferences.length})
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Source documents consulted during evaluation. Low-relevance or unverified files are flagged explicitly.
            </p>
          </div>
        </div>

        {evidenceReferences.length === 0 ? (
          <p className="text-xs text-slate-500 bg-slate-50 p-4 rounded-xl border border-slate-200">
            No document evidence references were recorded for this evaluation.
          </p>
        ) : (
          <div className="space-y-3">
            {visibleEvidence.map((item) => {
              const isLongExcerpt = (item.excerpt?.length || 0) > 220;
              const isExcerptOpen = expandedExcerpts[item.key] ?? false;
              const shownExcerpt =
                item.excerpt && isLongExcerpt && !isExcerptOpen
                  ? `${item.excerpt.slice(0, 220).trim()}...`
                  : item.excerpt;

              const badgeTone =
                item.strength === 'VERIFIED'
                  ? 'bg-emerald-100 text-emerald-800 border-emerald-200'
                  : item.strength === 'WEAK'
                  ? 'bg-amber-100 text-amber-900 border-amber-200'
                  : 'bg-blue-50 text-blue-800 border-blue-200';

              return (
                <div
                  key={item.key}
                  className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2 text-xs print:break-inside-avoid"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="space-y-1">
                      <p className="text-slate-900">
                        <strong className="text-slate-600">Source Document:</strong>{' '}
                        <span className="font-semibold break-all">{item.sourceFilename}</span>
                      </p>
                      <p className="text-slate-700">
                        <strong className="text-slate-600">Document Type:</strong>{' '}
                        {item.documentTypeLabel || formatDocumentType(item.sourceType)}
                      </p>
                    </div>

                    <span
                      className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full border ${badgeTone}`}
                    >
                      {item.strengthLabel}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-500">
                    <span>
                      <strong>Matching Method:</strong> {item.methodLabel}
                    </span>
                    {item.confidenceLabel && (
                      <>
                        <span>•</span>
                        <span>
                          <strong>Relevance:</strong> {item.confidenceLabel}
                        </span>
                      </>
                    )}
                  </div>

                  {shownExcerpt && (
                    <div className="space-y-1 pt-1">
                      <blockquote className="italic text-slate-700 pl-3 border-l-2 border-slate-300 leading-relaxed">
                        &ldquo;{shownExcerpt}&rdquo;
                      </blockquote>
                      {isLongExcerpt && (
                        <button
                          type="button"
                          onClick={() => toggleExcerpt(item.key)}
                          className="text-blue-600 hover:underline font-medium text-[11px] print:hidden"
                        >
                          {isExcerptOpen ? 'Show less' : 'Show full excerpt'}
                        </button>
                      )}
                    </div>
                  )}
                </div>
              );
            })}

            {evidenceReferences.length > 6 && (
              <div className="pt-1 print:hidden">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setShowAllEvidence((prev) => !prev)}
                >
                  {showAllEvidence
                    ? 'Show Fewer References'
                    : `Show All ${evidenceReferences.length} Document References`}
                </Button>
              </div>
            )}
          </div>
        )}
      </section>

      {/* =================================================================== */}
      {/* SECTION 6: Prioritized Action Plan                                  */}
      {/* =================================================================== */}
      <section
        aria-labelledby="section-action-plan"
        className="bg-white rounded-2xl border border-slate-200 p-6 sm:p-7 shadow-xs space-y-4 print:shadow-none"
      >
        <div className="flex items-center justify-between">
          <div>
            <h2
              id="section-action-plan"
              className="text-base font-bold text-slate-900 flex items-center gap-2"
            >
              <ListOrdered className="w-5 h-5 text-blue-600" />
              Prioritized Action Plan
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Ordered checklist to complete before tender submission
            </p>
          </div>
        </div>

        <ol className="space-y-3">
          {actionChecklist.map((item) => {
            const priorityTone =
              item.priority === 'CRITICAL'
                ? 'bg-rose-100 text-rose-800'
                : item.priority === 'HIGH'
                ? 'bg-amber-100 text-amber-900'
                : 'bg-blue-100 text-blue-800';

            return (
              <li
                key={item.step}
                className="p-4 rounded-xl bg-slate-50 border border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-4 print:break-inside-avoid"
              >
                <div className="flex items-start gap-3.5 flex-1">
                  <div className="w-7 h-7 rounded-full bg-blue-600 text-white flex items-center justify-center font-bold text-xs shrink-0 mt-0.5">
                    {item.step}
                  </div>
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-bold text-slate-900">{item.title}</h3>
                      <span
                        className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase tracking-wider ${priorityTone}`}
                      >
                        {item.priority.replace(/_/g, ' ')}
                      </span>
                    </div>
                    <p className="text-xs text-slate-700">{item.action}</p>
                    <p className="text-xs text-slate-500">
                      <strong>Reason:</strong> {item.reason}
                    </p>
                  </div>
                </div>

                {item.ctaPath && item.ctaLabel && (
                  <Link to={item.ctaPath} className="shrink-0 print:hidden">
                    <Button
                      size="sm"
                      variant="outline"
                      icon={<ArrowRight className="w-3.5 h-3.5" />}
                    >
                      {item.ctaLabel}
                    </Button>
                  </Link>
                )}
              </li>
            );
          })}
        </ol>
      </section>

      {/* =================================================================== */}
      {/* SECTION 7: Final Recommendation                                     */}
      {/* =================================================================== */}
      {finalRecommendation && (
        <section
          aria-labelledby="section-final-recommendation"
          className={`rounded-2xl border p-6 sm:p-7 space-y-3 print:break-inside-avoid ${
            finalRecommendation.tone === 'emerald'
              ? 'bg-emerald-50/70 border-emerald-200'
              : finalRecommendation.tone === 'amber'
              ? 'bg-amber-50/70 border-amber-200'
              : finalRecommendation.tone === 'rose'
              ? 'bg-rose-50/70 border-rose-200'
              : 'bg-blue-50/70 border-blue-200'
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2
              id="section-final-recommendation"
              className="text-base font-bold text-slate-900 flex items-center gap-2"
            >
              {finalRecommendation.tone === 'emerald' ? (
                <ShieldCheck className="w-5 h-5 text-emerald-700" />
              ) : (
                <ShieldAlert
                  className={`w-5 h-5 ${
                    finalRecommendation.tone === 'rose'
                      ? 'text-rose-700'
                      : finalRecommendation.tone === 'amber'
                      ? 'text-amber-700'
                      : 'text-blue-700'
                  }`}
                />
              )}
              Final Recommendation — Current Position: {finalRecommendation.positionLabel}
            </h2>
          </div>

          <ul className="space-y-2 text-sm text-slate-800">
            {finalRecommendation.bullets.map((bullet, bIdx) => (
              <li key={bIdx} className="flex items-start gap-2.5 leading-relaxed">
                <span className="w-1.5 h-1.5 rounded-full bg-slate-700 mt-2 shrink-0" />
                <span>{bullet}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
};
