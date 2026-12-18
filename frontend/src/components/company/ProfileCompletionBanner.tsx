import React from 'react';
import { ProfileCompletionResponse } from '../../types/company';
import { CheckCircle2, Clock, AlertCircle, Info } from 'lucide-react';

interface ProfileCompletionBannerProps {
  completion?: ProfileCompletionResponse | null;
  hasUnsavedDraft: boolean;
  onSelectTab: (tabId: string) => void;
  onDiscardDraft?: () => void;
}

export const ProfileCompletionBanner: React.FC<ProfileCompletionBannerProps> = ({
  completion,
  hasUnsavedDraft,
  onSelectTab,
  onDiscardDraft,
}) => {
  const pct = completion?.percentage ?? 0;
  const sections = completion?.sections || [];

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-5 sm:p-6 shadow-xs space-y-4">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="text-sm font-bold text-slate-900 uppercase tracking-wider">
              Company Profile Completion
            </h2>
            <span className="text-lg font-extrabold text-blue-700">{pct}%</span>
            {hasUnsavedDraft && (
              <span className="inline-flex items-center gap-1.5 text-xs font-medium bg-amber-50 text-amber-800 border border-amber-200 px-2.5 py-0.5 rounded-full">
                Unsaved draft autosaved locally
                {onDiscardDraft && (
                  <button
                    type="button"
                    onClick={onDiscardDraft}
                    className="underline hover:text-amber-950 ml-1 font-semibold"
                  >
                    Discard
                  </button>
                )}
              </span>
            )}
          </div>
          <p className="text-xs text-slate-500 flex items-center gap-1.5">
            <Info className="w-3.5 h-3.5 text-slate-400 shrink-0" />
            Informational indicator only — save partial details anytime and return later to complete optional sections. Completion does not guarantee tender eligibility.
          </p>
        </div>

        <div className="w-full md:w-64 space-y-1.5">
          <div className="flex justify-between text-xs text-slate-500 font-medium">
            <span>
              {completion?.completed_sections ?? 0} of {completion?.total_sections ?? 9} sections completed
            </span>
            <span>{pct}%</span>
          </div>
          <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden border border-slate-200/70">
            <div
              className="h-full bg-blue-600 rounded-full transition-all duration-300"
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>
      </div>

      {sections.length > 0 && (
        <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-100">
          {sections.map((sec) => {
            const isDone = sec.status === 'COMPLETED';
            const isPartial = sec.status === 'PARTIAL';
            const badgeClass = isDone
              ? 'bg-emerald-50 text-emerald-800 border-emerald-200 hover:bg-emerald-100'
              : isPartial
              ? 'bg-amber-50 text-amber-800 border-amber-200 hover:bg-amber-100'
              : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100';

            const statusLabel = isDone ? 'Completed' : isPartial ? 'Partially Completed' : 'Pending';

            return (
              <button
                key={sec.key}
                type="button"
                onClick={() => onSelectTab(sec.tab_id)}
                className={`inline-flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg border font-medium transition-colors cursor-pointer ${badgeClass}`}
              >
                {isDone ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                ) : isPartial ? (
                  <Clock className="w-3.5 h-3.5 text-amber-600" />
                ) : (
                  <AlertCircle className="w-3.5 h-3.5 text-slate-400" />
                )}
                <span>{sec.label}:</span>
                <span className="font-semibold">{statusLabel}</span>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
};
