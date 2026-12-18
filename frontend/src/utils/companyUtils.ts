import { ProductServiceRecord } from '../types/company';

export const ENTITY_TYPES = [
  'Proprietorship',
  'Partnership',
  'Limited Liability Partnership (LLP)',
  'Private Limited Company',
  'Public Limited Company',
  'One Person Company',
  'Cooperative Society',
  'Other',
] as const;

export const MSME_CLASSIFICATIONS = [
  { value: 'MICRO', label: 'Micro Enterprise (Investment <= Rs 1 Cr, Turnover <= Rs 5 Cr)' },
  { value: 'SMALL', label: 'Small Enterprise (Investment <= Rs 10 Cr, Turnover <= Rs 50 Cr)' },
  { value: 'MEDIUM', label: 'Medium Enterprise (Investment <= Rs 50 Cr, Turnover <= Rs 250 Cr)' },
  { value: 'NON_MSME', label: 'Other / Non-MSME Enterprise' },
] as const;

export const REGISTRATION_TYPES = [
  'Udyam MSME Registration',
  'GST Registration',
  'PAN',
  'CIN',
  'TAN',
  'NSIC Registration',
  'Startup India / DPIIT Recognition',
  'GeM Seller Registration ID',
  'EPFO Registration',
  'ESIC Registration',
  'Labour License',
  'Professional Tax Registration',
  'Other Government Registration',
] as const;

export const CERTIFICATION_EXAMPLES = [
  'ISO 9001:2015',
  'ISO 14001:2015',
  'ISO 45001:2018',
  'ISO/IEC 27001',
  'ISO 13485',
  'CE Certification',
  'BIS Certification',
  'Other Industry-Specific Certification',
] as const;

export const FACILITY_TYPES = [
  'Factory / Manufacturing Unit',
  'Office Location',
  'Warehouse',
  'Production Facility',
  'Machinery & Equipment',
  'Testing Facility',
  'Technical Infrastructure',
  'Service Center',
  'Other Operational Capability',
] as const;

export const ALL_LICENSE_SUGGESTIONS: Array<{ type: string; tags: string[] }> = [
  { type: 'Trade License', tags: ['all'] },
  { type: 'Labour License', tags: ['all'] },
  { type: 'Electrical Contractor License', tags: ['electrical', 'power', 'solar', 'energy', 'epc', 'engineering'] },
  { type: 'Factory License', tags: ['manufacturing', 'factory', 'fabrication', 'industrial', 'production'] },
  { type: 'Pollution Control Board Approval', tags: ['manufacturing', 'chemical', 'industrial', 'factory', 'pharma'] },
  { type: 'Fire Safety Certificate', tags: ['manufacturing', 'warehouse', 'hospital', 'infrastructure', 'office'] },
  { type: 'Industry-Specific Permit', tags: ['all'] },
  { type: 'Other Regulatory Approval', tags: ['all'] },
];

/**
 * Filter license suggestions based on declared business activities so irrelevant
 * industry licenses don't clutter the user's choices.
 */
export function getRelevantLicenseSuggestions(
  sector?: string | null,
  primaryActivity?: string | null,
  productsServices: ProductServiceRecord[] = []
): string[] {
  const combined = [
    sector || '',
    primaryActivity || '',
    ...productsServices.map((p) => `${p.name} ${p.category || ''} ${p.industry || ''} ${p.offering_type}`),
  ]
    .join(' ')
    .toLowerCase();

  if (!combined.trim()) {
    return ALL_LICENSE_SUGGESTIONS.map((l) => l.type);
  }

  const matched = ALL_LICENSE_SUGGESTIONS.filter(
    (item) => item.tags.includes('all') || item.tags.some((t) => combined.includes(t))
  ).map((i) => i.type);

  return matched.length > 0 ? matched : ALL_LICENSE_SUGGESTIONS.map((l) => l.type);
}

/**
 * Format INR numeric value safely in Indian numbering without scientific notation (e.g. 1e+25).
 */
export function formatINRDisplay(val?: number | null): string {
  if (val === null || val === undefined || Number.isNaN(val)) return '—';
  return `₹ ${Number(val).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
}

/**
 * Warn on unusually large INR inputs (> ₹10,000 Cr = 1e11) without silently altering user figures.
 */
export function isUnusuallyLargeINR(val?: number | null): boolean {
  if (val === null || val === undefined || Number.isNaN(val)) return false;
  return Math.abs(val) >= 1e11;
}

/**
 * Convert numeric input string cleanly without scientific notation.
 */
export function toPlainNumberString(val?: number | null): string {
  if (val === null || val === undefined || Number.isNaN(val)) return '';
  if (Math.abs(val) >= 1e15) {
    return val.toLocaleString('fullwide', { useGrouping: false });
  }
  return String(val);
}

export function doesEntityTypicallyRequireCin(entityType?: string | null): boolean {
  const t = (entityType || '').toLowerCase();
  return (
    t.includes('private limited') ||
    t.includes('public limited') ||
    t.includes('one person') ||
    t.includes('llp')
  );
}

export function doesEntityTypicallyHaveDirectors(entityType?: string | null): boolean {
  const t = (entityType || '').toLowerCase();
  if (!t) return true;
  return !t.includes('proprietorship');
}
