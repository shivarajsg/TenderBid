export type DocumentCategory =
  | 'FINANCIAL_AUDIT'
  | 'TAX_RECORD'
  | 'CERTIFICATION'
  | 'WORK_ORDER'
  | 'TENDER_RFP'
  | 'COMPANY_REGISTRATION'
  | 'LICENSE'
  | 'BANK_SOLVENCY'
  | 'OTHER';

export const DOCUMENT_CATEGORIES: { value: DocumentCategory; label: string }[] = [
  { value: 'COMPANY_REGISTRATION', label: 'Company Registration / Incorporation / PAN / GST / Udyam' },
  { value: 'FINANCIAL_AUDIT', label: 'Audited Balance Sheet / Financial Audit Report' },
  { value: 'TAX_RECORD', label: 'Income Tax Return / GST Return' },
  { value: 'BANK_SOLVENCY', label: 'Bank Statement / Solvency Certificate' },
  { value: 'CERTIFICATION', label: 'Quality / ISO / CE / BIS Certification' },
  { value: 'WORK_ORDER', label: 'Work Order / Project Completion Certificate' },
  { value: 'LICENSE', label: 'Regulatory License / Permit' },
  { value: 'TENDER_RFP', label: 'Tender RFP / Document' },
  { value: 'OTHER', label: 'Other Supporting Document' },
];

export interface DocumentResponse {
  id: string;
  company_id: string;
  uploaded_by?: string | null;
  document_category: DocumentCategory;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  sha256_hash: string;
  valid_from?: string | null;
  valid_until?: string | null;
  verification_status: string;
  processing_status?: string | null;
  total_pages?: number | null;
  indexed_chunks?: number;
  created_at: string;
  updated_at: string;
}
