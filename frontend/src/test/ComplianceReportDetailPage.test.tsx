import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { ComplianceReportDetailPage } from '../pages/compliance/ComplianceReportDetailPage';
import { complianceApi } from '../api/complianceApi';
import { ComplianceReportResponse } from '../types/compliance';

vi.mock('../api/complianceApi');

describe('ComplianceReportDetailPage Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.print = vi.fn();
  });

  const mockReport: ComplianceReportResponse = {
    id: 'report-12345-uuid',
    tender_id: 'tender-12345-uuid',
    company_id: 'company-12345-uuid',
    overall_status: 'PARTIALLY_ELIGIBLE',
    overall_score: 75.0,
    summary: 'Company satisfies turnover but is missing mandatory audited balance sheet.',
    executive_summary:
      'INCOMPLETE — EVIDENCE REQUIRED. Core qualifications appear viable, but 1 mandatory document proof(s) are missing: Mandatory Document: GST Registration Certificate.',
    rule_engine_version: '1.0.0',
    tender_version_hash: 'hash_tender_abc123',
    company_version_hash: 'hash_comp_xyz789',
    missing_documents: [
      {
        requirement_id: 'CRIT_GST_DOC',
        document_name: 'GST Registration Certificate',
        category: 'MANDATORY_DOCUMENTS',
        why_required: 'Mandatory document GST Registration Certificate was not found in company vault.',
        tender_clause: 'Bidder must submit a verified GST Registration Certificate (Page 2).',
        tender_source: 'Tender Notice Document, Page 2',
        available_doc_checked: 'None (No matching file in vault)',
        action_to_resolve: 'Upload GST Registration Certificate to Document Vault.',
        priority: 'HIGH',
        is_mandatory: true,
      },
    ],
    priority_actions: [
      {
        step: 1,
        title: 'Upload Missing Mandatory Document: GST Registration Certificate',
        priority: 'HIGH',
        action: 'Upload GST Registration Certificate to Document Vault.',
        impact: 'Required for technical bid admission.',
      },
    ],
    findings: [
      {
        id: 'finding-1',
        requirement_id: 'CRIT_TURNOVER_01',
        rule_type: 'TURNOVER',
        category: 'FINANCIAL',
        requirement_description: 'Minimum annual turnover of INR 50,000,000',
        original_clause: 'Minimum annual turnover of INR 50,000,000 (Page 3).',
        required_value: { required_turnover_inr: 50000000.0 },
        observed_value: { average_turnover_inr: 75000000.0 },
        status: 'PASS',
        is_mandatory: true,
        reason: 'Average annual turnover satisfies threshold.',
        ai_explanation: 'The firm has demonstrated robust audited turnover exceeding the tender specification.',
        evidence_citations: [
          {
            evidence_id: 'cit-1',
            source_type: 'COMPANY_DOCUMENT',
            document_id: 'doc-1',
            source_filename: 'audited_turnover_fy2025.pdf',
            page_number: 3,
            excerpt: 'Total revenue from operations: INR 75,000,000.',
            retrieval_method: 'hybrid',
            relevance_score: 0.94,
          },
        ],
        created_at: '2026-01-01T00:00:00Z',
      },
      {
        id: 'finding-2',
        requirement_id: 'CRIT_GST_DOC',
        rule_type: 'MANDATORY_DOCUMENT',
        category: 'MANDATORY_DOCUMENTS',
        requirement_description: 'Mandatory Document: GST Registration Certificate',
        required_value: { document_category: 'GST_REGISTRATION' },
        observed_value: { found: false },
        status: 'MISSING_EVIDENCE',
        is_mandatory: true,
        reason: 'No verified GST registration found in company vault.',
        ai_explanation: 'Upload your verified GST Registration Certificate before bidding.',
        evidence_citations: [
          {
            evidence_id: 'cit-weak',
            source_type: 'COMPANY_DOCUMENT',
            document_id: 'doc-weak',
            source_filename: '02_DEMO_GST_Return_Summary_NOT_FILED.pdf',
            page_number: 1,
            excerpt: 'GST return draft summary not filed.',
            retrieval_method: 'hybrid',
            relevance_score: 0.0323,
          },
        ],
        created_at: '2026-01-01T00:00:00Z',
      },
    ],
    created_at: '2026-01-01T12:00:00Z',
    updated_at: '2026-01-01T12:00:00Z',
  };

  it('renders redesigned 7-section report with overview, concise summary, missing docs, action plan, and final recommendation', async () => {
    vi.mocked(complianceApi.getReport).mockResolvedValue(mockReport);

    render(
      <MemoryRouter initialEntries={['/compliance/reports/report-12345-uuid']}>
        <Routes>
          <Route path="/compliance/reports/:reportId" element={<ComplianceReportDetailPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getAllByText('PARTIALLY ELIGIBLE').length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText('75%')).toBeInTheDocument();
      expect(screen.getByText('Analysis Summary')).toBeInTheDocument();
      expect(screen.getByText(/Your company meets some of the tender requirements/i)).toBeInTheDocument();
      expect(screen.getByText('Missing Documents (1)')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Upload Document/i })).toBeInTheDocument();
      expect(screen.getByText('Prioritized Action Plan')).toBeInTheDocument();
      expect(
        screen.getByText(/Final Recommendation — Current Position: Partially Eligible/i)
      ).toBeInTheDocument();
    });
  });

  it('hides all physical page numbers and marks weak matches honestly instead of verified proof', async () => {
    vi.mocked(complianceApi.getReport).mockResolvedValue(mockReport);

    render(
      <MemoryRouter initialEntries={['/compliance/reports/report-12345-uuid']}>
        <Routes>
          <Route path="/compliance/reports/:reportId" element={<ComplianceReportDetailPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Minimum annual turnover of INR 50,000,000')).toBeInTheDocument();
      expect(
        screen.getByText('The firm has demonstrated robust audited turnover exceeding the tender specification.')
      ).toBeInTheDocument();
      expect(screen.getAllByText('audited_turnover_fy2025.pdf').length).toBeGreaterThanOrEqual(1);
      expect(screen.getAllByText(/Total revenue from operations: INR 75,000,000/i).length).toBeGreaterThanOrEqual(1);
      expect(screen.getAllByText('Verified Company Evidence').length).toBeGreaterThanOrEqual(1);

      // Weak match must be clearly flagged
      expect(screen.getAllByText('02_DEMO_GST_Return_Summary_NOT_FILED.pdf').length).toBeGreaterThanOrEqual(1);
      expect(
        screen.getAllByText('Weak / Unverified Reference (Not Valid Proof)').length
      ).toBeGreaterThanOrEqual(1);

      // Page numbers must NOT appear anywhere
      expect(screen.queryByText(/\bPage\s+\d+\b/i)).not.toBeInTheDocument();
      expect(screen.queryByText(/Physical Page Citations/i)).not.toBeInTheDocument();
    });
  });

  it('supports search, status filtering, sorting, and print export', async () => {
    vi.mocked(complianceApi.getReport).mockResolvedValue(mockReport);

    render(
      <MemoryRouter initialEntries={['/compliance/reports/report-12345-uuid']}>
        <Routes>
          <Route path="/compliance/reports/:reportId" element={<ComplianceReportDetailPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Minimum annual turnover of INR 50,000,000')).toBeInTheDocument();
    });

    // Status filter -> PASS only
    fireEvent.change(screen.getByLabelText('Filter by status'), { target: { value: 'PASS' } });
    expect(screen.getByText('Minimum annual turnover of INR 50,000,000')).toBeInTheDocument();
    expect(screen.queryByText('MISSING PROOF (Mandatory)')).not.toBeInTheDocument();

    // Reset status filter and search
    fireEvent.change(screen.getByLabelText('Filter by status'), { target: { value: 'ALL' } });
    fireEvent.change(screen.getByPlaceholderText(/Search requirements/i), {
      target: { value: 'GST' },
    });
    expect(screen.queryByText('Minimum annual turnover of INR 50,000,000')).not.toBeInTheDocument();
    expect(screen.getByText('MISSING PROOF (Mandatory)')).toBeInTheDocument();

    // Category filter -> FINANCIAL
    fireEvent.change(screen.getByPlaceholderText(/Search requirements/i), {
      target: { value: '' },
    });
    fireEvent.change(screen.getByLabelText('Filter by category'), { target: { value: 'FINANCIAL' } });
    expect(screen.getByText('Minimum annual turnover of INR 50,000,000')).toBeInTheDocument();
    expect(screen.queryByText('MISSING PROOF (Mandatory)')).not.toBeInTheDocument();

    // Reset category filter and test sort dropdown
    fireEvent.change(screen.getByLabelText('Filter by category'), { target: { value: 'ALL' } });
    fireEvent.change(screen.getByLabelText('Sort requirements'), { target: { value: 'ID' } });
    const headingOrder = screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent);
    expect(headingOrder).toContain('GST Registration Certificate');
    expect(headingOrder).toContain('Minimum annual turnover of INR 50,000,000');

    // Print button works
    fireEvent.click(screen.getByRole('button', { name: /Print \/ Export Official Audit PDF/i }));
    expect(window.print).toHaveBeenCalledTimes(1);
  });
});
