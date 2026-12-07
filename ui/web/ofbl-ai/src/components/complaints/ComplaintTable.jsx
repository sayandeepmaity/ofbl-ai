import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  MapPinIcon, CalendarDaysIcon, HashtagIcon,
  ChevronLeftIcon, ChevronRightIcon,
} from '@heroicons/react/24/outline';
import CopyButton from '../common/CopyButton';
import StatusDropdown from './StatusDropdown';
import JanasunaniTokenCell from './JanasunaniTokenCell';
import AttachmentThumbnails from './AttachmentThumbnails';
import JanasunaniTokenDialog from './JanasunaniTokenDialog';
import { formatPhoneNumber } from '../../utils/localityUtils';

function formatCompactDate(dateString) {
  if (!dateString) return { date: '-', time: '' };
  const d = new Date(dateString);
  const day = d.getDate();
  const month = d.toLocaleString('en-IN', { month: 'short' });
  const year = String(d.getFullYear()).slice(2);
  const time = d.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', hour12: true });
  return { date: `${day} ${month} '${year}`, time };
}

export default function ComplaintTable({
  complaints,
  onStatusChange,
  onTokenChange,
  pagination,
  onPageChange,
}) {
  const [statusLoadingId, setStatusLoadingId] = useState(null);
  const [tokenPrompt, setTokenPrompt] = useState(null);
  const [tokenDialogLoading, setTokenDialogLoading] = useState(false);

  const handleStatusChange = async (complaintId, newStatus, token) => {
    setStatusLoadingId(complaintId);
    try {
      await onStatusChange(complaintId, newStatus, token);
    } catch { /* handled by parent */ }
    finally { setStatusLoadingId(null); }
  };

  const handleTokenPrompt = (complaint, pendingStatus) =>
    setTokenPrompt({ complaint, pendingStatus });

  const handleTokenDialogSave = async (token) => {
    if (!tokenPrompt) return;
    setTokenDialogLoading(true);
    try {
      await onTokenChange(tokenPrompt.complaint.id, token);
      await onStatusChange(tokenPrompt.complaint.id, tokenPrompt.pendingStatus, token);
      setTokenPrompt(null);
    } catch { /* handled by parent */ }
    finally { setTokenDialogLoading(false); }
  };

  if (!complaints || complaints.length === 0) {
    return (
      <div className="bg-white shadow rounded-lg p-12 text-center">
        <div className="text-gray-400 text-4xl mb-3">📋</div>
        <p className="text-gray-500 font-medium">No complaints found</p>
        <p className="text-gray-400 text-sm mt-1">Try adjusting your filters</p>
      </div>
    );
  }

  const hasPagination = pagination && pagination.totalPages > 1;
  const showFooter = pagination && pagination.count > 0;

  return (
    <>
      <div className="bg-white shadow-sm rounded-xl border border-gray-200 overflow-hidden">
        {/* ── Table ── */}
        <div className="overflow-x-auto">
          <table className="min-w-full">
            <thead>
              <tr className="bg-gray-50 border-b-2 border-gray-200">
                <th className="px-3 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider whitespace-nowrap" style={{ width: 70 }}>
                  <span className="flex items-center gap-1">
                    <HashtagIcon className="h-3.5 w-3.5" /> ID
                  </span>
                </th>
                <th className="px-3 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider whitespace-nowrap" style={{ width: 100 }}>
                  <span className="flex items-center gap-1"><CalendarDaysIcon className="h-3.5 w-3.5" /> Date</span>
                </th>
                <th className="px-3 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider whitespace-nowrap" style={{ minWidth: 110 }}>Status</th>
                <th className="px-3 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider whitespace-nowrap" style={{ minWidth: 110 }}>JS Token</th>
                <th className="px-3 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider whitespace-nowrap" style={{ minWidth: 140 }}>Name / Phone</th>
                <th className="px-3 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider" style={{ minWidth: 140 }}>
                  <span className="flex items-center gap-1"><MapPinIcon className="h-3.5 w-3.5" /> Location</span>
                </th>
                <th className="px-3 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider" style={{ minWidth: 220 }}>Complaint</th>
                <th className="px-3 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider" style={{ minWidth: 130 }}>Department</th>
              </tr>
            </thead>

            <tbody className="divide-y divide-gray-100">
              {complaints.map((complaint, idx) => {
                const dt = formatCompactDate(complaint.created_at);
                const rowBg = idx % 2 === 0 ? '#ffffff' : '#fafafa';

                return (
                  <tr
                    key={complaint.id}
                    className="group hover:bg-blue-50 transition-colors duration-100"
                    style={{ backgroundColor: rowBg }}
                  >
                    {/* ── Complaint ID ── */}
                    <td className="px-3 py-3 whitespace-nowrap" style={{ width: 70 }}>
                      <Link
                        to={`/complaints/${complaint.id}`}
                        className="inline-flex items-center px-2 py-0.5 rounded-md bg-indigo-50 text-indigo-700 font-semibold text-xs hover:bg-indigo-100 transition-colors"
                      >
                        #{complaint.complaint_number}
                      </Link>
                    </td>

                    {/* ── Date ── */}
                    <td className="px-3 py-3 whitespace-nowrap" style={{ width: 100 }}>
                      <div className="text-xs text-gray-600 font-medium">{dt.date}</div>
                      <div className="text-xs text-gray-400 mt-0.5">{dt.time}</div>
                    </td>

                    {/* ── Status ── */}
                    <td className="px-3 py-3 whitespace-nowrap" style={{ minWidth: 110 }}>
                      <StatusDropdown
                        complaint={complaint}
                        onStatusChange={handleStatusChange}
                        onTokenPrompt={handleTokenPrompt}
                        loading={statusLoadingId === complaint.id}
                      />
                    </td>

                    {/* ── Janasunani Token ── */}
                    <td className="px-3 py-3 whitespace-nowrap" style={{ minWidth: 110 }}>
                      <JanasunaniTokenCell complaint={complaint} onTokenChange={onTokenChange} />
                    </td>

                    {/* ── Name / Phone (combined) ── */}
                    <td className="px-3 py-3" style={{ minWidth: 140 }}>
                      <div className="space-y-1.5">
                        <div className="flex items-center gap-1.5">
                          <span
                            className="text-sm font-medium text-gray-800 truncate max-w-[110px]"
                            title={complaint.name}
                          >
                            {complaint.name}
                          </span>
                          <span className="opacity-0 group-hover:opacity-100 transition-opacity flex-shrink-0">
                            <CopyButton text={complaint.name} size="xs" label="name" />
                          </span>
                        </div>
                        <div className="flex items-center gap-1.5">
                          <span className="text-xs text-gray-600 font-mono">
                            {formatPhoneNumber(complaint.user_phone_number)}
                          </span>
                          <span className="opacity-0 group-hover:opacity-100 transition-opacity flex-shrink-0">
                            <CopyButton
                              text={formatPhoneNumber(complaint.user_phone_number)}
                              size="xs"
                              label="phone"
                            />
                          </span>
                        </div>
                      </div>
                    </td>

                    {/* ── Location ── Block / GP / Village each with own copy ── */}
                    <td className="px-3 py-3" style={{ minWidth: 140 }}>
                      <div className="space-y-1">
                        {complaint.user_block && (
                          <div className="flex items-center gap-1">
                            <span className="text-xs font-medium text-gray-800 truncate max-w-[100px]" title={complaint.user_block}>
                              {complaint.user_block}
                            </span>
                            <span className="opacity-0 group-hover:opacity-100 transition-opacity flex-shrink-0">
                              <CopyButton text={complaint.user_block} size="xs" label="block" />
                            </span>
                          </div>
                        )}
                        {complaint.user_gp && (
                          <div className="flex items-center gap-1">
                            <span className="text-gray-400 text-xs flex-shrink-0">›</span>
                            <span className="text-xs text-gray-600 truncate max-w-[90px]" title={complaint.user_gp}>
                              {complaint.user_gp}
                            </span>
                            <span className="opacity-0 group-hover:opacity-100 transition-opacity flex-shrink-0">
                              <CopyButton text={complaint.user_gp} size="xs" label="GP" />
                            </span>
                          </div>
                        )}
                        {complaint.user_village && (
                          <div className="flex items-center gap-1">
                            <span className="text-gray-300 text-xs flex-shrink-0">›</span>
                            <span className="text-xs text-gray-400 truncate max-w-[90px]" title={complaint.user_village}>
                              {complaint.user_village}
                            </span>
                            <span className="opacity-0 group-hover:opacity-100 transition-opacity flex-shrink-0">
                              <CopyButton text={complaint.user_village} size="xs" label="village" />
                            </span>
                          </div>
                        )}
                        {!complaint.user_block && !complaint.user_gp && !complaint.user_village && (
                          <span className="text-gray-300 text-xs">—</span>
                        )}
                      </div>
                    </td>

                    {/* ── Complaint / Attachments (combined) ── */}
                    <td className="px-3 py-3" style={{ minWidth: 220 }}>
                      <div className="space-y-2">
                        <div className="flex items-start gap-1.5">
                          <p
                            className="text-sm text-gray-700 leading-relaxed line-clamp-2 flex-1"
                            title={complaint.complaint_message}
                          >
                            {complaint.complaint_message}
                          </p>
                          <span className="opacity-0 group-hover:opacity-100 transition-opacity flex-shrink-0 mt-0.5">
                            <CopyButton text={complaint.complaint_message} size="xs" label="complaint" />
                          </span>
                        </div>
                        <div>
                          <AttachmentThumbnails mediaItems={complaint.media_items} />
                        </div>
                      </div>
                    </td>

                    {/* ── Department ── */}
                    <td className="px-3 py-3" style={{ minWidth: 130 }}>
                      {complaint.department ? (
                        <div className="flex items-start gap-2">
                          <span
                            className="text-xs font-medium px-2 py-1 rounded-md bg-sky-50 text-sky-700 border border-sky-100 leading-4"
                            style={{ wordBreak: 'break-word' }}
                            title={complaint.department}
                          >
                            {complaint.department}
                          </span>
                          <span className="opacity-0 group-hover:opacity-100 transition-opacity flex-shrink-0 mt-0.5">
                            <CopyButton text={complaint.department} size="xs" label="department" />
                          </span>
                        </div>
                      ) : (
                        <span className="text-gray-300 text-xs">—</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {/* ── Footer: count + pagination ── */}
        {showFooter && (
          <div className="flex items-center justify-between px-4 py-3 border-t border-gray-200 bg-gray-50">
            <p className="text-sm text-gray-600">
              Showing{' '}
              <span className="font-medium">
                {(pagination.page - 1) * pagination.pageSize + 1}
              </span>
              {' – '}
              <span className="font-medium">
                {Math.min(pagination.page * pagination.pageSize, pagination.count)}
              </span>
              {' of '}
              <span className="font-medium">{pagination.count}</span> complaints
            </p>

            {hasPagination && (
              <div className="flex items-center gap-1">
                <button
                  onClick={() => onPageChange(pagination.page - 1)}
                  disabled={pagination.page === 1}
                  className="inline-flex items-center justify-center w-8 h-8 rounded-md border border-gray-300 bg-white text-gray-500 hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                >
                  <ChevronLeftIcon className="h-4 w-4" />
                </button>

                {/* page number pills */}
                {Array.from({ length: Math.min(5, pagination.totalPages) }, (_, i) => {
                  let page;
                  if (pagination.totalPages <= 5) {
                    page = i + 1;
                  } else if (pagination.page <= 3) {
                    page = i + 1;
                  } else if (pagination.page >= pagination.totalPages - 2) {
                    page = pagination.totalPages - 4 + i;
                  } else {
                    page = pagination.page - 2 + i;
                  }
                  return (
                    <button
                      key={page}
                      onClick={() => onPageChange(page)}
                      className={`inline-flex items-center justify-center w-8 h-8 rounded-md text-sm font-medium transition-colors ${
                        page === pagination.page
                          ? 'bg-indigo-600 text-white border border-indigo-600'
                          : 'border border-gray-300 bg-white text-gray-600 hover:bg-gray-50'
                      }`}
                    >
                      {page}
                    </button>
                  );
                })}

                <button
                  onClick={() => onPageChange(pagination.page + 1)}
                  disabled={pagination.page === pagination.totalPages}
                  className="inline-flex items-center justify-center w-8 h-8 rounded-md border border-gray-300 bg-white text-gray-500 hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                >
                  <ChevronRightIcon className="h-4 w-4" />
                </button>
              </div>
            )}
          </div>
        )}
      </div>

      <JanasunaniTokenDialog
        isOpen={!!tokenPrompt}
        onClose={() => setTokenPrompt(null)}
        currentToken={tokenPrompt?.complaint?.janasunani_token_number}
        onSave={handleTokenDialogSave}
        required={true}
        loading={tokenDialogLoading}
      />
    </>
  );
}
