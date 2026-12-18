import {
  ComplianceFindingResponse,
  ComplianceReportResponse,
  FindingStatus,
} from '../types/compliance';

export interface RequirementCounts {
  total: number;
  pass: number;
  fail: number;
  missing: number;
  review: number;
  notApplicable: number;
}

export type EvidenceStrength = 'VERIFIED' | 'TENDER_SOURCE' | 'CANDIDATE' | 'WEAK';

export interface NormalizedEvidenceItem {
  key: string;
  sourceFilename: string;
  sourceType: string;
  documentTypeLabel: string;
  excerpt: string | null;
  methodLabel: string;
  confidenceLabel: string | null;
  relevanceScore: number | null;
  strength: EvidenceStrength;
  strengthLabel: string;
  relatedRequirements: string[];
}

export interface ActionChecklistItem {
  step: number;
  title: string;
  priority: string;
  reason: string;
  action: string;
  ctaLabel?: string;
  ctaPath?: string;
}

export interface FinalRecommendationData {
  positionLabel: string;
  tone: 'emerald' | 'amber' | 'rose' | 'blue';
  bullets: string[];
}

/**
 * Remove physical page-number labels (e.g. "Page 2", "(Page 1)", "Physical Page Citations")
 * from presentation strings without altering underlying backend metadata.
 */
export function stripPageReferences(text: string): string {
  if (!text) return '';
  return text
    .replace(/\bPhysical\s+Page\s+Citations\b/gi, 'Document Citations')
    .replace(/\(\s*(?:page|pg\.?)\s*\d+(?:\s*[-–to]+\s*\d+)?\s*\)/gi, '')
    .replace(/,\s*(?:page|pg\.?)\s*\d+(?:\s*[-–to]+\s*\d+)?\b/gi, '')
    .replace(/\b(?:on\s+)?(?:page|pg\.?)\s*#?\s*\d+\b[:.\-]?\s*/gi, '')
    .replace(/\s{2,}/g, ' ')
    .replace(/\s+([.,;:])/g, '$1')
    .trim();
}

/**
 * Clean requirement titles/prefixes for crisp MSME readability.
 */
export function cleanRequirementTitle(finding: ComplianceFindingResponse): string {
  const raw = finding.title || finding.requirement_description || finding.requirement_id;
  return stripPageReferences(raw)
    .replace(/^Mandatory Document:\s*/i, '')
    .trim();
}

/**
 * Map raw category / rule_type codes into clear human labels.
 */
export function formatCategoryLabel(raw?: string | null): string {
  const key = (raw || 'GENERAL').toUpperCase();
  const map: Record<string, string> = {
    FINANCIAL: 'Financial',
    TURNOVER: 'Financial',
    ELIGIBILITY: 'Eligibility & Experience',
    EXPERIENCE: 'Eligibility & Experience',
    CERTIFICATES: 'Certifications',
    CERTIFICATION: 'Certifications',
    MANDATORY_DOCUMENTS: 'Mandatory Document',
    MANDATORY_DOCUMENT: 'Mandatory Document',
    DEADLINE: 'Submission Deadline',
    COMMERCIAL: 'Commercial Terms',
    TECHNICAL: 'Technical Specification',
    LEGAL: 'Legal & Statutory',
    SUBMISSION: 'Submission Requirement',
  };
  return map[key] || key.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

function normalizeForDedupe(text: string): string {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

/**
 * Deduplicate concise bullet points while preserving order and distinct meaning.
 */
export function dedupePoints(
  candidates: Array<string | null | undefined>,
  maxPoints?: number
): string[] {
  const result: string[] = [];
  const seen: string[] = [];

  for (const item of candidates) {
    if (!item) continue;
    const cleaned = stripPageReferences(item).trim();
    if (!cleaned) continue;

    const norm = normalizeForDedupe(cleaned);
    if (!norm) continue;

    const isDuplicate = seen.some(
      (existing) => existing === norm || existing.includes(norm) || norm.includes(existing)
    );
    if (isDuplicate) continue;

    seen.push(norm);
    result.push(cleaned);
    if (maxPoints && result.length >= maxPoints) {
      break;
    }
  }

  return result;
}

/**
 * Break paragraph or verbose synthesis text into short, readable bullet points
 * while stripping repetitive boilerplate headers.
 */
export function toBriefPoints(text?: string | null, maxPoints = 5): string[] {
  if (!text) return [];
  const cleaned = stripPageReferences(text)
    .replace(
      /^(INCOMPLETE\s*[—-]\s*EVIDENCE REQUIRED\.|MEETS CHECKED REQUIREMENTS\.|DOES NOT MEET MANDATORY REQUIREMENTS\.|REVIEW REQUIRED\.|ANALYSIS BLOCKED[^.]*\.)\s*/i,
      ''
    )
    .replace(/Mandatory Document:\s*/gi, '')
    .trim();

  if (!cleaned) return [];

  const rawSegments = cleaned
    .split(/\n+|(?<=[.!?])\s+(?=[A-Z0-9])/)
    .map((s) => s.replace(/^[-•*]\s*/, '').trim())
    .filter((s) => s.length > 3 && !s.endsWith(':') && !/^executive intelligence recommendations/i.test(s));

  return dedupePoints(rawSegments, maxPoints);
}

/**
 * Compute concise 3-5 bullet points for the Executive Summary section
 * strictly grounded in real backend report fields.
 */
export function buildExecutiveSummaryPoints(
  report: ComplianceReportResponse,
  counts: RequirementCounts
): string[] {
  const bullets: string[] = [];
  const status = (report.overall_status || '').toUpperCase();

  // 1. Overall eligibility position
  if (status === 'ELIGIBLE') {
    bullets.push(
      `Your company satisfies all ${counts.total} evaluated tender requirement(s).`
    );
  } else if (status === 'PARTIALLY_ELIGIBLE') {
    bullets.push(
      counts.pass > 0
        ? `Your company meets some of the tender requirements (${counts.pass} of ${counts.total} passed).`
        : 'Your company meets some of the tender requirements, with key gaps to address.'
    );
  } else if (status === 'NOT_ELIGIBLE') {
    bullets.push(
      `Your company does not currently meet ${counts.fail > 0 ? counts.fail : 'one or more'} mandatory tender requirement(s).`
    );
  } else if (status === 'NEEDS_REVIEW') {
    bullets.push(
      `Your eligibility requires manual review for ${counts.review > 0 ? counts.review : 'flagged'} requirement(s).`
    );
  } else if (status.startsWith('ANALYSIS_BLOCKED')) {
    bullets.push(
      'Full evaluation is blocked because no usable tender documents are indexed yet.'
    );
  }

  // 2. Passed highlights
  const passedFindings = report.findings.filter((f) => f.status === 'PASS');
  if (passedFindings.length > 0 && status !== 'ELIGIBLE') {
    const names = passedFindings.slice(0, 3).map(cleanRequirementTitle);
    bullets.push(`Requirements satisfied: ${names.join(', ')}.`);
  }

  // 3. Missing mandatory documents
  const missingDocs = report.missing_documents || [];
  if (missingDocs.length > 0) {
    const docNames = missingDocs.map((d) => d.document_name);
    if (docNames.length === 1) {
      bullets.push(`${docNames[0]} is missing from your company vault.`);
    } else if (docNames.length === 2) {
      bullets.push(`${docNames[0]} and ${docNames[1]} are missing from your company vault.`);
    } else {
      bullets.push(
        `${docNames.length} required documents are missing, including ${docNames.slice(0, 2).join(' and ')}.`
      );
    }
  } else {
    const missingFindings = report.findings.filter((f) => f.status === 'MISSING_EVIDENCE');
    if (missingFindings.length > 0) {
      const names = missingFindings.slice(0, 2).map(cleanRequirementTitle);
      bullets.push(`Missing supporting evidence for: ${names.join(', ')}.`);
    }
  }

  // 4. Key compliance risks or backend summary insight
  const failedFindings = report.findings.filter((f) => f.status === 'FAIL');
  if (failedFindings.length > 0) {
    const names = failedFindings.slice(0, 2).map(cleanRequirementTitle);
    bullets.push(`Failed requirements posing disqualification risk: ${names.join(', ')}.`);
  } else if (report.risks && report.risks.length > 0) {
    bullets.push(stripPageReferences(report.risks[0].description));
  } else if (missingDocs.some((d) => d.is_mandatory)) {
    bullets.push('Missing mandatory documents can result in technical bid disqualification.');
  }

  // 5. Preserve unique summary points if not already covered, plus immediate action
  const rawSummaryPoints = toBriefPoints(report.executive_summary || report.summary, 4);
  for (const pt of rawSummaryPoints) {
    const low = pt.toLowerCase();
    // Skip redundant raw boilerplate lines when we already summarized them clearly
    if (
      low.startsWith('core qualifications appear viable') ||
      low.startsWith('uploading these verified documents is required') ||
      low.startsWith('evaluated objective requirement criteria')
    ) {
      continue;
    }
    bullets.push(pt);
  }

  if (report.priority_actions && report.priority_actions.length > 0) {
    bullets.push(stripPageReferences(report.priority_actions[0].action));
  } else if (missingDocs.length > 0) {
    bullets.push('Upload the missing documents to your Document Vault before submitting your bid.');
  }

  return dedupePoints(bullets, 5);
}

/**
 * Format document type into readable label.
 */
export function formatDocumentType(sourceType?: string | null): string {
  const normalized = (sourceType || '').toUpperCase();
  if (normalized === 'TENDER_DOCUMENT') return 'Tender Document';
  if (normalized === 'COMPANY_DOCUMENT') return 'Company Document';
  if (!normalized) return 'Supporting Document';
  return normalized.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

/**
 * Format retrieval method into readable label.
 */
export function formatRetrievalMethod(method?: string | null): string {
  const normalized = (method || '').toLowerCase();
  if (normalized === 'hybrid') return 'Keyword & Semantic Match';
  if (normalized === 'lexical') return 'Keyword Match';
  if (normalized === 'semantic') return 'Semantic Match';
  if (normalized === 'structured_field') return 'Verified Company Profile';
  return method || 'Document Match';
}

/**
 * Classify an evidence match honestly so weak or unverified matches
 * (e.g. low RRF relevance scores or demo/unfiled documents on missing criteria)
 * are never presented as verified compliance proof.
 */
export function classifyEvidenceMatch(params: {
  sourceType: string;
  sourceFilename: string;
  relevanceScore?: number | null;
  retrievalMethod?: string | null;
  findingStatus?: FindingStatus;
}): {
  strength: EvidenceStrength;
  strengthLabel: string;
  documentTypeLabel: string;
  methodLabel: string;
  confidenceLabel: string | null;
} {
  const { sourceType, sourceFilename, relevanceScore, retrievalMethod, findingStatus } = params;
  const isCompanyDoc = sourceType.toUpperCase() === 'COMPANY_DOCUMENT';
  const isTenderDoc = sourceType.toUpperCase() === 'TENDER_DOCUMENT';
  const hasLowScore =
    relevanceScore !== null && relevanceScore !== undefined && relevanceScore < 0.25;
  const hasNonProofFilename =
    /not_filed|not_certificate|not_registration|not_audited|demo/i.test(sourceFilename);
  const parentFailedOrMissing =
    findingStatus === 'MISSING_EVIDENCE' || findingStatus === 'FAIL';

  let strength: EvidenceStrength;
  let strengthLabel: string;

  if (isCompanyDoc && (hasLowScore || hasNonProofFilename || parentFailedOrMissing)) {
    strength = 'WEAK';
    strengthLabel = 'Weak / Unverified Reference (Not Valid Proof)';
  } else if (isTenderDoc && hasLowScore) {
    strength = 'WEAK';
    strengthLabel = 'Low-Relevance Tender Excerpt';
  } else if (isTenderDoc) {
    strength = 'TENDER_SOURCE';
    strengthLabel = 'Tender Source Excerpt';
  } else if (isCompanyDoc && findingStatus === 'PASS') {
    strength = 'VERIFIED';
    strengthLabel = 'Verified Company Evidence';
  } else {
    strength = 'CANDIDATE';
    strengthLabel = 'Candidate Reference (Needs Review)';
  }

  let confidenceLabel: string | null = null;
  if (relevanceScore !== null && relevanceScore !== undefined) {
    const pct = Math.max(1, Math.round(relevanceScore * 100));
    confidenceLabel =
      relevanceScore < 0.25
        ? `${pct}% relevance (Low confidence)`
        : `${pct}% relevance match`;
  }

  return {
    strength,
    strengthLabel,
    documentTypeLabel: formatDocumentType(sourceType),
    methodLabel: formatRetrievalMethod(retrievalMethod),
    confidenceLabel,
  };
}

/**
 * Aggregate and deduplicate all evidence references across findings and report-level source_references,
 * strictly excluding physical page numbers.
 */
export function aggregateEvidenceReferences(
  report: ComplianceReportResponse
): NormalizedEvidenceItem[] {
  const byKey = new Map<string, NormalizedEvidenceItem>();

  for (const finding of report.findings) {
    const reqTitle = cleanRequirementTitle(finding);
    for (const cite of finding.evidence_citations || []) {
      const cleanedExcerpt = cite.excerpt ? stripPageReferences(cite.excerpt) : '';
      const key = `${cite.document_id || cite.source_filename}::${cleanedExcerpt.slice(0, 120)}`;
      const classification = classifyEvidenceMatch({
        sourceType: cite.source_type,
        sourceFilename: cite.source_filename,
        relevanceScore: cite.relevance_score,
        retrievalMethod: cite.retrieval_method,
        findingStatus: finding.status,
      });

      const existing = byKey.get(key);
      if (existing) {
        if (!existing.relatedRequirements.includes(reqTitle)) {
          existing.relatedRequirements.push(reqTitle);
        }
        continue;
      }

      byKey.set(key, {
        key,
        sourceFilename: cite.source_filename,
        sourceType: cite.source_type,
        documentTypeLabel: classification.documentTypeLabel,
        excerpt: cleanedExcerpt || null,
        methodLabel: classification.methodLabel,
        confidenceLabel: classification.confidenceLabel,
        relevanceScore: cite.relevance_score ?? null,
        strength: classification.strength,
        strengthLabel: classification.strengthLabel,
        relatedRequirements: [reqTitle],
      });
    }
  }

  // Include any report-level source references not already represented by filename
  const seenFilenames = new Set(Array.from(byKey.values()).map((v) => v.sourceFilename));
  for (const ref of report.source_references || []) {
    if (seenFilenames.has(ref.filename)) continue;
    seenFilenames.add(ref.filename);
    const classification = classifyEvidenceMatch({
      sourceType: ref.source_type,
      sourceFilename: ref.filename,
      relevanceScore: ref.relevance_score,
      retrievalMethod: ref.retrieval_method,
    });
    byKey.set(`ref::${ref.document_id || ref.filename}`, {
      key: `ref::${ref.document_id || ref.filename}`,
      sourceFilename: ref.filename,
      sourceType: ref.source_type,
      documentTypeLabel: classification.documentTypeLabel,
      excerpt: null,
      methodLabel: classification.methodLabel,
      confidenceLabel: classification.confidenceLabel,
      relevanceScore: ref.relevance_score ?? null,
      strength: classification.strength,
      strengthLabel: classification.strengthLabel,
      relatedRequirements: [],
    });
  }

  const strengthOrder: Record<EvidenceStrength, number> = {
    VERIFIED: 1,
    TENDER_SOURCE: 2,
    CANDIDATE: 3,
    WEAK: 4,
  };

  return Array.from(byKey.values()).sort(
    (a, b) => strengthOrder[a.strength] - strengthOrder[b.strength]
  );
}

/**
 * Resolve navigation CTA for an action item based on its real content.
 */
function resolveActionCta(
  text: string,
  tenderId: string
): { ctaLabel?: string; ctaPath?: string } {
  const low = text.toLowerCase();
  if (low.includes('upload') || low.includes('vault') || low.includes('certificate') || low.includes('document')) {
    return { ctaLabel: 'Upload in Vault', ctaPath: '/vault' };
  }
  if (low.includes('turnover') || low.includes('experience') || low.includes('profile') || low.includes('company')) {
    return { ctaLabel: 'Update Profile', ctaPath: '/company' };
  }
  if (low.includes('deadline') || low.includes('tender') || low.includes('bid')) {
    return { ctaLabel: 'View Tender', ctaPath: `/tenders/${tenderId}` };
  }
  return {};
}

/**
 * Build prioritized action plan checklist from backend priority_actions,
 * or from missing_documents / flagged findings if priority_actions is empty.
 */
export function buildPrioritizedChecklist(
  report: ComplianceReportResponse
): ActionChecklistItem[] {
  const items: ActionChecklistItem[] = [];

  if (report.priority_actions && report.priority_actions.length > 0) {
    report.priority_actions.forEach((act, idx) => {
      const cleanTitle = stripPageReferences(act.title)
        .replace(/^Upload Missing Mandatory Document:\s*/i, 'Upload ')
        .replace(/^Upload Mandatory Document:\s*/i, 'Upload ')
        .replace(/^Mandatory Document:\s*/i, '')
        .trim();
      const cleanAction = stripPageReferences(act.action);
      const cleanImpact = stripPageReferences(act.impact);
      const cta = resolveActionCta(`${cleanTitle} ${cleanAction}`, report.tender_id);
      items.push({
        step: act.step || idx + 1,
        title: cleanTitle,
        priority: act.priority,
        reason: cleanImpact,
        action: cleanAction,
        ...cta,
      });
    });
  } else {
    let step = 1;
    for (const doc of report.missing_documents || []) {
      items.push({
        step: step++,
        title: `Upload ${doc.document_name}`,
        priority: doc.priority || (doc.is_mandatory ? 'HIGH' : 'MEDIUM'),
        reason: stripPageReferences(doc.why_required),
        action: stripPageReferences(doc.action_to_resolve),
        ctaLabel: 'Upload in Vault',
        ctaPath: '/vault',
      });
    }

    for (const finding of report.findings) {
      if (finding.status === 'FAIL' || finding.status === 'NEEDS_REVIEW') {
        const title = cleanRequirementTitle(finding);
        const action = stripPageReferences(
          finding.recommended_action || 'Review this requirement and update supporting records.'
        );
        const cta = resolveActionCta(`${title} ${action}`, report.tender_id);
        items.push({
          step: step++,
          title: finding.status === 'FAIL' ? `Address failed requirement: ${title}` : `Verify requirement: ${title}`,
          priority: finding.is_mandatory ? 'HIGH' : 'MEDIUM',
          reason: stripPageReferences(finding.risk_and_consequence || finding.reason),
          action,
          ...cta,
        });
      }
    }
  }

  // Always include final deadline / submission review step if not already present
  const hasDeadlineOrSubmissionStep = items.some((i) =>
    /deadline|submission|re-evaluate|prepare/i.test(i.title)
  );
  if (!hasDeadlineOrSubmissionStep) {
    items.push({
      step: items.length + 1,
      title: 'Verify tender submission deadline & re-run check',
      priority: 'FINAL_SUBMISSION',
      reason: 'Ensure all updated documents are indexed and submission timeline is met.',
      action: 'Review the tender notice details and confirm all mandatory uploads before submitting your bid.',
      ctaLabel: 'View Tender',
      ctaPath: `/tenders/${report.tender_id}`,
    });
  }

  return items;
}

/**
 * Build concise Final Recommendation based strictly on actual evaluation status & counts.
 */
export function buildFinalRecommendation(
  report: ComplianceReportResponse,
  counts: RequirementCounts
): FinalRecommendationData {
  const status = (report.overall_status || '').toUpperCase();
  const missingDocsCount = (report.missing_documents || []).length;

  switch (status) {
    case 'ELIGIBLE':
      return {
        positionLabel: 'Eligible',
        tone: 'emerald',
        bullets: [
          `Your company passed all ${counts.total} evaluated compliance requirement(s).`,
          'Verify the submission deadline and commercial bid terms before final submission.',
          'Keep your uploaded certificates and registrations current through bid opening.',
        ],
      };

    case 'PARTIALLY_ELIGIBLE':
      return {
        positionLabel: 'Partially Eligible',
        tone: 'amber',
        bullets: [
          missingDocsCount > 0
            ? `${missingDocsCount} mandatory document(s) are currently missing from your vault.`
            : `${counts.missing + counts.review} requirement(s) lack verified proof or need review.`,
          'Upload the missing documents and re-run the compliance evaluation to update your status.',
          'Uploading documents enables verification but does not automatically guarantee bid eligibility.',
        ],
      };

    case 'NOT_ELIGIBLE':
      return {
        positionLabel: 'Not Eligible',
        tone: 'rose',
        bullets: [
          `${counts.fail} mandatory requirement(s) did not pass the evaluation criteria.`,
          'Submitting a bid without meeting mandatory eligibility thresholds risks disqualification.',
          'Review the failed criteria above and verify whether updated company records or consortium options apply.',
        ],
      };

    case 'NEEDS_REVIEW':
      return {
        positionLabel: 'Needs Review',
        tone: 'blue',
        bullets: [
          `${counts.review} requirement(s) could not be conclusively verified automatically and require manual review.`,
          'Inspect the flagged requirements and confirm supporting evidence in your Document Vault.',
          'Re-run evaluation after updating any missing or unclear records.',
        ],
      };

    default:
      return {
        positionLabel: 'Evaluation Blocked — Documents Needed',
        tone: 'rose',
        bullets: [
          'Tender source documents were not available or indexed for full compliance verification.',
          'Download or upload the official tender document first, then run the compliance evaluation again.',
        ],
      };
  }
}
