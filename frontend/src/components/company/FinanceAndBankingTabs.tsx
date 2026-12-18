import React, { useState } from 'react';
import {
  BankDetailsInput,
  BankDetailsResponse,
  FinancialSummaryInfo,
  TurnoverRecord,
} from '../../types/company';
import { DocumentResponse } from '../../types/document';
import { Input } from '../common/Input';
import { Button } from '../common/Button';
import {
  formatINRDisplay,
  isUnusuallyLargeINR,
  toPlainNumberString,
} from '../../utils/companyUtils';
import {
  AlertTriangle,
  Landmark,
  Lock,
  Plus,
  ShieldCheck,
  Trash2,
  TrendingUp,
  Upload,
} from 'lucide-react';

interface FinancialTabProps {
  turnovers: TurnoverRecord[];
  financialSummary: FinancialSummaryInfo;
  vaultDocuments: DocumentResponse[];
  hasSavedCompany: boolean;
  onChangeTurnovers: (items: TurnoverRecord[]) => void;
  onChangeSummary: (summary: FinancialSummaryInfo) => void;
  onUploadVaultFile: (file: File, category: 'FINANCIAL_AUDIT') => Promise<DocumentResponse | null>;
}

export const FinancialInformationTab: React.FC<FinancialTabProps> = ({
  turnovers,
  financialSummary,
  vaultDocuments,
  hasSavedCompany,
  onChangeTurnovers,
  onChangeSummary,
  onUploadVaultFile,
}) => {
  const [uploadingIdx, setUploadingIdx] = useState<number | null>(null);

  const handleAddTurnover = () => {
    onChangeTurnovers([
      ...turnovers,
      { fiscal_year: '2024-2025', turnover_inr: 0, currency: 'INR', audit_status: 'AUDITED' },
    ]);
  };

  const handleRemoveTurnover = (index: number) => {
    onChangeTurnovers(turnovers.filter((_, i) => i !== index));
  };

  const handleUpdateTurnover = (
    index: number,
    field: keyof TurnoverRecord,
    value: string | number | null
  ) => {
    const next = [...turnovers];
    if (field === 'turnover_inr') {
      const num = Number(value);
      next[index] = { ...next[index], turnover_inr: Number.isNaN(num) || num < 0 ? 0 : num };
    } else {
      next[index] = { ...next[index], [field]: value };
    }
    onChangeTurnovers(next);
  };

  const handleFileUpload = async (idx: number, file?: File) => {
    if (!file) return;
    setUploadingIdx(idx);
    try {
      const doc = await onUploadVaultFile(file, 'FINANCIAL_AUDIT');
      if (doc) {
        handleUpdateTurnover(idx, 'document_id', doc.id);
      }
    } finally {
      setUploadingIdx(null);
    }
  };

  const setNumSummaryField = (
    field: keyof FinancialSummaryInfo,
    raw: string,
    allowNegative = false
  ) => {
    if (!raw.trim()) {
      onChangeSummary({ ...financialSummary, [field]: null });
      return;
    }
    const parsed = Number(raw);
    if (Number.isNaN(parsed)) return;
    if (!allowNegative && parsed < 0) return;
    onChangeSummary({ ...financialSummary, [field]: parsed });
  };

  const anyLargeWarning =
    turnovers.some((t) => isUnusuallyLargeINR(t.turnover_inr)) ||
    isUnusuallyLargeINR(financialSummary.average_annual_turnover_inr) ||
    isUnusuallyLargeINR(financialSummary.annual_revenue_inr) ||
    isUnusuallyLargeINR(financialSummary.net_worth_inr) ||
    isUnusuallyLargeINR(financialSummary.paid_up_capital_inr);

  return (
    <div className="space-y-6">
      {/* Annual Turnover */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div>
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <TrendingUp className="w-5 h-5 text-emerald-600" />
              Annual Turnover (Optional)
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              Rule engine evaluates audited turnover figures against tender financial thresholds.
            </p>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            icon={<Plus className="w-4 h-4" />}
            onClick={handleAddTurnover}
          >
            Add Fiscal Year
          </Button>
        </div>

        {anyLargeWarning && (
          <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-start gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <span>
              One or more entered financial figures exceed ₹ 10,000 Crore. Your exact numbers are preserved — please double-check zeroes before saving.
            </span>
          </div>
        )}

        {turnovers.length === 0 ? (
          <p className="text-sm text-slate-500 italic bg-slate-50 p-4 rounded-xl border border-slate-200">
            No fiscal turnover figures added yet.
          </p>
        ) : (
          <div className="space-y-3">
            {turnovers.map((t, index) => {
              const linkedDoc = vaultDocuments.find((d) => d.id === t.document_id);
              return (
                <div
                  key={index}
                  className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3"
                >
                  <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
                    <div className="md:col-span-3">
                      <Input
                        label="Financial Year"
                        placeholder="e.g. 2024-2025"
                        value={t.fiscal_year}
                        onChange={(e) => handleUpdateTurnover(index, 'fiscal_year', e.target.value)}
                      />
                    </div>
                    <div className="md:col-span-4">
                      <Input
                        label="Annual Turnover (INR)"
                        type="number"
                        min={0}
                        step="any"
                        placeholder="e.g. 25000000"
                        value={toPlainNumberString(t.turnover_inr)}
                        onChange={(e) => handleUpdateTurnover(index, 'turnover_inr', e.target.value)}
                        helperText={formatINRDisplay(t.turnover_inr)}
                      />
                    </div>
                    <div className="md:col-span-3">
                      <label className="block text-sm font-medium text-slate-700 mb-1">
                        Audit Status
                      </label>
                      <select
                        value={t.audit_status || 'AUDITED'}
                        onChange={(e) => handleUpdateTurnover(index, 'audit_status', e.target.value)}
                        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 bg-white"
                      >
                        <option value="AUDITED">Audited</option>
                        <option value="UNAUDITED">Unaudited / Provisional</option>
                      </select>
                    </div>
                    <div className="md:col-span-2 flex justify-end">
                      <button
                        type="button"
                        onClick={() => handleRemoveTurnover(index)}
                        className="text-slate-400 hover:text-rose-600 p-2 inline-flex items-center gap-1 text-xs font-medium"
                      >
                        <Trash2 className="w-4 h-4" /> Remove
                      </button>
                    </div>
                  </div>

                  {/* Statement Upload / Vault Link */}
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200/70 text-xs">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-slate-600 font-medium">Audited Statement (Optional):</span>
                      <select
                        value={t.document_id || ''}
                        onChange={(e) =>
                          handleUpdateTurnover(index, 'document_id', e.target.value || null)
                        }
                        className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs bg-white text-slate-800"
                      >
                        <option value="">No vault file linked</option>
                        {vaultDocuments.map((doc) => (
                          <option key={doc.id} value={doc.id}>
                            {doc.original_filename} ({doc.document_category})
                          </option>
                        ))}
                      </select>
                      {linkedDoc && (
                        <span className="text-emerald-700 font-medium">
                          Linked: {linkedDoc.original_filename}
                        </span>
                      )}
                    </div>

                    {hasSavedCompany && (
                      <label className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border border-blue-200 bg-blue-50 text-blue-700 hover:bg-blue-100 cursor-pointer font-medium">
                        <Upload className="w-3.5 h-3.5" />
                        <span>{uploadingIdx === index ? 'Uploading...' : 'Upload Statement PDF'}</span>
                        <input
                          type="file"
                          accept="application/pdf"
                          className="hidden"
                          disabled={uploadingIdx === index}
                          onChange={(e) => handleFileUpload(index, e.target.files?.[0])}
                        />
                      </label>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Additional Financial Details */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-4">
        <div className="border-b border-slate-100 pb-3">
          <h2 className="text-base font-bold text-slate-900">
            Additional Financial Details (Optional)
          </h2>
          <p className="text-xs text-slate-500 mt-1">
            All figures are stored in INR exactly as entered. Leave blank if unavailable.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          <Input
            label="Average Annual Turnover (INR)"
            type="number"
            min={0}
            step="any"
            value={toPlainNumberString(financialSummary.average_annual_turnover_inr)}
            onChange={(e) => setNumSummaryField('average_annual_turnover_inr', e.target.value)}
            helperText={
              financialSummary.average_annual_turnover_inr !== null &&
              financialSummary.average_annual_turnover_inr !== undefined
                ? formatINRDisplay(financialSummary.average_annual_turnover_inr)
                : undefined
            }
          />
          <Input
            label="Net Worth (INR)"
            type="number"
            step="any"
            value={toPlainNumberString(financialSummary.net_worth_inr)}
            onChange={(e) => setNumSummaryField('net_worth_inr', e.target.value, true)}
            helperText={
              financialSummary.net_worth_inr !== null &&
              financialSummary.net_worth_inr !== undefined
                ? formatINRDisplay(financialSummary.net_worth_inr)
                : undefined
            }
          />
          <Input
            label="Paid-up Capital (INR)"
            type="number"
            min={0}
            step="any"
            value={toPlainNumberString(financialSummary.paid_up_capital_inr)}
            onChange={(e) => setNumSummaryField('paid_up_capital_inr', e.target.value)}
            helperText={
              financialSummary.paid_up_capital_inr !== null &&
              financialSummary.paid_up_capital_inr !== undefined
                ? formatINRDisplay(financialSummary.paid_up_capital_inr)
                : undefined
            }
          />
          <Input
            label="Working Capital (INR)"
            type="number"
            step="any"
            value={toPlainNumberString(financialSummary.working_capital_inr)}
            onChange={(e) => setNumSummaryField('working_capital_inr', e.target.value, true)}
            helperText={
              financialSummary.working_capital_inr !== null &&
              financialSummary.working_capital_inr !== undefined
                ? formatINRDisplay(financialSummary.working_capital_inr)
                : undefined
            }
          />
          <Input
            label="Annual Revenue (INR)"
            type="number"
            min={0}
            step="any"
            value={toPlainNumberString(financialSummary.annual_revenue_inr)}
            onChange={(e) => setNumSummaryField('annual_revenue_inr', e.target.value)}
            helperText={
              financialSummary.annual_revenue_inr !== null &&
              financialSummary.annual_revenue_inr !== undefined
                ? formatINRDisplay(financialSummary.annual_revenue_inr)
                : undefined
            }
          />
          <Input
            label="Profit / Loss (INR)"
            type="number"
            step="any"
            value={toPlainNumberString(financialSummary.profit_loss_inr)}
            onChange={(e) => setNumSummaryField('profit_loss_inr', e.target.value, true)}
            helperText={
              financialSummary.profit_loss_inr !== null &&
              financialSummary.profit_loss_inr !== undefined
                ? formatINRDisplay(financialSummary.profit_loss_inr)
                : undefined
            }
          />
          <Input
            label="Previous Year Revenue (INR)"
            type="number"
            min={0}
            step="any"
            value={toPlainNumberString(financialSummary.previous_year_revenue_inr)}
            onChange={(e) => setNumSummaryField('previous_year_revenue_inr', e.target.value)}
            helperText={
              financialSummary.previous_year_revenue_inr !== null &&
              financialSummary.previous_year_revenue_inr !== undefined
                ? formatINRDisplay(financialSummary.previous_year_revenue_inr)
                : undefined
            }
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">
            Financial Year Notes (Optional)
          </label>
          <textarea
            rows={2}
            value={financialSummary.notes || ''}
            onChange={(e) => onChangeSummary({ ...financialSummary, notes: e.target.value })}
            placeholder="Any provisional assessment notes, CA audit remarks, or fiscal calendar clarifications..."
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 bg-white focus:outline-none focus:ring-2 focus:ring-blue-100"
          />
        </div>
      </div>
    </div>
  );
};

interface BankingTabProps {
  bankInput: BankDetailsInput;
  savedBank?: BankDetailsResponse | null;
  onChangeBank: (val: BankDetailsInput) => void;
  onClearBank: () => void;
}

export const BankingDetailsTab: React.FC<BankingTabProps> = ({
  bankInput,
  savedBank,
  onChangeBank,
  onClearBank,
}) => {
  const acct = (bankInput.account_number || '').trim();
  const confirm = (bankInput.confirm_account_number || '').trim();
  const mismatch = Boolean(acct && !acct.startsWith('X') && confirm && acct !== confirm);

  return (
    <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
        <div>
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Landmark className="w-5 h-5 text-blue-600" />
            Banking &amp; Payment Information (Optional)
          </h2>
          <p className="text-xs text-slate-500 mt-1">
            Leave completely blank if not needed now. Saved account numbers are masked automatically.
          </p>
        </div>
        {(savedBank?.has_account_number || bankInput.bank_name || acct) && (
          <Button type="button" variant="outline" size="sm" onClick={onClearBank}>
            Clear Banking Details
          </Button>
        )}
      </div>

      <div className="p-3.5 rounded-xl bg-blue-50 border border-blue-200 text-xs text-blue-900 flex items-start gap-2.5">
        <Lock className="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
        <div>
          <strong>Security Protection:</strong> Full account numbers are never returned in API responses or displayed in public company views, tender listings, or evaluation summaries.
          {savedBank?.account_number_masked && (
            <span className="block mt-1 font-mono font-semibold text-blue-950">
              Saved Account on File: {savedBank.account_number_masked}
            </span>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Input
          label="Bank Name"
          value={bankInput.bank_name || ''}
          onChange={(e) => onChangeBank({ ...bankInput, bank_name: e.target.value })}
          placeholder="e.g. State Bank of India"
        />
        <Input
          label="Account Holder Name"
          value={bankInput.account_holder_name || ''}
          onChange={(e) => onChangeBank({ ...bankInput, account_holder_name: e.target.value })}
          placeholder="Exact legal account holder name"
        />
        <Input
          label={
            savedBank?.account_number_masked
              ? `Account Number (Leave blank to keep ${savedBank.account_number_masked})`
              : 'Account Number'
          }
          type="password"
          autoComplete="off"
          value={bankInput.account_number || ''}
          onChange={(e) => onChangeBank({ ...bankInput, account_number: e.target.value })}
          placeholder="Enter bank account number"
        />
        <Input
          label="Confirm Account Number"
          type="password"
          autoComplete="off"
          value={bankInput.confirm_account_number || ''}
          onChange={(e) => onChangeBank({ ...bankInput, confirm_account_number: e.target.value })}
          placeholder="Re-enter bank account number"
          error={mismatch ? 'Account numbers do not match.' : undefined}
        />
        <Input
          label="IFSC Code"
          value={bankInput.ifsc_code || ''}
          onChange={(e) => onChangeBank({ ...bankInput, ifsc_code: e.target.value.toUpperCase() })}
          placeholder="e.g. SBIN0001234"
        />
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Account Type</label>
          <select
            value={bankInput.account_type || ''}
            onChange={(e) => onChangeBank({ ...bankInput, account_type: e.target.value })}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 bg-white"
          >
            <option value="">Select account type...</option>
            <option value="Current Account">Current Account</option>
            <option value="Cash Credit / Overdraft">Cash Credit / Overdraft</option>
            <option value="Savings Account">Savings Account</option>
            <option value="Escrow Account">Escrow Account</option>
          </select>
        </div>
        <Input
          label="Branch Name"
          value={bankInput.branch_name || ''}
          onChange={(e) => onChangeBank({ ...bankInput, branch_name: e.target.value })}
          placeholder="e.g. Industrial Estate Branch"
        />
        <Input
          label="Branch Address"
          value={bankInput.branch_address || ''}
          onChange={(e) => onChangeBank({ ...bankInput, branch_address: e.target.value })}
          placeholder="Branch street & city"
        />
      </div>

      {savedBank?.has_account_number && (
        <p className="text-xs text-emerald-700 flex items-center gap-1.5">
          <ShieldCheck className="w-4 h-4" />
          Account details are securely stored and masked.
        </p>
      )}
    </div>
  );
};
